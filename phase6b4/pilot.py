"""Freeze the schedule and source files before the first run."""

import json
import tempfile
from pathlib import Path
from phase3.__main__ import ROOT
from phase4b.__main__ import sha, write
from phase6b.runner import source, batch
from .design import Diagnostic, PROTOCOL, design, LEGACY

IMAGE = "5g-enabled-ibn-simulation:phase6b4"


def sources(image, cls):
    src = source(image, cls.modules)
    src["record_radio"] = True
    for file in (
        "__init__.py",
        "design.py",
        "protocol.md",
        "pilot.py",
        "Dockerfile",
        "reference/fit-37-30.npz",
    ):
        name = "phase6b4/" + file
        src["source_sha256"][name] = sha(ROOT / name)
    if src["source_sha256"][name] != LEGACY:
        raise ValueError("Changed legacy policy")
    return src


def register(image, pilot):
    src = sources(image, Diagnostic)
    (ROOT / "results").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="phase6b4-", dir=ROOT / "results"))
    write(
        root / "design.json",
        dict(stage="phase6b4", pilot=pilot, source=src, protocol=PROTOCOL, arms=design(pilot)),
    )
    print(root, flush=True)
    return root


def load(root):
    s = json.loads((root / "design.json").read_text())
    if s != dict(
        stage="phase6b4",
        pilot=s["pilot"],
        source=s["source"],
        protocol=PROTOCOL,
        arms=design(s["pilot"]),
    ):
        raise ValueError("Unregistered study")
    return s


def collect(root, jobs):
    spec = load(root)
    batch(
        root,
        spec,
        [k for k in spec["arms"] if k.startswith("d-") or k == "smoke"],
        jobs,
        Diagnostic,
    )
