"""Verify the replay and export compact evidence to a new local directory."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
from statistics import fmean
import tempfile

from phase3.__main__ import CODE, ROOT
from phase4b.__main__ import sha, write
from .__main__ import load
from .design import CONDITIONS
from .figure import figure

TABLES = {
    "runs": 160,
    "coverage": 32,
    "families": 8,
    "contrasts": 128,
    "opportunities": 32,
    "selections": 96,
    "effects": 35,
    "counts": 14,
    "by_seed": 56,
    "stages": 1920,
    "radio": 6080,
}


def read_table(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def save(path, records):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def check(analysis):
    """Validate identity, file inventories, raw contents, scripts and all derived tables."""
    root = analysis.parent
    spec = load(root)
    info = json.loads((analysis / "provenance.json").read_text())
    if (
        not spec["pilot"]
        or info["design"] != sha(root / "design.json")
        or set(info["raw"]) != set(spec["arms"])
        or info["selection"] != "Phase 5"
        or not {"audit6c1.py", "cohort6c1.py", "stats6c1.py"}.issubset(info["analysis"])
    ):
        raise ValueError("Pilot identity, provenance or fallback mismatch")
    for name, h in info["analysis"].items():
        if Path(name).name != name or sha(CODE / "ibn" / name) != h:
            raise ValueError("Analysis revision changed")
    for name, files in info["raw"].items():
        folder = root / name
        real = {
            str(p.relative_to(folder)): sha(p) for p in sorted(folder.rglob("*")) if p.is_file()
        }
        if real != files:
            raise ValueError(f"Raw evidence changed in {name}")
    if {p.name: sha(p) for p in analysis.glob("*.csv")} != info["reports"]:
        raise ValueError("Changed report files")
    tables = {name[:-4]: read_table(analysis / name) for name in info["reports"]}
    eligible = sum(int(c["eligible"]) for c in tables["coverage"])
    counts = dict(TABLES)
    if eligible:
        counts.update(windows=eligible * 5, seconds=eligible * 15)
    if {k: len(v) for k, v in tables.items()} != counts:
        raise ValueError("Incomplete analysis")
    return spec, info, tables


def alignment(tables):
    """Secondary reward decomposition. Changes in observable utility have no authority."""
    by_arm = {w["run"]: w for w in tables.get("windows", [])}
    rows = []
    for c in tables["contrasts"]:
        if c["status"] in ("no_trigger", "incomplete"):
            continue
        x, y = [by_arm[c["group"] + "-" + b] for b in (c["pct"], "80")]
        reward = float(c["reward_delta"])

        def difference(field):
            return float(x[field]) - float(y[field])

        exposure = -0.05 * difference("exposure")
        magnitude = -0.02 * difference("change")
        raw = reward - exposure - magnitude
        rows.append(
            dict(
                group=c["group"],
                seed=c["seed"],
                condition=c["condition"],
                scope=c["scope"],
                pct=c["pct"],
                status=c["status"],
                reward_delta=reward,
                service_before_cost_delta=raw,
                exposure_term_delta=exposure,
                change_term_delta=magnitude,
                higher_reward=reward > 1e-12,
                higher_reward_with_loss=reward > 1e-12 and c["status"] == "loss",
                higher_without_cost_with_loss=raw > 1e-12 and c["status"] == "loss",
            )
        )
    return rows


def contribution(tables):
    """Separate group counts from the four paired alternatives in each group."""
    out = []
    for condition in CONDITIONS:
        groups = [x for x in tables["opportunities"] if x["condition"] == condition]
        for scope in ("harmful", "genuine_only", "no_trigger"):
            cohort = [x for x in groups if x["scope"] == scope]
            comparisons = [
                r
                for r in tables["contrasts"]
                if r["condition"] == condition and r["scope"] == scope and r["score"] != ""
            ]
            improvements = [
                float(x["timely_genuine_pp"]) for x in comparisons if x["status"] == "win"
            ]
            out.append(
                dict(
                    condition=condition,
                    scope=scope,
                    groups=len(cohort),
                    groups_with_win=sum(x["any_one"] == "True" for x in cohort),
                    comparisons=len(comparisons),
                    wins=len(improvements),
                    losses=sum(x["status"] == "loss" for x in comparisons),
                    mean_win_pp=fmean(improvements) if improvements else None,
                )
            )
    return out


def transitions(root, windows):
    """Keep measured next-window changes separate from changes in the action vector."""
    rows = []
    for w in windows:
        tick = int(w["tick"])
        folder = root / w["run"]
        commands = [
            json.loads(line) for line in (folder / "commands.jsonl").read_text().splitlines()
        ]
        before, after = commands[tick - 1 : tick + 1]
        actual = before["final"]
        reference = before["baseline_final"]
        if (
            after["active"] != actual
            or before["branch_pct"] != int(w["pct"])
            or after["branch_reason"] != "follow_up"
        ):
            raise ValueError("Intervention did not reach the next observation")
        changes = [x != y for x, y in zip(actual, reference, strict=True)]
        if any(changes) != (w["pct"] != "80"):
            raise ValueError("Unexpected applied budget")
        rows.append(
            dict(
                run=w["run"],
                group=w["group"],
                tick=tick,
                pct=w["pct"],
                delay_ms=w["delay_ms"],
                changed_parent_caps=sum(changes[:50]),
                changed_child_caps=sum(changes[50:]),
                command_sha256=before["rule_sha256"],
                previous_mbps=sum(before["rates"][:50]) / 1e6,
                previous_mean_queue_packets=before["queue_area_ns"] / 1e9,
                previous_queue_drops=before["queue_drops"],
                next_mbps=sum(after["rates"][:50]) / 1e6,
                next_mean_queue_packets=after["queue_area_ns"] / 1e9,
                next_queue_drops=after["queue_drops"],
                next_phase5_mode=after["mode"],
                next_phase5_sha256=after["rule_sha256"],
            )
        )
    return rows


def publish(analysis, destination):
    if destination.exists():
        raise FileExistsError("Use a new destination")
    spec, info, tables = check(analysis)
    stage = Path(tempfile.mkdtemp(dir=destination.parent, prefix=".phase6c1-"))
    try:
        for name in tables:
            if name not in ("radio", "stages"):
                shutil.copyfile(analysis / (name + ".csv"), stage / (name + ".csv"))
        if tables.get("windows"):
            reward = alignment(tables)
            if reward:
                save(stage / "reward.csv", reward)
            save(stage / "transitions.csv", transitions(analysis.parent, tables["windows"]))
        save(stage / "conditions.csv", contribution(tables))
        (stage / "comparison.svg").write_text(figure(tables["contrasts"]))
        registry = dict(
            stage=spec["stage"],
            design_sha256=info["design"],
            source=spec["source"],
            protocol=spec["protocol"],
            conditions=CONDITIONS,
            analysis=info["analysis"],
            python=info["python"],
            selection=info["selection"],
            provenance_sha256=sha(analysis / "provenance.json"),
            raw_inventory_sha256={
                k: hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()
                for k, v in info["raw"].items()
            },
            reports=info["reports"],
            publisher_sha256=sha(Path(__file__)),
            figure_code_sha256=sha(ROOT / "phase6c1/figure.py"),
            evidence={p.name: sha(p) for p in sorted(stage.iterdir())},
        )
        write(stage / "registry.json", registry)
        stage.rename(destination)
    except BaseException:
        shutil.rmtree(stage)
        raise
    print(destination)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("analysis", type=Path)
    ap.add_argument("destination", type=Path)
    a = ap.parse_args()
    publish(a.analysis.resolve(), a.destination.resolve())
