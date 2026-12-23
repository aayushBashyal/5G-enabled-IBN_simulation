"""Export compact, verified pilot evidence. The raw trajectories stay in results/."""

import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from phase3.__main__ import CODE, invoke, ROOT
from phase4b.__main__ import sha, write
from .design import FITS
from .pilot import load

TABLES = dict(runs=192, clock=4, checks=16, learning=45, validation=8, paired=48, offline=15)
COLORS = ("#005D92", "#B94612", "#087564")


def plot(data):
    """Draw all three fits on shared scales. Leave pre-update losses blank."""
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="750" viewBox="0 0 1080 750" role="img" aria-labelledby="title desc">',
        '<title id="title">Phase 6B.3 training across three initializations</title>',
        '<desc id="desc">Fifteen pairs of episodes per fit. Top panels show distinct options and exploration, bottom panels show reward and Huber loss.</desc>',
        '<rect width="1080" height="750" fill="white"/>',
        '<g font-family="DejaVu Sans,sans-serif" fill="#183249">',
    ]

    def text(x, y, word, size=14, bold=400, anchor="start"):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{bold}" text-anchor="{anchor}">{word}</text>'
        )

    def line(x, y, x2, y2, color="#d9e4ed", width=1):
        svg.append(f'<path d="M{x} {y}L{x2} {y2}" stroke="{color}" stroke-width="{width}"/>')

    text(32, 39, "Phase 6B.3   /   Dueling Double DQN", 24, 700)
    text(
        32, 68, "Each point covers two episodes. All three fits use the same workload sequence.", 15
    )
    groups = []
    for i, (fit, color) in enumerate(zip(FITS, COLORS, strict=True)):
        rows = sorted((r for r in data if int(r["fit"]) == fit), key=lambda r: int(r["episode"]))
        if [int(r["episode"]) for r in rows] != list(range(2, 31, 2)):
            raise ValueError("Missing training pair")
        groups.append(rows)
        x = 696 + 115 * i
        line(x, 34, x + 23, 34, color, 3)
        text(x + 29, 39, "Fit " + str(fit))

    panels = [
        ("choices", "Scored steps with a choice", lambda r: int(r["choices"]) / int(r["scored"])),
        (
            "next_epsilon",
            "Exploration probability after each pair",
            lambda r: float(r["next_epsilon"]),
        ),
        ("reward", "Mean observed reward", lambda r: float(r["reward"])),
        ("loss", "Mean Huber loss per update", lambda r: float(r["loss"])),
    ]
    for j, (key, label, value) in enumerate(panels):
        x = 84 + 520 * (j % 2)
        y = 136 + 300 * (j // 2)
        w, h = 420, 188
        vals = [value(r) for r in data if r[key]]
        lo = min(0, min(vals))
        hi = 1 if j < 2 else max(0, max(vals)) * 1.08 or 1
        text(x, y - 23, label, 17, 700)
        for i in range(5):
            t = y + h * (1 - i / 4)
            line(x, t, x + w, t)
            v = lo + (hi - lo) * i / 4
            text(x - 9, t + 4, f"{v:.0%}" if j < 2 else f"{v:.3f}", 12, anchor="end")
        for i in range(15):
            text(x + w * i / 14, y + h + 20, 2 * i + 2, 12, anchor="middle")
        text(x + w / 2, y + h + 42, "Episodes collected", 13, anchor="middle")
        for color, rows, dash in zip(COLORS, groups, ("none", "7 3", "2 3"), strict=True):
            coords = [
                (x + w * i / 14, y + h * (hi - value(r)) / (hi - lo))
                for i, r in enumerate(rows)
                if r[key]
            ]
            points = " ".join(f"{a:.2f},{b:.2f}" for a, b in coords)
            svg.append(
                f'<polyline points="{points}" stroke="{color}" stroke-width="2.4" fill="none" stroke-dasharray="{dash}"/>'
            )
            for a, b in coords:
                svg.append(f'<circle cx="{a:.2f}" cy="{b:.2f}" r="2.9" fill="{color}"/>')
    text(
        32,
        714,
        "Changing traffic affects reward. Missing loss means the replay buffer had fewer than 64 records.",
        14,
    )
    text(
        32,
        736,
        "Use the paired validation runs to compare service outcomes. Coincident lines overlap.",
        14,
    )
    return "\n".join(svg + ["</g></svg>", ""])


def publish(src, out, history=None):
    root = src.parent
    design = load(root)
    plan = json.loads((root / "plan.json").read_text())
    info = json.loads((src / "provenance.json").read_text())
    if (
        not design["pilot"]
        or info["stage"] != "phase6b3"
        or not info["gate"]["passed"]
        or not info["selection"]
        or info["plan"] != sha(root / "plan.json")
        or info["design"] != sha(root / "design.json")
        or plan["design_sha256"] != info["design"]
        or plan["arms"] != design["arms"]
        or info["protocol"] != design["protocol"]
        or set(info["inputs"]) != set(design["arms"])
        or set(info["reports"]) != {k + ".csv" for k in (*TABLES, "decisions")}
    ):
        raise ValueError("Expected a verified full pilot")
    for base, files in (
        (ROOT, plan["source"]["source_sha256"]),
        (CODE / "ibn", plan["source"]["controller_files"]),
        (CODE / "ibn", {k + ".py": v for k, v in info["analysis"].items()}),
        (root / "models", info["models"]),
        (src, info["reports"]),
    ):
        for filename, digest in files.items():
            if sha(base / filename) != digest:
                raise ValueError("Changed file " + filename)
    tables = {}
    for name, n in TABLES.items():
        with (src / (name + ".csv")).open() as f:
            tables[name] = list(csv.DictReader(f))
        if len(tables[name]) != n:
            raise ValueError("Unexpected table size " + name)
    if {r["run"] for r in tables["runs"]} != set(design["arms"]):
        raise ValueError("Run list changed")
    for r in tables["learning"]:
        name = f"fit-{int(r['fit'])}-{int(r['episode']):02}.npz"
        if info["models"][name] != r["sha256"]:
            raise ValueError("Checkpoint changed")
    chart = plot(tables["learning"])
    registry = {k: v for k, v in info.items() if k not in ("inputs", "models")}
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / "training_clock.csv"
        subprocess.run(invoke("time63", src.resolve(), probe), cwd=CODE, check=True)
        registry["training_clock"] = dict(
            script_sha256=sha(CODE / "ibn" / "time63.py"), sha256=sha(probe)
        )
        prior = Path(tmp) / "history.csv"
        if history:
            subprocess.run(invoke("history63", history.resolve(), prior), cwd=CODE, check=True)
            registry["history"] = dict(
                provenance_sha256=sha(history / "provenance.json"), sha256=sha(prior)
            )
        out.mkdir()
        shutil.copyfile(probe, out / probe.name)
        if history:
            shutil.copyfile(prior, out / prior.name)
    for name in TABLES:
        shutil.copyfile(src / (name + ".csv"), out / (name + ".csv"))
    (out / "learning.svg").write_text(chart)
    write(
        out / "registry.json",
        dict(
            **registry,
            controller=plan["source"]["controller_files"],
            source_sha256=plan["source"]["source_sha256"],
            image_id=plan["source"]["image_id"],
            provenance_sha256=sha(src / "provenance.json"),
            chart_sha256=sha(out / "learning.svg"),
            publisher_sha256=sha(Path(__file__)),
        ),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("analysis", type=Path)
    ap.add_argument("destination", type=Path)
    ap.add_argument(
        "--history", type=Path, help="Verified Phase 6B analysis for historical comparisons"
    )
    args = ap.parse_args()
    publish(args.analysis, args.destination, args.history)
