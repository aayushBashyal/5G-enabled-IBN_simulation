"""Protect the small paired development design and the two repositories' boundary."""

from collections import Counter
import unittest

from .__main__ import Learning, plan


class TestDesign(unittest.TestCase):
    def test_registered_pilot(self):
        arms = plan(True)
        self.assertEqual(arms, plan(True))
        self.assertEqual(Counter(a["seed"] for a in arms.values()), {0: 12, 7: 12})
        self.assertEqual(
            Counter(a["seconds"] for a in arms.values()), {60: 2, 20: 4, 24: 4, 15: 14}
        )
        self.assertEqual(list(plan(False)), ["7-smoke"])
        for arm in arms.values():
            self.assertIn(arm["start_decision"], (4, 5, 6))
            self.assertIn("--*.audit.learningReports=true", Learning.options(arm))
            self.assertEqual(arm["contracts"][0]["target_pct"], 95)

    def test_exploration_changes_only_policy(self):
        arms = plan(True)
        for seed in (0, 7):
            for layout in ("same", "separate"):
                base = f"{seed}-{layout}"
                self.assertEqual(
                    dict(arms[base + "-rule"], policy="uniform"), arms[base + "-uniform"]
                )
            normal = arms[f"{seed}-normal"]
            self.assertEqual(dict(normal, defer_tcp=True), arms[f"{seed}-deferred"])
            self.assertEqual(arms[f"{seed}-fast"]["mbps"], 20)
            self.assertEqual(normal["mbps"], 10)

    def test_rule_and_policy_use_same_gate(self):
        for arm in plan(True).values():
            cfg = {}
            Learning.configure(arm, cfg, [20] * arm["seconds"])
            self.assertEqual(cfg["version"], 6)
            self.assertEqual(cfg["contracts"], arm["contracts"])
            self.assertEqual(cfg["policy_seed"], arm["policy_seed"])
            self.assertEqual(cfg["start_decision"], arm["start_decision"])
