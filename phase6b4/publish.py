"""Check the audit and retain compact reports outside ignored experiment directories."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from xml.sax.saxutils import escape

from phase3.__main__ import ROOT, CODE, invoke
from phase4b.__main__ import sha, write
from .pilot import load
from .design import FITS, TESTED

TABLES = dict(
    runs=132,
    paths=132 * 12,
    diagnostics=16,
    alignment=50,
    validation=9,
    paired=54,
    learning=48,
    offline=24,
)


def chart(rows):
    """Exact differences in percentage points, with benefit always positive."""
    data = {x["policy"]: x for x in rows}
    if set(data) != set(TESTED):
        raise ValueError("Unexpected policies")
    labels = ["Genuine on time", "Ordinary on", "Harmful delivery", "Queue pressure", "Weakest 10%"]
    subtitles = ["increase", "compromised UEs", "reduction", "reduction", "increase"]
    keys = [
        "timely_genuine",
        "compromised_ordinary",
        "harmful_delivery",
        "pressure_fraction",
        "genuine_tail",
    ]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 592" width="1120" height="592" role="img" aria-labelledby="title desc">',
        '<title id="title">Matched differences from Phase 5</title>',
        '<desc id="desc">Five checks with positive changes in the beneficial direction. Only service fits are eligible.</desc>',
        '<rect width="1120" height="592" fill="#fff"/>',
        '<g font-family="DejaVu Sans,sans-serif">',
    ]

    def text(x, y, s, size=15, color="#15304b", anchor="start", weight=400):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>'
        )

    text(28, 39, "6B.4   /   Service protection compared with Phase 5", 24, weight=700)
    text(
        28,
        69,
        "Percentage-point differences across three seed families and two timings. Positive values favor the listed policy.",
        16,
    )
    for i, (a, b) in enumerate(zip(labels, subtitles, strict=True)):
        x = 293 + 180 * i
        text(x, 111, a, 15, anchor="middle", weight=700)
        text(x, 131, b, 14, anchor="middle")
    text(28, 121, "Policy", 16, weight=700)
    for j, policy in enumerate(TESTED[1:]):
        y = 148 + 46 * j
        label = {"pass": "Release", "legacy": "6B.3 fit 37"}.get(
            policy, policy[:-2].capitalize() + " " + policy[-2:]
        )
        text(28, y + 27, label, 16, weight=700 if policy.startswith("service") else 400)
        for i, k in enumerate(keys):
            x = 293 + 180 * i
            v = (float(data[policy][k]) - float(data["rule"][k])) * (-100 if i in (2, 3) else 100)
            fill, ink = (
                ("#dbf2eb", "#005548")
                if v > 0
                else ("#fde6dc", "#8e3313")
                if v < 0
                else ("#edf2f6", "#15304b")
            )
            svg.append(f'<rect x="{x - 86}" y="{y}" width="172" height="41" rx="4" fill="{fill}"/>')
            text(x, y + 27, f"{v:+.2f}" if v else "0.00", 17, ink, "middle", 700)
    text(
        28,
        548,
        "Only the three service fits can qualify. Every check must be nonnegative before rounding.",
        15,
        weight=700,
    )
    text(
        28,
        574,
        "Oracle fits use simulator labels for training. The weakest group is ranked by timely genuine demand served.",
        14,
    )
    return "\n".join(svg + ["</g></svg>", ""])


def training_pairs(root, fingerprints):
    """Compare matched actor pairs up to their first different enforcement."""
    for episode in range(1, 9):
        for fit in FITS:
            traces = []
            for kind in ("service", "oracle"):
                run = f"t-{kind}{fit}-{episode}"
                path = root / run / "commands.jsonl"
                if sha(path) != fingerprints[run][path.name]:
                    raise ValueError("Training commands changed")
                with path.open() as handle:
                    traces.append([json.loads(line) for line in handle])
            changed = None
            first = None
            for i, (a, b) in enumerate(zip(*traces, strict=True)):
                if a["view"] != b["view"]:
                    raise ValueError("Pre-intervention views differ")
                if a["final"] != b["final"]:
                    first = a["command"]
                    if i + 1 < len(traces[0]):
                        changed = any(
                            traces[0][i + 1][k] != traces[1][i + 1][k]
                            for k in ("queue_area_ns", "queue_drops")
                        )
                    break
            yield dict(
                fit=fit, episode=episode, first_vector_difference=first, next_queue_changed=changed
            )


def validation_actions(root, fingerprints):
    for name in sorted(fingerprints):
        if not name.startswith("v-"):
            continue
        reference = name.rsplit("-", 1)[0] + "-pass"
        for run, filename in (
            (name, "commands.jsonl"),
            (name, "receipts.txt"),
            (reference, "receipts.txt"),
        ):
            if sha(root / run / filename) != fingerprints[run][filename]:
                raise ValueError("Changed validation commands")
        with (root / name / "commands.jsonl").open() as f:
            views = [c for c in map(json.loads, f) if c["view"]]
        modes = Counter(c["mode"] for c in views if sum(c["view"]["mask"]) > 1)
        yield dict(
            run=name,
            policy=name.rsplit("-", 1)[1],
            views=len(views),
            choices=sum(modes.values()),
            matches_release=fingerprints[name]["receipts.txt"]
            == fingerprints[reference]["receipts.txt"],
            **{
                m: modes[m]
                for m in ("release", "hold", "session", "flow", "session_strong", "flow_strong")
            },
        )


def publish(analysis, out, history=None):
    root = analysis.parent
    design = load(root)
    info = json.loads((analysis / "provenance.json").read_text())
    plan = json.loads((root / "plan.json").read_text())
    if not (
        design["pilot"]
        and info["stage"] == "phase6b4"
        and info["selection"]
        and info["design"] == sha(root / "design.json") == plan["design_sha256"]
        and info["plan"] == sha(root / "plan.json")
        and info["protocol"] == plan["protocol"]
        and design["arms"] == plan["arms"]
        and set(info["inputs"]) == set(plan["arms"])
        and set(info["reports"]) == {k + ".csv" for k in (*TABLES, "scores", "radio")}
    ):
        raise ValueError("Complete verified pilot required")
    src = plan["source"]
    for base, files in (
        (ROOT, src["source_sha256"]),
        (CODE / "ibn", src["controller_files"]),
        (CODE / "ibn", {k + ".py": v for k, v in info["analysis"].items()}),
        (root / "models", info["models"]),
        (analysis, info["reports"]),
    ):
        for k, h in files.items():
            if sha(base / k) != h:
                raise ValueError("Changed input " + k)
    tables = {}
    for k, n in TABLES.items():
        with (analysis / (k + ".csv")).open() as f:
            tables[k] = list(csv.DictReader(f))
        if len(tables[k]) != n:
            raise ValueError("Wrong table size " + k)
    if {r["run"] for r in tables["runs"]} != set(plan["arms"]):
        raise ValueError("Run list changed")
    for r in tables["learning"]:
        f = int(r["fit"]) + (1000 if r["objective"] == "oracle" else 0)
        if info["models"][f"fit-{f}-{int(r['episode']):02}.npz"] != r["sha256"]:
            raise ValueError("Changed checkpoint")
    registry = {k: v for k, v in info.items() if k not in ("models", "inputs")}
    registry.update(
        source=src,
        provenance_sha256=sha(analysis / "provenance.json"),
        publisher_sha256=sha(Path(__file__)),
        shared_design_sha256=sha(ROOT / "phase6b3/design.py"),
    )
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name, generate in (("training_pairs", training_pairs), ("actions", validation_actions)):
            comparisons = list(generate(root, info["inputs"]))
            path = stage / (name + ".csv")
            with path.open("w", newline="") as handle:
                writer = csv.DictWriter(
                    handle, fieldnames=list(comparisons[0]), lineterminator="\n"
                )
                writer.writeheader()
                writer.writerows(comparisons)
            registry[name + "_sha256"] = sha(path)
        for k in TABLES:
            shutil.copyfile(analysis / (k + ".csv"), stage / (k + ".csv"))
        for module, srcdir, target in (
            ("time64", analysis, "clock"),
            ("history64", history, "history"),
        ):
            if not srcdir:
                continue
            subprocess.run(
                invoke(module, srcdir.resolve(), stage / (target + ".csv")), cwd=CODE, check=True
            )
            registry[target] = dict(
                sha256=sha(stage / (target + ".csv")),
                script_sha256=sha(CODE / "ibn" / (module + ".py")),
                provenance_sha256=sha(srcdir / "provenance.json"),
            )
        (stage / "validation.svg").write_text(chart(tables["validation"]))
        registry["chart_sha256"] = sha(stage / "validation.svg")
        write(stage / "registry.json", registry)
        shutil.copytree(stage, out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("analysis", type=Path)
    ap.add_argument("destination", type=Path)
    ap.add_argument("--history", type=Path, help="Optional verified Phase 6B.3 analysis")
    args = ap.parse_args()
    publish(args.analysis, args.destination, args.history)
