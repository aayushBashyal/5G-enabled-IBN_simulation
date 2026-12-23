"""Publish the compact evidence and unsmoothed training curves for a verified pilot."""

import argparse
import csv
import json
from pathlib import Path
import shutil
from xml.sax.saxutils import escape

from phase4b.__main__ import sha, write
from .design import FITS
from .runner import read_design

TABLES = {"runs": 141, "clock": 4, "sensitivity": 8, "learning": 30, "validation": 9, "paired": 54}


def plot(data):
    """A vector plot with common axes across all fits and the two-episode update cadence."""
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="490" viewBox="0 0 1040 490" role="img" aria-labelledby="title desc">',
        '<title id="title">Phase 6B training across three initializations</title>',
        '<desc id="desc">Each dot represents two collected episodes or their subsequent optimization steps. Scores use changing workloads.</desc>',
        '<rect width="1040" height="490" fill="#ffffff"/>',
        '<g font-family="DejaVu Sans, sans-serif" fill="#183249">',
    ]

    def text(x, y, value, size=14, anchor="start", weight=400):
        parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-weight="{weight}" font-size="{size}">{escape(str(value))}</text>'
        )

    def line(x, y, x2, y2, color, width=1):
        parts.append(
            f'<path d="M{x} {y} L{x2} {y2}" fill="none" stroke="{color}" stroke-width="{width}"/>'
        )

    text(34, 40, "Phase 6B   /   Dueling Double DQN", 24, weight=700)
    text(34, 70, "One point per two episodes. Each run uses the same sequence of workloads.", 15)
    styles = [("#135FA2", ""), ("#D04D12", "8 4"), ("#077965", "3 3")]
    for i, (fit, (color, dash)) in enumerate(zip(FITS, styles, strict=True)):
        x = 674 + 112 * i
        line(x, 35, x + 23, 35, color, 3)
        text(x + 29, 40, "Fit " + str(fit))
    for j, (key, title) in enumerate(
        (("reward", "Mean observed reward"), ("loss", "Mean Huber loss"))
    ):
        left = 82 + 510 * j
        right = left + 402
        top, bottom = 149, 388
        values = [float(r[key]) for r in data]
        lo = min(0, min(values))
        hi = max(values) * 1.08 or 1
        text(left, 115, title, 18, weight=700)
        for i in range(5):
            y = bottom - (bottom - top) * i / 4
            line(left, y, right, y, "#d8e2ec")
            text(left - 10, y + 5, f"{lo + (hi - lo) * i / 4:.3f}", 12, "end")
        for i in range(10):
            text(left + i * (right - left) / 9, bottom + 22, 2 * (i + 1), 12, "middle")
        text((left + right) / 2, bottom + 45, "Episodes collected", 14, "middle")
        for fit, (color, dash) in zip(FITS, styles, strict=True):
            rows = sorted(
                (r for r in data if int(r["fit"]) == fit), key=lambda r: int(r["episode"])
            )
            if [int(r["episode"]) for r in rows] != list(range(2, 21, 2)):
                raise ValueError("Missing learning curve")
            points = [
                (
                    left + i * (right - left) / 9,
                    bottom - (float(r[key]) - lo) / (hi - lo) * (bottom - top),
                )
                for i, r in enumerate(rows)
            ]
            coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
            pattern = f' stroke-dasharray="{dash}"' if dash else ""
            parts.append(
                f'<polyline points="{coords}" stroke="{color}" stroke-width="2.5" fill="none"{pattern}/>'
            )
            for x, y in points:
                parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3.2" fill="{color}"/>')
    text(
        34,
        473,
        "Changing demand and exploration affect both panels. Use the paired validation results to compare policies.",
        14,
    )
    return "\n".join(parts + ["</g></svg>", ""])


def publish(src, out):
    root = src.parent
    design = read_design(root)
    spec = json.loads((root / "plan.json").read_text())
    info = json.loads((src / "provenance.json").read_text())
    if (
        not design["pilot"]
        or info["stage"] != "phase6b"
        or info["plan"] != sha(root / "plan.json")
        or info["design"] != sha(root / "design.json")
        or set(info["inputs"]) != set(design["arms"])
        or set(info["reports"]) != {n + ".csv" for n in TABLES}
    ):
        raise ValueError("Expected a verified complete pilot")
    tables = {}
    for name, n in TABLES.items():
        p = src / (name + ".csv")
        with p.open() as f:
            tables[name] = list(csv.DictReader(f))
        if sha(p) != info["reports"][p.name] or len(tables[name]) != n:
            raise ValueError("Incomplete or changed report")
    for r in tables["learning"]:
        file = f"fit-{int(r['fit'])}-{int(r['episode']):02}.npz"
        if sha(root / "models" / file) != r["sha256"] or info["models"][file] != r["sha256"]:
            raise ValueError("Checkpoint changed")
    chart = plot(tables["learning"])
    out.mkdir()
    for name in TABLES:
        shutil.copyfile(src / (name + ".csv"), out / (name + ".csv"))
    (out / "learning.svg").write_text(chart)
    write(
        out / "registry.json",
        dict(
            **{k: v for k, v in info.items() if k not in ("inputs", "models")},
            controller=spec["source"]["controller_files"],
            source_sha256=spec["source"]["source_sha256"],
            provenance_sha256=sha(src / "provenance.json"),
            chart_sha256=sha(out / "learning.svg"),
            publisher_sha256=sha(Path(__file__)),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    publish(args.analysis, args.destination)
