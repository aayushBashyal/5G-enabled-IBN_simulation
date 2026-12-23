"""Recount the main endpoint from the ordinary-only stream and raw delivery times."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from phase2.workload import UES, flow_packets, schedule


def candidates(seed, seconds):
    # Generate the ordinary application with all extra senders switched off.
    # No policy record, exchange label, socket selector or Python audit is used.
    intervals = schedule(seed, seconds, "attack")
    keys = set()
    for ue in range(UES):
        port = 10000 + 2 * ue
        events = [e for e in intervals if ue in e["sources"]]
        for t, size, _ in flow_packets(seed, seconds, port, []):
            if any(e["start_ns"] <= t < e["end_ns"] for e in events):
                keys.add((port, t, size))
    return keys


def recount(path, expected):
    seen = Counter()
    delivered = 0
    with path.open() as f:
        rows = csv.reader(f)
        if next(rows) != "port seq bytes sent_ns queued_ns pulled_ns dropped_ns received_ns".split():
            raise ValueError("Unexpected packet ledger")
        for port, _, length, t, _, _, _, rx in rows:
            key = int(port), int(t), int(length)
            if key in expected:
                seen[key] += 1
                if int(rx) >= 0:
                    delivered += int(length)
    if seen.keys() != expected or any(n != 1 for n in seen.values()):
        raise ValueError(f"Missing or ambiguous ordinary send in {path}")
    return sum(size for _, _, size in expected), delivered


def compare_segments(analysis, seeds, scenario):
    """Compare ordinary service for exactly the same UE and active time segment."""
    changes = {"higher": 0, "lower": 0, "equal": 0}
    for seed in seeds:
        arms = []
        for policy in ("ue", "flow"):
            data = {}
            path = analysis / "separate" / policy / f"{seed}-{scenario}" / "active_ordinary.csv"
            with path.open() as f:
                for row in csv.DictReader(f):
                    key = row["ue"], row["start_ns"], row["end_ns"]
                    if key in data:
                        raise ValueError(f"Repeated active segment in {path}")
                    data[key] = int(row["sent_bytes"]), int(row["delivered_bytes"])
            arms.append(data)
        ue, flow = arms
        if ue.keys() != flow.keys():
            raise ValueError("Different active UE segments")
        for k, (demand, delivered) in ue.items():
            if demand != flow[k][0]:
                raise ValueError("Ordinary segment demand differs")
            if demand:
                delta = flow[k][1] - delivered
                changes["higher" if delta > 0 else "lower" if delta < 0 else "equal"] += 1
    return changes


def verify(analysis):
    root = analysis.parent
    plan = json.loads((root / "plan.json").read_text())
    keys = {s: candidates(s, plan["seconds"]) for s in plan["seeds"]}
    todo = {(layout, policy, seed, case) for layout in plan["layouts"] for policy in plan["policies"]
            for seed in keys for case in plan["scenarios"] if case in ("attack", "mixed")}
    total = len(todo)
    if not total:
        raise ValueError("This check requires a mixed or attack run")
    with (analysis / "runs.csv").open() as f:
        for r in csv.DictReader(f):
            if r["scenario"] not in ("attack", "mixed"):
                continue
            arm = r["layout"], r["policy"], int(r["seed"]), r["scenario"]
            if arm not in todo:
                raise ValueError(f"Unplanned or repeated result {arm}")
            todo.remove(arm)
            layout, policy, seed, name = arm
            raw = root / layout / policy / f"{seed}-{name}" / "packets.csv"
            sent, received = recount(raw, keys[seed])
            if (sent, received) != (int(r["active_ordinary_sent_bytes"]),
                                    int(r["active_ordinary_delivered_bytes"])):
                raise ValueError(f"Ordinary byte counts disagree in {raw}")
    if todo:
        raise ValueError(f"Missing results for {todo}")
    print(f"Independently verified ordinary delivery in {total} runs")
    for case in plan["scenarios"]:
        if case in ("attack", "mixed"):
            print(case, "ordinary delivery per UE segment, separate flow vs UE",
                  compare_segments(analysis, keys, case))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    verify(parser.parse_args().analysis.resolve())
