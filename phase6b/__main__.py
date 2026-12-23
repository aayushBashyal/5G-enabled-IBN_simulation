"""Reproduce a development audit or the complete isolated Phase 6B study."""

import argparse
import os
from pathlib import Path
import subprocess
from phase3.__main__ import CODE, ROOT, invoke
from phase4b.__main__ import sha, write
from .runner import create, locked, diagnostics, batch, source, read_design
from .design import Study, FITS


class Training(Study):
    controller = "live6b"
    modules = (*Study.modules, "q6b", "live6b", "fit6b")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pilot", action="store_true")
    group.add_argument("--resume", type=Path)
    group.add_argument("--analyze", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=4)
    parser.add_argument("--image", default="5g-enabled-ibn-simulation:phase6a")
    parser.add_argument("--simulate-only", action="store_true")
    args = parser.parse_args()
    if args.analyze and args.simulate_only:
        parser.error("Choose analysis or simulation")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    root = (args.resume or args.analyze or create(args.image, args.pilot)).resolve()
    with locked(root):
        design = read_design(root)
        if not args.analyze:
            src = source(args.image, Training.modules)
            if any(
                src[k] != v for k, v in design["source"].items() if k != "controller_files"
            ) or any(
                src["controller_files"][k] != v
                for k, v in design["source"]["controller_files"].items()
            ):
                raise ValueError("Recorded simulator or controller revision changed")
            diagnostics(root, args.jobs)
            src["source_sha256"]["phase6b/__main__.py"] = sha(ROOT / "phase6b" / "__main__.py")
            src["source_sha256"]["phase6b/protocol.md"] = sha(ROOT / "phase6b" / "protocol.md")
            spec = dict(design, source=src, design_sha256=sha(root / "design.json"))
            if (root / "plan.json").exists():
                if read_design_plan(root, design) != spec:
                    raise ValueError("Use the original training code")
            else:
                write(root / "plan.json", spec)
            if design["pilot"]:
                for previous in range(0, 21, 2):
                    subprocess.run(invoke("fit6b", root, str(previous)), check=True, cwd=CODE)
                    if previous < 20:
                        names = [
                            f"t-{fit}-{e:02}" for e in (previous + 1, previous + 2) for fit in FITS
                        ]
                        batch(root, spec, names, args.jobs, Training)
                batch(
                    root, spec, [n for n in spec["arms"] if n.startswith("v-")], args.jobs, Training
                )
        if not args.simulate_only:
            read_design_plan(root, design)
            subprocess.run(invoke("audit6b", root, "--jobs", str(args.jobs)), cwd=CODE, check=True)


def read_design_plan(root, design):
    import json

    spec = json.loads((root / "plan.json").read_text())
    if any(spec[k] != v for k, v in design.items() if k != "source") or spec[
        "design_sha256"
    ] != sha(root / "design.json"):
        raise ValueError("Unexpected training plan")
    return spec


if __name__ == "__main__":
    main()
