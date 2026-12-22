"""Run Phase 3 paired development experiments with a separate Python controller."""

import argparse
from concurrent.futures import ThreadPoolExecutor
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


def run_simulator(folder, policy, image_id, options):
    ipc = folder.parent / ('.ipc-' + folder.name)
    ipc.mkdir(mode=0o700)
    command = ["docker", "run", "--rm", "--init", "--network", "none",
               "--user", f"{os.getuid()}:{os.getgid()}", "--env", "HOME=/tmp",
               "--mount", f"type=bind,src={folder},dst={WORK}/results",
               "--mount", f"type=bind,src={ipc},dst=/tmp/ibn", image_id, *options]
    with (folder / "simulation.log").open("w") as sim, (folder / "controller.log").open("w") as live:
        process = subprocess.Popen(invoke("live", folder, policy, ipc), cwd=CODE,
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


def run(job):
    root, policy, seed, scenario, seconds, source = job
    folder = root / policy / f"{seed}-{scenario}"
    folder.mkdir(parents=True)
    print("Starting", folder, flush=True)
    workload = prepare(folder, seed, seconds, scenario, True)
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
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps(meta, indent=2) + "\n")
    start = time.monotonic()
    try:
        run_simulator(folder, policy, source["image_id"], options)
        meta["status"] = "simulated"
    except BaseException:
        meta["status"] = "failed"
        raise
    finally:
        meta["runtime_wall_s"] = time.monotonic() - start
        manifest.write_text(json.dumps(meta, indent=2) + "\n")
    export_run(folder)
    print("Completed", folder.relative_to(root), round(meta["runtime_wall_s"], 2), "s", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="5g-enabled-ibn-simulation:phase3")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--scenario", choices=[*PHASE2B_SCENARIOS, "all"], default="mixed")
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--policies", nargs="+", choices=POLICIES, default=["pass", "adaptive"])
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1)
    parser.add_argument("--pilot", action="store_true", help="3 seeds x 6 scenarios x 2 policies, 150 s")
    parser.add_argument("--simulate-only", action="store_true", help="defer offline verification")
    parser.add_argument("--analyze", type=Path)
    args = parser.parse_args()
    if not (CODE / "ibn/live.py").is_file():
        parser.error("Set IBN_CODE_DIR to the Phase 3 code checkout")
    if args.analyze:
        root = args.analyze.resolve()
    else:
        if args.pilot:
            if any(x.split("=")[0] in ("--seconds", "--seed", "--scenario", "--policies") for x in sys.argv):
                parser.error("--pilot fixes seeds, scenarios, policies and duration")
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
        root = Path(tempfile.mkdtemp(prefix="Phase3-", dir=ROOT / "results"))
        print("Experiment:", root, flush=True)
        plan = dict(seeds=seeds, scenarios=scenarios, policies=args.policies, seconds=args.seconds,
                    pilot=args.pilot, jobs=args.jobs)
        (root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
        jobs = [(root, p, seed, scenario, args.seconds, source) for seed in seeds
                for scenario in scenarios for p in args.policies]
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(run, jobs))
    if not args.simulate_only:
        subprocess.run(invoke("phase3", root), cwd=CODE, check=True)


if __name__ == "__main__":
    main()
