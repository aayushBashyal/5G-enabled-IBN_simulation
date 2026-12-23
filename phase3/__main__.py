"""Run Phase 3 paired development experiments with a separate Python controller."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from phase2.__main__ import ROOT, WORK, provenance
from phase2.export import export_run
from phase2.workload import PHASE2B_SCENARIOS, prepare, split, upload_options, uploads

CODE = Path(os.environ.get("IBN_CODE_DIR", ROOT.parent / "5G-enabled-IBN_code")).expanduser().resolve()
PYTHON = CODE / ".venv/bin/python"
POLICIES = ("pass", "static", "fair", "adaptive")


def invoke(module, *args):
    return [PYTHON if PYTHON.is_file() else sys.executable, "-B", "-m", "ibn." + module, *args]


def run_simulator(folder, policy, image_id, options, controller="live"):
    ipc = folder.parent / ('.ipc-' + folder.name)
    ipc.mkdir(mode=0o700)
    command = ["docker", "run", "--rm", "--init", "--network", "none",
               "--user", f"{os.getuid()}:{os.getgid()}", "--env", "HOME=/tmp",
               "--mount", f"type=bind,src={folder},dst={WORK}/results",
               "--mount", f"type=bind,src={ipc},dst=/tmp/ibn", image_id, *options]
    with (folder / "simulation.log").open("w") as sim, (folder / "controller.log").open("w") as live:
        process = subprocess.Popen(invoke(controller, folder, policy, ipc), cwd=CODE,
                                   stdout=live, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 20
            while not (folder / "listening").exists():
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(f"Controller did not start, see {folder}/controller.log")
                time.sleep(0.02)
            result = subprocess.run(command, stdout=sim, stderr=subprocess.STDOUT)
            if result.returncode or process.wait(timeout=20):
                raise RuntimeError(f"Run failed, see {folder}/simulation.log and controller.log")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            (folder / "listening").unlink(missing_ok=True)
            (ipc / "control.sock").unlink(missing_ok=True)
            ipc.rmdir()


def run(job, layout=None):
    root, policy, seed, scenario, seconds, source = job
    folder = root / policy / f"{seed}-{scenario}"
    folder.mkdir(parents=True)
    print("Starting", folder, flush=True)
    selector = None
    if layout:
        from phase3b.layout import alternate, bindings, sockets
        pairs = sockets(seed)
        def selector(role):
            return alternate(layout, scenario, role)
    workload = prepare(folder, seed, seconds, scenario, True, selector)
    files = uploads(seed, seconds)
    options = ["-u", "Cmdenv", "-c", "Phase2B", "-r", "0", "-f", "phase2b.ini",
               f"--seed-set={seed}", f"--sim-time-limit={seconds + 2}s",
               f"--*.audit.controlSeconds={seconds}", "--*.audit.commandDelay=20ms",
               "--*.audit.ruleTtl=1500ms", *upload_options(files)]
    meta = dict(source, run_id=str(folder.relative_to(root.parent)), seed=seed, split=split(seed),
                scenario=scenario, seconds=seconds, drain_s=2, window_s=1, profile="evaluation",
                config="Phase2B", options=options, workload=workload, uploads=files,
                streams="phase2.workload.stream v1", status="running", policy=policy,
                control=dict(version=1, delay_ns=20_000_000, ttl_ns=1_500_000_000,
                             burst_bytes=3200, budget_bps=8_000_000, min_cap_bps=128_000))
    if layout:
        options.extend(bindings(pairs))
        meta.update(layout=layout, wire_ports=pairs, run_id=str(folder.relative_to(root.parent.parent)))
        meta["control"]["version"] = 2
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps(meta, indent=2) + "\n")
    start = time.monotonic()
    try:
        run_simulator(folder, policy, source["image_id"], options, "live3b" if layout else "live")
        meta["status"] = "simulated"
    except BaseException:
        meta["status"] = "failed"
        raise
    finally:
        meta["runtime_wall_s"] = time.monotonic() - start
        manifest.write_text(json.dumps(meta, indent=2) + "\n")
    export_run(folder)
    print("Completed", folder.relative_to(root), round(meta["runtime_wall_s"], 2), "s", flush=True)


def pilot_plan(jobs):
    return dict(seeds=[0, 1, 2], scenarios=list(PHASE2B_SCENARIOS), policies=["pass", "adaptive"],
                seconds=150, pilot=True, jobs=jobs, resumable=True)


def pending_pilot(root, plan, source):
    """Validate before moving anything. Preserve partial traces outside the plan."""
    if plan != pilot_plan(plan.get("jobs")):
        raise ValueError("Resume requires a Phase 3 pilot from this launcher")
    jobs, interrupted = [], []
    for seed in plan["seeds"]:
        for scenario in plan["scenarios"]:
            for policy in plan["policies"]:
                directory = root / policy / f"{seed}-{scenario}"
                path = directory / "manifest.json"
                if directory.is_symlink() or directory.parent.is_symlink():
                    raise ValueError("Cannot resume a symlinked run")
                if path.is_file():
                    meta = json.loads(path.read_text())
                    if any(meta.get(k) != v for k, v in source.items()):
                        raise ValueError(f"Use the original image and source revisions for {directory}")
                    if (meta["seed"], meta["scenario"], meta["policy"], meta["seconds"]) != (
                            seed, scenario, policy, plan["seconds"]):
                        raise ValueError(f"Unexpected manifest in {directory}")
                    if meta["status"] == "simulated":
                        export_run(directory)
                        continue
                    if meta["status"] not in ("running", "failed"):
                        raise ValueError(f"Unknown simulation status in {directory}")
                ipc = directory.parent / (".ipc-" + directory.name)
                for item in (directory, ipc):
                    if item.exists():
                        interrupted.append(item)
                jobs.append((root, policy, seed, scenario, plan["seconds"], source))
    if interrupted:
        archive = Path(tempfile.mkdtemp(prefix="interrupted-Phase3-", dir=root.parent))
        for item in interrupted:
            item.rename(archive / (item.parent.name + "-" + item.name))
        print("Saved incomplete attempts in", archive, flush=True)
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--image", default="5g-enabled-ibn-simulation:phase3")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--scenario", choices=[*PHASE2B_SCENARIOS, "all"], default="mixed")
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--policies", nargs="+", choices=POLICIES, default=["pass", "adaptive"])
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pilot", action="store_true", help="3 seeds x 6 scenarios x 2 policies, 150 s")
    parser.add_argument("--simulate-only", action="store_true", help="defer offline verification")
    mode.add_argument("--analyze", type=Path)
    mode.add_argument("--resume", type=Path, help="continue an interrupted pilot with matching sources")
    parser.add_argument("--reference", type=Path, help="original Phase 2B results for PASS checks")
    args = parser.parse_args()
    if not (CODE / "ibn/live.py").is_file():
        parser.error("Set IBN_CODE_DIR to the Phase 3 code checkout")
    if args.simulate_only and (args.analyze or args.reference):
        parser.error("--simulate-only cannot be combined with analysis or reference verification")
    if args.analyze:
        root = args.analyze.resolve()
    else:
        if args.pilot or args.resume:
            if any(x.split("=")[0] in ("--seconds", "--seed", "--scenario", "--policies") for x in sys.argv):
                parser.error("Pilot mode fixes seeds, scenarios, policies and duration")
            args.seconds, args.scenario = 150, "all"
        if args.seconds < 10 or not 0 <= args.seed < 1_000_000 or split(args.seed) != "development":
            parser.error("Phase 3 uses development seeds only and at least 10 seconds")
        if len(set(args.policies)) != len(args.policies):
            parser.error("Duplicate policy")
        seeds = [0, 1, 2] if args.pilot else [args.seed]
        scenarios = list(PHASE2B_SCENARIOS) if args.scenario == "all" else [args.scenario]
        source = provenance(args.image)
        for path in [*sorted((ROOT / "phase3").glob("*.py")), ROOT / "simulate"]:
            source["source_sha256"][str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
        source["live_revision"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=CODE, text=True).strip()
        source["live_sha256"] = hashlib.sha256((CODE / "ibn/live.py").read_bytes()).hexdigest()
        (ROOT / "results").mkdir(exist_ok=True)
        if args.resume:
            root = args.resume.resolve()
        else:
            root = Path(tempfile.mkdtemp(prefix="Phase3-", dir=ROOT / "results"))
            plan = pilot_plan(args.jobs) if args.pilot else dict(
                seeds=seeds, scenarios=scenarios, policies=args.policies, seconds=args.seconds,
                pilot=False, jobs=args.jobs)
            (root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
        print("Experiment:", root, flush=True)
        with (root / "plan.json").open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.resume:
                jobs = pending_pilot(root, json.load(lock), source)
            else:
                jobs = [(root, p, seed, scenario, args.seconds, source) for seed in seeds
                        for scenario in scenarios for p in args.policies]
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                list(pool.map(run, jobs))
    if not args.simulate_only:
        analysis = invoke("phase3", root, "--jobs", str(min(args.jobs, 4)))
        if args.reference:
            analysis.extend(["--reference", args.reference.resolve()])
        subprocess.run(analysis, cwd=CODE, check=True)


if __name__ == "__main__":
    main()
