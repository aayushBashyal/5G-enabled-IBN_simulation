"""Immutable pilot registration and initial collection."""

import tempfile
import json
from phase3.__main__ import ROOT
from phase4b.__main__ import sha, write
from phase6b.runner import batch, source
from .design import Calibration, design, PROTOCOL


def register(image, pilot):
    src = source(image, Calibration.modules)
    for name in ("__init__.py", "design.py", "pilot.py", "protocol.md"):
        src["source_sha256"]["phase6b3/" + name] = sha(ROOT / "phase6b3" / name)
    (ROOT / "results").mkdir(exist_ok=True)
    root = tempfile.mkdtemp(prefix="phase6b3-", dir=ROOT / "results")
    from pathlib import Path

    root = Path(root)
    write(
        root / "design.json",
        dict(stage="phase6b3", pilot=pilot, source=src, protocol=PROTOCOL, arms=design(pilot)),
    )
    print(root, flush=True)
    return root


def load(root):
    spec = json.loads((root / "design.json").read_text())
    if (
        spec["stage"] != "phase6b3"
        or spec["arms"] != design(spec["pilot"])
        or spec["protocol"] != PROTOCOL
    ):
        raise ValueError("Unregistered experiment")
    return spec


def collect(root, jobs):
    spec = load(root)
    batch(
        root,
        spec,
        [k for k in spec["arms"] if k.startswith("d-") or k == "smoke"],
        jobs,
        Calibration,
    )
