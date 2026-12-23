"""Design invariants for the isolated v3 workload."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from .__main__ import plan_for
from .workload import events_for, prepare, profile, traffic


def aggregate(p):
    data = traffic(p, events_for(p))
    return sorted((t, size, purpose) for demand in data.values() for t, size, purpose in demand)


class TestContracts(unittest.TestCase):
    def test_no_reserved_seed(self):
        for mode in ("pilot", "checks", "scores", "handover", "extensions", "radio", "identity"):
            arms = plan_for(mode)
            self.assertTrue({v["seed"] for v in arms.values()} <= {0, 1, 2, 7})
        with self.assertRaises(ValueError):
            profile(seed=300)
        with self.assertRaises(ValueError):
            profile(sockets=1, layout="separate")

    def test_interventions_differ_only_in_requested_action(self):
        plan = plan_for("pilot")
        self.assertEqual(len(plan), 24)
        for name, p in plan.items():
            if name.endswith("keep"):
                self.assertEqual(dict(p, policy="release"), plan[name[:-4] + "release"])

    def test_scale_and_participant_counts(self):
        plan = plan_for("checks")
        self.assertEqual(aggregate(plan["scale25"]), aggregate(plan["scale100"]))
        self.assertEqual(aggregate(plan["few"]), aggregate(plan["distributed"]))

    def test_purpose_twins(self):
        with TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            a.mkdir()
            b.mkdir()
            x, y = (
                prepare(f, profile(case=c, sockets=3)) for f, c in ((a, "attack"), (b, "control"))
            )
            self.assertEqual(x[:2], y[:2])
            self.assertNotEqual(x[2], y[2])
            self.assertEqual(set(x[0][0]), set(x[0][1]))
            for f in (a / "input").iterdir():
                self.assertEqual(f.read_bytes(), (b / "input" / f.name).read_bytes())

    def test_randomized_start_and_nontrivial_shapes(self):
        first = [events_for(profile(seed=i, case="attack"))[0]["start_ns"] for i in (0, 1, 2, 7)]
        self.assertGreater(len(set(first)), 1)
        p = profile(shape="sustained", case="attack")
        self.assertEqual(events_for(p)[0]["start_ns"], 0)
        self.assertEqual(events_for(p)[0]["end_ns"], p["seconds"] * 10**9)
        self.assertGreater(len(events_for(profile(shape="intermittent", case="attack"))), 2)

    def test_pose_profile_cadence(self):
        p = profile(case="normal", pose=True, seconds=12)
        rows = traffic(p, events_for(p))
        poses = [
            [t for t, b, role in stream if role == "pose" and b == 72] for stream in rows.values()
        ]
        present = [v for v in poses if v]
        self.assertEqual(len(present), 4)
        for v in present:
            self.assertEqual(len(v), 1200)
            self.assertEqual({b - a for a, b in zip(v, v[1:])}, {10000000})

    def test_batch_purpose_does_not_change_tcp(self):
        with TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            a.mkdir()
            b.mkdir()
            x, y = (
                prepare(f, profile(case="normal", batch=c))
                for f, c in ((a, "requested"), (b, "redundant"))
            )
            self.assertEqual(x, y)
            self.assertEqual(sum(r["size"] for r in x[1]), 6000000)
            self.assertNotEqual(
                (a / "file_truth.json").read_bytes(), (b / "file_truth.json").read_bytes()
            )

    def test_evidence_integrity(self):
        import json
        import hashlib
        import csv

        root = Path(__file__).parent / "evidence"
        index = json.loads((root / "registry.json").read_text())
        self.assertEqual(
            set(index["artifacts"]), {p.name for p in root.glob("*.csv")} | {"reliability.svg"}
        )
        for filename, digest in index["artifacts"].items():
            self.assertEqual(hashlib.sha256((root / filename).read_bytes()).hexdigest(), digest)
        with (root / "pairs.csv").open() as f:
            pairs = list(csv.DictReader(f))
        self.assertEqual(len(pairs), 24)
        self.assertEqual(
            sum(r["status"] == "matched" and r["followup_s"] == "1" for r in pairs), 11
        )
        with (root / "runs.csv").open() as f:
            runs = list(csv.DictReader(f))
        with (root / "costs.csv").open() as f:
            costs = list(csv.DictReader(f))
        self.assertEqual(
            [(r["experiment"], r["run"]) for r in runs],
            [(r["experiment"], r["run"]) for r in costs],
        )
        for row in costs:
            self.assertEqual(
                int(row["decisions"]), sum(int(row[s]) for s in ("ack", "stale", "abstained"))
            )
            self.assertLessEqual(int(row["with_denial"]), int(row["with_match"]))
            self.assertLessEqual(int(row["with_match"]), int(row["with_meter"]))
        with (root / "cells.csv").open() as f:
            for r in csv.DictReader(f):
                self.assertLessEqual(
                    int(r["genuine_timely_packets"]), int(r["genuine_received_packets"])
                )
                self.assertLessEqual(
                    int(r["genuine_received_packets"]), int(r["genuine_at_gnb_packets"])
                )
                self.assertEqual(
                    bool(r["genuine_delivered_p95_ms"]), int(r["genuine_received_packets"]) > 0
                )
        self.assertEqual(
            len(runs),
            sum(
                index[k]["runs"]
                for k in ("pilot", "checks", "identity", "radio", "extensions", "scores")
            ),
        )
