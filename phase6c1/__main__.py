"""Run or replay one-decision, matched Phase 5 budget trials."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from phase3.__main__ import CODE, ROOT, invoke
from phase4b.__main__ import sha, write
from phase6b.runner import source, batch, locked
from phase6b4.pilot import IMAGE
from .design import Study, PROTOCOL, design


def sources(image):
    src = source(image, Study.modules)
    src["record_radio"] = True
    for name in (
        "phase2/__main__.py",
        "phase6b3/design.py",
        "phase6b4/design.py",
        "phase6b4/pilot.py",
        "phase6c1/__init__.py",
        "phase6c1/design.py",
        "phase6c1/__main__.py",
        "phase6c1/protocol.md",
    ):
        src["source_sha256"][name] = sha(ROOT / name)
    return src


def plan(src, pilot):
    return dict(stage="phase6c1", pilot=pilot, source=src, protocol=PROTOCOL, arms=design(pilot))


def load(root):
    s = json.loads((root / "design.json").read_text())
    if type(s["pilot"]) is not bool or s != plan(s["source"], s["pilot"]):
        raise ValueError("Modified plan")
    for base, key in ((ROOT, "source_sha256"), (CODE / "ibn", "controller_files")):
        for name, h in s["source"][key].items():
            path = (base / name).resolve()
            if not path.is_relative_to(base) or sha(path) != h:
                raise ValueError(f"Source mismatch for {name}")
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument("--pilot", action="store_true")
    modes.add_argument("--resume", type=Path)
    modes.add_argument("--analyze", type=Path)
    ap.add_argument("--image", default=IMAGE)
    ap.add_argument("--collect-only", action="store_true")
    ap.add_argument("--jobs", type=int, choices=range(1, 7), default=4)
    args = ap.parse_args()
    if args.analyze and args.collect_only:
        ap.error("Select either collection or replay")
    for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[var] = "1"
    root = args.resume or args.analyze
    if root is None:
        spec = plan(sources(args.image), args.pilot)
        (ROOT / "results").mkdir(exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix="phase6c1-", dir=ROOT / "results"))
        write(root / "design.json", spec)
        print(root, flush=True)
    root = root.resolve()
    with locked(root):
        spec = load(root)
        if not args.analyze:
            if args.resume and spec["source"] != sources(args.image):
                raise ValueError("Provenance changed")
            batch(root, spec, spec["arms"], args.jobs, Study)
        if not args.collect_only:
            load(root)
            subprocess.run(
                invoke("audit6c1", root, "--jobs", str(min(4, args.jobs))), cwd=CODE, check=True
            )


if __name__ == "__main__":
    main()
