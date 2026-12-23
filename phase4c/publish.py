"""Build a compact evidence directory from a verified complete pilot, never overwrite."""

import argparse
import json
import shutil
from pathlib import Path

from phase4b.__main__ import sha, write


def publish(src, out):
    info = json.loads((src / "provenance.json").read_text())
    plan = src.parent / "plan.json"
    spec = json.loads(plan.read_text())
    stage = spec["stage"]
    if not spec["pilot"] or sha(plan) != info["plan"] or len(spec["arms"]) != 24:
        raise ValueError("Expected a verified pilot")
    selected = {
        "phase4c": ["runs", "blocks"],
        "phase5": ["runs", "paired", "checks", "decisions"],
        "phase6a": ["runs", "paired", "clock", "coverage"],
    }[stage]
    for name, digest in info["reports"].items():
        if Path(name).name != name or sha(src / name) != digest:
            raise ValueError("Report changed")
    out.mkdir()
    for name in selected:
        file = name + ".csv"
        if file not in info["reports"]:
            raise ValueError(file)
        shutil.copyfile(src / file, out / file)
    # Keep trace and transition hashes without committing bulky local logs.
    write(
        out / "registry.json",
        dict(
            stage=stage,
            controller=spec["source"]["controller_files"],
            provenance_sha256=sha(src / "provenance.json"),
            **{k: v for k, v in info.items() if k != "inputs"},
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("destination", type=Path)
    a = parser.parse_args()
    publish(a.analysis, a.destination)
