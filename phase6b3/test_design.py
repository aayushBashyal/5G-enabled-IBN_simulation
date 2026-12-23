"""Design invariants independent of Simu5G."""

from collections import Counter
from pathlib import Path
import tempfile
import unittest

from phase2.workload import NS
from phase6b.design import slice_workload
from .design import Calibration, design, workload, FITS, LEVELS
from .publish import plot


class RegisteredPilot(unittest.TestCase):
    def setUp(self):
        self.arms = design()

    def test_design_and_seeds(self):
        self.assertEqual(self.arms, design())
        self.assertEqual(
            Counter(Calibration.split(p) for p in self.arms.values()),
            dict(development=48, train=90, validation=54),
        )
        self.assertEqual(sum("-check-" in k for k in self.arms), 24)
        self.assertEqual(
            set(p["seed"] for p in self.arms.values() if p["episode"]), set(range(104, 120))
        )
        self.assertFalse(any(300 <= p["seed"] <= 309 for p in self.arms.values()))
        for fit in FITS:
            rows = [self.arms[f"t-{fit}-{i:02}"] for i in range(1, 31)]
            self.assertEqual(sum(p["seconds"] for p in rows), 1080)
            for i, p in enumerate(rows):
                ref = self.arms[f"t-11-{i + 1:02}"]
                self.assertEqual(p, dict(ref, fit=fit, policy_seed=p["policy_seed"]))
                self.assertEqual(p["checkpoint"], 2 * (i // 2))

    def test_scaled_demand_only_changes_ordinary(self):
        p = self.arms["d-1-10-same"]
        base, events = slice_workload(p)
        scaled, e = workload(p)
        self.assertEqual(events, e)

        def other(rows):
            return [x for x in rows if x[2] != "ordinary"]

        for k in base:
            self.assertEqual(other(base[k]), other(scaled[k]))
        self.assertEqual(sorted(p["levels"]), LEVELS)
        y, _ = workload(self.arms["d-1-20-same"])

        def count(trace):
            return sum(
                size
                for port, group in trace.items()
                if port % 2 == 0
                for _, size, role in group
                if role == "ordinary"
            )

        self.assertTrue(1.9 < count(y) / count(scaled) < 2.1)

    def test_rotation_and_identity(self):
        x, _ = workload(self.arms["v-202-rule"])
        z, _ = workload(self.arms["v-202-shift-rule"])
        for port, values in x.items():
            self.assertEqual(
                sorted(((t + 10 * NS) % (30 * NS), b, r) for t, b, r in values), z[port]
            )

    def test_authority_and_contract(self):
        p = design(False)["smoke"]
        with tempfile.TemporaryDirectory() as d:
            Calibration.prepare(Path(d), p)
            self.assertEqual(
                len((Path(d) / "authority.txt").read_text().splitlines()), p["seconds"] - 1
            )
        cfg = {}
        Calibration.configure(p, cfg, [20] * p["seconds"])
        self.assertEqual(cfg["strong_points"], 10)
        self.assertEqual(cfg["contracts"], p["contracts"])

    def test_matched_ordinary_reference(self):
        for seed in (202, 203, 204):
            prefix = f"v-{seed}-"
            ref, _ = workload(self.arms[prefix + "normal"])
            mixed, _ = workload(self.arms[prefix + "rule"])
            for port in ref:
                self.assertEqual(
                    [r for r in ref[port] if r[2] == "ordinary"],
                    [r for r in mixed[port] if r[2] == "ordinary"],
                )

    def test_plot_preserves_missing_first_loss(self):
        rows = [
            dict(
                fit=fit,
                episode=i,
                scored=20,
                choices=10,
                next_epsilon=0.4,
                reward=0.5,
                loss="0.03" if i > 2 else "",
            )
            for fit in FITS
            for i in range(2, 31, 2)
        ]
        self.assertEqual(plot(rows).count("<circle"), 45 * 4 - 3)
        with self.assertRaises(ValueError):
            plot(rows[:-1])
