"""Regression checks for the registered pilot. No container required."""

import unittest
from collections import Counter
from phase2.workload import NS
from phase4b.workload import profile
from .design import FITS, Study, plan, slice_workload


class TestDesign(unittest.TestCase):
    def setUp(self):
        self.arms = plan(True)

    def test_exclusive_seeds(self):
        self.assertEqual(self.arms, plan(True))
        self.assertEqual(
            Counter(Study.split(p) for p in self.arms.values()),
            {"train": 60, "development": 24, "validation": 57},
        )
        self.assertEqual(
            set(a["seed"] for a in self.arms.values() if a["episode"]), set(range(104, 120))
        )
        self.assertEqual([*plan(False)], ["smoke"])
        self.assertEqual(
            set(a["seed"] for a in self.arms.values() if a["checkpoint"] and not a["episode"]),
            {202, 203, 204},
        )
        # The shared profile constructor now also supports the separate 6B.4
        # validation families. None may enter this earlier experiment.
        for seed in (205, 206, 207):
            self.assertEqual(profile(seed, learning=True)["seed"], seed)
            self.assertNotIn(seed, {p["seed"] for p in self.arms.values()})
            with self.assertRaises(ValueError):
                profile(seed)
        for seed in (100, 103, 120, 200, 201, 208, 300, 309):
            with self.assertRaises(ValueError):
                profile(seed, learning=True)
        with self.assertRaises(ValueError):
            profile(104)

    def test_same_experience_budget(self):
        for fit in FITS:
            data = [self.arms[f"t-{fit}-{e:02}"] for e in range(1, 21)]
            self.assertEqual(sum(p["seconds"] for p in data), 1200)
            self.assertGreater(len(set(p["seconds"] for p in data)), 1)
            for index, p in enumerate(data):
                self.assertEqual(p["checkpoint"], 2 * (index // 2))
                self.assertEqual(p["episode"], index + 1)
                baseline = self.arms[f"t-11-{index + 1:02}"]
                self.assertEqual(p, dict(baseline, fit=fit, policy_seed=p["policy_seed"]))
        for p in self.arms.values():
            self.assertIn(p["start_decision"], range(4, 10))

    def test_shift_is_exact_and_cohorts_are_clipped(self):
        a = self.arms["d-1-10-rule"]
        b = self.arms["d-1-10-shift-rule"]
        x, _ = slice_workload(a)
        y, events = slice_workload(b)
        end = a["seconds"] * NS
        for port, packets in x.items():
            self.assertEqual(
                sorted(((t + b["rotation"] * NS) % end, n, role) for t, n, role in packets), y[port]
            )
        self.assertTrue(all(0 <= e["start_ns"] < e["end_ns"] <= end for e in events))

    def test_episode_length_does_not_rescale_demand(self):
        arm = self.arms["t-11-01"]
        longer, _ = slice_workload(arm)
        short, _ = slice_workload(dict(arm, seconds=42))
        for port, packets in longer.items():
            self.assertEqual([p for p in packets if p[0] < 42 * NS], short[port])
