import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from .__main__ import Intent, plan
from phase4b.__main__ import sha


class Contracts(unittest.TestCase):
    def test_design(self):
        arms = plan(True)
        self.assertEqual(len(arms), 24)
        for seed in (0, 7):
            for layout in ("same", "separate"):
                group = [
                    dict(arms[f"{seed}-{layout}-{name}"], contracts=None)
                    for name in ("latency", "balanced", "continuity")
                ]
                self.assertTrue(group[0] == group[1] == group[2])

    def test_expiry_before_install(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            Intent.prepare(root, plan(True)["withdraw"])
            tape = (root / "authority.txt").read_text().splitlines()
            self.assertEqual(tape[4:6], ["5 1 5050000000", "6 0 0"])

    def test_reports(self):
        evidence = Path(__file__).parent / "evidence"
        hashes = json.loads((evidence / "registry.json").read_text())["reports"]
        for p in evidence.glob("*.csv"):
            self.assertEqual(sha(p), hashes[p.name])
        with (evidence / "decisions.csv").open() as f:
            decisions = list(csv.DictReader(f))
        self.assertEqual(len(decisions), 24 * 11)
        self.assertEqual(sum(r["status"] == "stale" for r in decisions), 3)
        blocked = [r for r in decisions if r["proposed"] == "block"]
        self.assertEqual(len(blocked), 2)
        self.assertTrue(all(r["mode"] == "release" and r["installed"] == "0" for r in blocked))
        with (evidence / "checks.csv").open() as f:
            checks = list(csv.DictReader(f))
        self.assertEqual(len(checks), 17)
        self.assertTrue(all(r["passed"] == "True" for r in checks))
