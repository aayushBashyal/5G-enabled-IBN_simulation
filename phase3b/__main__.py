"""Run matched same-socket and separate-socket development experiments."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from phase2.export import export_run
from phase2.workload import PHASE2B_SCENARIOS, split
from phase3.__main__ import CODE, ROOT, invoke, provenance, run

LAYOUTS = ["same", "separate"]
POLICIES = ["pass", "ue", "flow"]
PILOT = ["mixed", "attack", "control"]


def plan_for(pilot, seed=7, seconds=15, scenario="mixed"):
    if not pilot and (not 0 <= seed < 1_000_000 or split(seed) != "development"
                      or seconds < 10 or scenario not in PHASE2B_SCENARIOS):
        raise ValueError("Use a development seed and at least 10 seconds")
    return dict(version=2, layouts=LAYOUTS, policies=POLICIES, pilot=pilot,
                seeds=[0, 1, 2] if pilot else [seed], seconds=60 if pilot else seconds,
                scenarios=PILOT if pilot else [scenario])


def sources(image):
    source = provenance(image)
    for name in ("phase3/__main__.py", "phase3b/__main__.py", "phase3b/layout.py", "simulate"):
        source["source_sha256"][name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    source["live_revision"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=CODE, text=True).strip()
    for module in ("live", "live3b"):
        source[module + "_sha256"] = hashlib.sha256((CODE / "ibn" / (module + ".py")).read_bytes()).hexdigest()
    return source


def pending(root, plan, source):
    if plan != plan_for(plan["pilot"], plan["seeds"][0], plan["seconds"], plan["scenarios"][0]):
        raise ValueError("Unexpected Phase 3B plan")
    todo, archive = [], []
    for seed in plan["seeds"]:
        for scenario in plan["scenarios"]:
            for layout in LAYOUTS:
                for policy in POLICIES:
                    path = root / layout / policy / f"{seed}-{scenario}"
                    if any(p.is_symlink() for p in (path, path.parent, path.parent.parent)):
                        raise ValueError("Unexpected symlink in experiment")
                    if (path / "manifest.json").is_file():
                        meta = json.loads((path / "manifest.json").read_text())
                        if any(meta.get(k) != v for k, v in source.items()):
                            raise ValueError(f"Use the original revisions and image for {path}")
                        if (meta["seed"], meta["scenario"], meta["layout"], meta["policy"], meta["seconds"]) != (
                                seed, scenario, layout, policy, plan["seconds"]):
                            raise ValueError(f"Unexpected manifest in {path}")
                        if meta["status"] == "simulated":
                            export_run(path)
                            continue
                        if meta["status"] not in ("running", "failed"):
                            raise ValueError(f"Unknown status in {path}")
                    for item in (path, path.parent / (".ipc-" + path.name)):
                        if item.exists():
                            archive.append(item)
                    todo.append(((root / layout, policy, seed, scenario, plan["seconds"], source), layout))
    if archive:
        backup = Path(tempfile.mkdtemp(prefix="interrupted-Phase3B-", dir=root.parent))
        for path in archive:
            path.rename(backup / "-".join(path.relative_to(root).parts))
        print("Archived unfinished attempts in", backup, flush=True)
    return todo


def launch(item):
    run(*item)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--image", default="5g-enabled-ibn-simulation:phase3b")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--seconds", type=int)
    parser.add_argument("--scenario", choices=PHASE2B_SCENARIOS)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1)
    parser.add_argument("--simulate-only", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pilot", action="store_true", help="54 runs, seeds 0–2, 60 seconds each")
    mode.add_argument("--resume", type=Path)
    mode.add_argument("--analyze", type=Path)
    args = parser.parse_args()
    if not (CODE / "ibn/live3b.py").is_file():
        parser.error("Set IBN_CODE_DIR to the Phase 3B code checkout")
    if (args.pilot or args.resume or args.analyze) and any(
            v is not None for v in (args.seed, args.seconds, args.scenario)):
        parser.error("The selected plan already defines seed, scenario and duration")
    if args.analyze:
        if args.simulate_only:
            parser.error("Choose either simulation or reanalysis")
        root = args.analyze.resolve()
    else:
        if args.resume:
            root = args.resume.resolve()
        else:
            try:
                plan = plan_for(args.pilot, 7 if args.seed is None else args.seed,
                                15 if args.seconds is None else args.seconds, args.scenario or "mixed")
            except ValueError as error:
                parser.error(str(error))
            (ROOT / "results").mkdir(exist_ok=True)
            root = Path(tempfile.mkdtemp(prefix="Phase3B-", dir=ROOT / "results"))
            (root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
        print("Experiment:", root, flush=True)
        with (root / "plan.json").open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            jobs = pending(root, json.load(lock), sources(args.image))
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                list(pool.map(launch, jobs))
    if not args.simulate_only:
        subprocess.run(invoke("phase3b", root, "--jobs", str(min(args.jobs, 4))), cwd=CODE, check=True)


if __name__ == "__main__":
    main()
