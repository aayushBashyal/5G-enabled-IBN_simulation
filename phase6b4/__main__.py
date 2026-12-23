"""Audit the 24 diagnostic runs before collecting any training experience."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from phase3.__main__ import ROOT, CODE, invoke
from phase4b.__main__ import sha, write
from phase6b.runner import locked, batch
from .pilot import register, sources, load, collect, IMAGE, Diagnostic
from .design import FITS, LEGACY


class Trial(Diagnostic):
    controller = "live64"
    modules = (
        *Diagnostic.modules,
        "live64",
        "service64",
        "q63",
        "fit64",
        "live6b",
        "fit6b",
        "q6b",
        "audit4b",
    )


def prepare(root, design, image):
    src = sources(image, Trial)
    for key, value in design["source"].items():
        if key == "controller_files":
            if any(src[key][k] != v for k, v in value.items()):
                raise ValueError("Changed diagnostic controller")
        elif src[key] != value:
            raise ValueError("Diagnostic source mismatch: " + key)
    for f in ("__main__.py", "training.md"):
        name = "phase6b4/" + f
        src["source_sha256"][name] = sha(ROOT / name)
    return dict(
        design,
        source=src,
        design_sha256=sha(root / "design.json"),
        protocol=dict(design["protocol"], sync=40, episodes_per_round=1),
    )


def audit(root, jobs, preflight):
    cmd = invoke("audit64", root, "--jobs", str(jobs))
    if preflight:
        cmd.append("--preflight")
    subprocess.run(cmd, cwd=CODE, check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument("--pilot", action="store_true")
    modes.add_argument("--diagnose", action="store_true")
    modes.add_argument("--resume", type=Path)
    modes.add_argument("--analyze", type=Path)
    ap.add_argument("--image", default=IMAGE)
    ap.add_argument("--jobs", type=int, choices=range(1, 7), default=4)
    args = ap.parse_args()
    for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[var] = "1"
    root = (
        args.resume or args.analyze or register(args.image, args.pilot or args.diagnose)
    ).resolve()
    with locked(root):
        design = load(root)
        path = root / "plan.json"
        if args.analyze:
            audit(root, args.jobs, design["pilot"] and not path.exists())
            return
        plan = prepare(root, design, args.image)
        collect(root, args.jobs)
        audit(root, args.jobs, design["pilot"])
        if args.diagnose or not design["pilot"]:
            return
        if path.exists():
            if json.loads(path.read_text()) != plan:
                raise ValueError("Changed training plan")
        else:
            write(path, plan)
        models = root / "models"
        models.mkdir(exist_ok=True)
        old = models / "legacy.npz"
        if not old.exists():
            shutil.copyfile(ROOT / "phase6b4/reference/fit-37-30.npz", old)
        if sha(old) != LEGACY:
            raise ValueError("Unverified baseline")
        for end in range(9):
            subprocess.run(invoke("fit64", root, str(end)), cwd=CODE, check=True)
            if end < 8:
                names = [f"t-{k}{f}-{end + 1}" for k in plan["protocol"]["rewards"] for f in FITS]
                batch(root, plan, names, args.jobs, Trial)
        batch(root, plan, [k for k in plan["arms"] if k.startswith("v-")], args.jobs, Trial)
        audit(root, args.jobs, False)


if __name__ == "__main__":
    main()
