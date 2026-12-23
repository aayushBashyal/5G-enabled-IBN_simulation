"""Phase 4 must not silently change seed assignments or resume the wrong experiment."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from phase2.workload import split
from .__main__ import pending, pilot
from .verify_labels import above_share


class CollectionTests(unittest.TestCase):
    def test_independent_fair_share_check(self):
        rates = [1_000_000, 4_000_000, 5_000_000]
        self.assertEqual([above_share(rates, i) for i in range(3)], [False, True, True])
        self.assertFalse(above_share([4_000_000, 4_000_000], 1))

    def test_budget_and_purpose_matches(self):
        plan = pilot()
        self.assertEqual((plan["policy"], plan["seconds"]), ("pass", 30))
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(len(pending(Path(temp), plan, {})), 64)
        arms = plan["arms"]
        seeds = {a["seed"] for a in arms}
        self.assertEqual(len(seeds), 8)
        for seed in seeds:
            sub = [a for a in arms if a["seed"] == seed]
            self.assertEqual(len({(a["layout"], a["scenario"]) for a in sub}), 8)
            self.assertEqual(len({a["group"] for a in sub}), 1)
            self.assertNotEqual(split(seed), "test")
            self.assertEqual(len({a["layout"] for a in sub if a["scenario"] in ("control", "attack")}), 1)
            for case in ("mixed", "flash"):
                self.assertEqual({a["layout"] for a in sub if a["scenario"] == case}, {"same", "separate"})

    def test_rejects_edited_plan_and_changed_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan = pilot()
            plan["arms"][0]["seed"] = 300
            with self.assertRaises(ValueError):
                pending(root, plan, {})
            path = root/"same/pass/100-normal"
            path.mkdir(parents=True)
            (path/"manifest.json").write_text(json.dumps(dict(seed=100, layout="same", policy="pass",
                scenario="normal", seconds=30, status="simulated", revision="a")))
            with self.assertRaisesRegex(ValueError, "revision"):
                pending(root, pilot(), dict(revision="b"))
            with patch("phase4.__main__.export_run") as export:
                self.assertEqual(len(pending(root, pilot(), dict(revision="a"))), 63)
                export.assert_called_once_with(path)
