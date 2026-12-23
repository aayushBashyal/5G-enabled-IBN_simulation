"""Check the development split, timing randomization and paired inputs without Docker."""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from phase2.workload import NS, stream
from phase4b.workload import profile
from phase6b4.design import workload
from .design import design, Study, PROTOCOL, CONDITIONS, SEEDS
from .__main__ import load, plan


class Phase6C1Design(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arms = design()

    def test_blocks(self):
        self.assertEqual(self.arms, design())
        self.assertEqual(len(self.arms), 160)
        self.assertEqual(len(design(False)), 5)
        self.assertEqual({p["seed"] for p in design(False).values()}, {7})
        self.assertEqual(set(SEEDS), set(range(40, 48)))
        self.assertEqual(Counter(p["seed"] for p in self.arms.values()), dict.fromkeys(SEEDS, 20))
        self.assertEqual(
            Counter(p["condition"] for p in self.arms.values()), dict.fromkeys(CONDITIONS, 40)
        )
        for p in self.arms.values():
            self.assertEqual(Study.split(p), "development")
            for pct in PROTOCOL["budgets"]:
                self.assertEqual(dict(p, pct=pct), self.arms[f"{p['group']}-{pct}"])

    def test_seed_permissions_are_local(self):
        for seed in SEEDS:
            with self.assertRaises(ValueError):
                profile(seed)
            with self.assertRaises(ValueError):
                profile(seed, learning=True)
        for seed in (39, 48, 104, 202, 300, 309):
            with self.assertRaises(ValueError):
                profile(seed, branch_study=True)
            with self.assertRaises(ValueError):
                Study.split(dict(seed=seed))

    def test_controller_receives_no_episode_or_identity(self):
        for p in self.arms.values():
            cfg = {}
            Study.configure(p, cfg, [])
            self.assertFalse(
                set(cfg)
                & {
                    "group",
                    "layout",
                    "case",
                    "seed",
                    "condition",
                    "variant",
                    "levels",
                    "seconds",
                    "truth",
                }
            )
            self.assertEqual(cfg["policy_seed"], 0)
            self.assertEqual(cfg["budget_bps"], p["mbps"] * 800000)
            self.assertEqual(cfg["intervention"]["assigned_pct"], p["pct"])
            self.assertEqual(cfg["contracts"][0]["purpose"], "balanced")

    def test_slice_not_selected_by_controller_outcomes(self):
        starts = []
        for seed in SEEDS:
            p = self.arms[f"s{seed}-same10-80"]
            o = stream(seed, "window6b", p["variant"]).randrange(0, 46)
            starts.append(o)
            self.assertEqual(
                {q["variant"] for q in self.arms.values() if q["seed"] == seed}, {p["variant"]}
            )
        self.assertGreater(len(set(starts)), 1)
        self.assertLessEqual(PROTOCOL["last"] + PROTOCOL["horizon"] + 2, PROTOCOL["seconds"])

    def test_layout_does_not_change_demand(self):
        a = self.arms["s40-same10-80"]
        b = self.arms["s40-split10-80"]
        self.assertEqual(workload(a), workload(b))
        _, events = workload(a)
        active = sum(e["end_ns"] - e["start_ns"] for e in events if e["role"] == "attack")
        self.assertTrue(3 * NS <= active <= 16 * NS)
        _, crowd = workload(self.arms["s40-crowd10-80"])
        self.assertTrue(crowd and all(e["role"] == "busy" for e in crowd))

    def test_changed_plan_is_rejected(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            s = plan({"controller_files": {}, "source_sha256": {}}, False)
            s["arms"]["s7-split10-90"]["pct"] = 95
            (root / "design.json").write_text(json.dumps(s))
            with self.assertRaisesRegex(ValueError, "Modified plan"):
                load(root)
