import csv
import json
import unittest
from pathlib import Path

from phase4b.__main__ import sha
from .__main__ import demand, plan, levels, LEVELS


class CalibrationTests(unittest.TestCase):
    def test_design_and_matched_inputs(self):
        runs = plan(True)
        self.assertEqual(len(runs), 24)
        self.assertEqual({p["seed"] for p in runs.values()}, {0, 7})
        self.assertNotEqual(levels(0), levels(7))
        self.assertEqual(set(levels(0)), set(LEVELS))
        base = demand(runs["0-10-scaled"])
        for cap in (20, 100):
            self.assertEqual(demand(runs[f"0-{cap}-fixed"]), base)
            self.assertEqual(runs[f"0-{cap}-relative"]["budget"], cap * 800000)
            self.assertEqual(runs[f"0-{cap}-legacy"]["budget"], 8000000)

    def test_reports(self):
        evidence = Path(__file__).parent / "evidence"
        for f, digest in json.loads((evidence / "registry.json").read_text())["reports"].items():
            self.assertEqual(sha(evidence / f), digest)
        with (evidence / "blocks.csv").open() as table:
            data = list(csv.DictReader(table))
        self.assertEqual(len(data), 144)
        for r in data:
            self.assertLess(
                abs(float(r["demand_ratio"]) * 100 / float(r["expected_udp_pct"]) - 1), 0.15
            )
            self.assertGreaterEqual(int(r["sent_packets"]), int(r["unseen_gnb_packets"]))
