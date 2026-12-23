"""Schedule and traffic-pairing tests independent of the simulator."""

from collections import Counter
from pathlib import Path
import unittest

from phase2.workload import NS
from phase4b.__main__ import sha
from .design import Diagnostic, design, workload, LEGACY, FITS


class Schedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = design()

    def test_registered_budget_and_split(self):
        self.assertEqual(self.runs, design())
        self.assertEqual(
            Counter(Diagnostic.split(p) for p in self.runs.values()),
            dict(development=24, train=48, validation=60),
        )
        self.assertEqual(
            {p["seed"] for p in self.runs.values() if Diagnostic.split(p) == "validation"},
            {205, 206, 207},
        )
        with self.assertRaises(ValueError):
            Diagnostic.split(dict(seed=300))
        self.assertEqual(sha(Path(__file__).parent / "reference" / "fit-37-30.npz"), LEGACY)

    def test_capacity_and_radio_hold_demand_fixed(self):
        for suffixes in [
            ("busy10", "busy20", "busyNoTCP", "radio"),
            ("over10", "over20", "overRelease"),
        ]:
            original = workload(self.runs["d-1-" + suffixes[0]])
            for name in suffixes[1:]:
                self.assertTrue(workload(self.runs["d-1-" + name]) == original)

    def test_paired_actor_seeds(self):
        for i in range(1, 9):
            for f in FITS:
                a = self.runs[f"t-service{f}-{i}"]
                b = self.runs[f"t-oracle{f}-{i}"]
                self.assertEqual(dict(a, reward="oracle"), b)
                self.assertEqual(a["checkpoint"], i - 1)
                self.assertEqual(a["levels"][-1][0], a["seconds"])

    def test_validation_rotation(self):
        for seed in (205, 206, 207):
            pre = f"v-{seed}-"
            a, e = workload(self.runs[pre + "0-rule"])
            normal, _ = workload(self.runs[pre + "0-normal"])
            b, _ = workload(self.runs[pre + "1-legacy"])
            duration = sum(x["end_ns"] - x["start_ns"] for x in e if x["role"] == "attack")
            self.assertTrue(3 * NS <= duration <= 21 * NS)
            for k, group in a.items():
                self.assertTrue(
                    sorted(((t + 8 * NS) % (24 * NS), size, r) for t, size, r in group) == b[k]
                )
                self.assertTrue(
                    [x for x in group if x[2] == "ordinary"]
                    == [x for x in normal[k] if x[2] == "ordinary"]
                )
