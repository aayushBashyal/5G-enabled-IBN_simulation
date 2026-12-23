"""Run the fixed Phase 4 pilot, resume interrupted simulations or audit saved runs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from phase2.export import export_run
from phase3.__main__ import CODE, ROOT, invoke
from phase3b.__main__ import launch, sources


def pilot():
    groups = {"train": [100, 101, 102, 103], "validation": [200, 201],
              "pilot_holdout": [400, 401]}
    arms = []
    for group, seeds in groups.items():
        for seed in seeds:
            # Match attack/control within a seed. Balance their layout in every group.
            paired = "separate" if seed % 2 else "same"
            for case, layouts in (("normal", ["same"]), ("busy", ["separate"]),
                                  ("mixed", ["same", "separate"]), ("flash", ["same", "separate"]),
                                  ("attack", [paired]), ("control", [paired])):
                for layout in layouts:
                    arms.append(dict(seed=seed, group=group, scenario=case, layout=layout))
    return dict(version=4, seconds=30, policy="pass", arms=arms)


def source_info(image):
    src = sources(image)
    for f in ("phase4/__main__.py", "phase4/__init__.py"):
        src["source_sha256"][f] = hashlib.sha256((ROOT/f).read_bytes()).hexdigest()
    return src


def pending(root, plan, src):
    if plan != pilot():
        raise ValueError("Phase 4 requires the original 64-run plan")
    jobs, archive = [], []
    for arm in plan["arms"]:
        seed, case, layout = (arm[k] for k in ("seed", "scenario", "layout"))
        folder = root / layout / "pass" / f"{seed}-{case}"
        if any(p.is_symlink() for p in (folder, folder.parent, folder.parent.parent)):
            raise ValueError("Unexpected symlink in experiment")
        manifest = folder / "manifest.json"
        if manifest.exists():
            m = json.loads(manifest.read_text())
            required = dict(src, layout=layout, policy="pass", seed=seed, scenario=case, seconds=30)
            if any(m.get(k) != v for k, v in required.items()):
                raise ValueError(f"Changed run, source revision or image in {folder}")
            if m["status"] == "simulated":
                export_run(folder)
                continue
            if m["status"] not in ("failed", "running"):
                raise ValueError(f"Unknown run status in {folder}")
        for item in (folder, folder.parent / (".ipc-" + folder.name)):
            if item.exists():
                archive.append(item)
        jobs.append(((root / layout, "pass", seed, case, 30, src), layout))
    if archive:
        saved = Path(tempfile.mkdtemp(prefix="interrupted-Phase4-", dir=root.parent))
        for item in archive:
            item.rename(saved / "-".join(item.relative_to(root).parts))
        print("Archived partial runs in", saved)
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pilot", action="store_true")
    mode.add_argument("--resume", type=Path)
    mode.add_argument("--analyze", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=2)
    parser.add_argument("--image", default="5g-enabled-ibn-simulation:phase3b")
    parser.add_argument("--simulate-only", action="store_true")
    args = parser.parse_args()
    if args.analyze and args.simulate_only:
        parser.error("Choose simulation or offline analysis")
    if args.pilot:
        (ROOT / "results").mkdir(exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix="Phase4-", dir=ROOT / "results"))
        (root / "plan.json").write_text(json.dumps(pilot(), indent=2) + "\n")
    else:
        root = (args.resume or args.analyze).resolve()
    print("Phase 4 experiment", root, flush=True)
    with (root / "plan.json").open() as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not args.analyze:
            tasks = pending(root, json.load(lock), source_info(args.image))
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                list(pool.map(launch, tasks))
        if not args.simulate_only:
            subprocess.run(invoke("phase4", root, "--jobs", str(min(args.jobs, 4))),
                           cwd=CODE, check=True)


if __name__ == "__main__":
    main()
