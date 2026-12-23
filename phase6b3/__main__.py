"""Calibrate, gate, fit and validate the registered Phase 6B.3 study."""

import argparse
import json
import os
from pathlib import Path
import subprocess

from phase3.__main__ import ROOT, CODE, invoke
from phase4b.__main__ import sha, write
from phase6b.runner import locked, batch, source
from .design import Calibration, FITS
from .pilot import collect, register, load


class Training(Calibration):
    modules = (*Calibration.modules, "q63", "fit63", "live6b", "fit6b", "q6b")


def prepare(root, spec, image):
    src = source(image, Training.modules)
    prior = spec["source"]
    for k in ("source_sha256", "controller_files"):
        for name, digest in prior[k].items():
            path = ROOT / name if k == "source_sha256" else CODE / "ibn" / name
            if sha(path) != digest:
                raise ValueError("Use archived source for " + name)
    if any(v != src[k] for k, v in prior.items() if k not in ("source_sha256", "controller_files")):
        raise ValueError("Image or source mismatch")
    src["source_sha256"].update(prior["source_sha256"])
    src["source_sha256"]["phase6b3/__main__.py"] = sha(Path(__file__))
    return dict(spec, source=src, design_sha256=sha(root / "design.json"))


def analyze(root, jobs, preflight=False):
    cmd = invoke("audit63", root, "--jobs", str(jobs))
    if preflight:
        cmd.append("--preflight")
    result = subprocess.run(cmd, cwd=CODE, stdout=subprocess.PIPE, text=True)
    print(result.stdout, flush=True)
    result.check_returncode()
    out = Path(result.stdout.strip().splitlines()[-1])
    return json.loads((out / "provenance.json").read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    g = parser.add_mutually_exclusive_group()
    g.add_argument("--pilot", action="store_true")
    g.add_argument("--calibrate", action="store_true")
    g.add_argument("--resume", type=Path)
    g.add_argument("--analyze", type=Path)
    parser.add_argument("--image", default="5g-enabled-ibn-simulation:phase6a")
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=4)
    args = parser.parse_args()
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    root = (
        args.resume or args.analyze or register(args.image, args.pilot or args.calibrate)
    ).resolve()
    with locked(root):
        spec = load(root)
        if args.analyze:
            analyze(root, args.jobs, preflight=spec["pilot"] and not (root / "plan.json").exists())
            return
        plan = prepare(root, spec, args.image)
        collect(root, args.jobs)
        if not spec["pilot"]:
            analyze(root, args.jobs)
            return
        audit = analyze(root, args.jobs, True)
        if not audit["gate"]["passed"]:
            raise SystemExit("Opportunity gate failed. Training withheld.")
        if args.calibrate:
            return
        path = root / "plan.json"
        if path.exists():
            if json.loads(path.read_text()) != plan:
                raise ValueError("Training code changed")
        else:
            write(path, plan)
        for previous in range(0, 31, 2):
            subprocess.run(invoke("fit63", root, str(previous)), cwd=CODE, check=True)
            if previous < 30:
                names = [f"t-{f}-{e:02}" for e in (previous + 1, previous + 2) for f in FITS]
                batch(root, plan, names, args.jobs, Training)
        batch(root, plan, [n for n in plan["arms"] if n.startswith("v-")], args.jobs, Training)
        analyze(root, args.jobs)


if __name__ == "__main__":
    main()
