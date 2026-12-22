"""Simulation workload invariants."""

import json
import tempfile
import unittest
from pathlib import Path

from .export import export_run
from .workload import NS, SCENARIOS, flow_packets, prepare, schedule, split


class WorkloadTests(unittest.TestCase):
    def test_export_preserves_packet_roles_and_detects_manifest_change(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            counts = prepare(path, 7, 16, "mixed")
            meta = dict(seed=7, seconds=16, scenario="mixed", split=split(7),
                        config="Phase2", status="simulated", workload=counts)
            manifest = path / "manifest.json"
            manifest.write_text(json.dumps(meta))
            export_run(path)
            export_run(path)
            data = json.loads((path / "exchange.json").read_text())
            self.assertEqual(data["schema_version"], 1)
            for port, labels in data["roles"].items():
                lines = (path / "input" / f"{port}.txt").read_text().splitlines()
                self.assertEqual(len(labels), len(lines))
            labels = "".join(data["roles"].values())
            for role, stats in counts.items():
                self.assertEqual(labels.count(role[0]), stats["packets"])
            manifest.write_text(json.dumps(dict(meta, revision="changed")))
            with self.assertRaisesRegex(ValueError, "Export does not match"):
                export_run(path)

    def test_paired_inputs(self):
        seed, seconds = 7, 12
        plans = {name: schedule(seed, seconds, name) for name in SCENARIOS}
        self.assertEqual(plans["mixed"], schedule(seed, seconds, "mixed"))
        for port in range(10000, 10100):
            mixed = flow_packets(seed, seconds, port, plans["mixed"])
            for name in ("normal", "busy", "attack"):
                expected = [p for p in mixed if p[2] in ("ordinary", *SCENARIOS[name])]
                self.assertEqual(expected, flow_packets(seed, seconds, port, plans[name]))

    def test_no_fixed_clean_prefix_or_suffix(self):
        plans = [schedule(seed, 300, "attack") for seed in range(3)]
        self.assertTrue(any(p[0]["start_ns"] == 0 for p in plans))
        self.assertTrue(any(p[-1]["end_ns"] == 300 * NS for p in plans))
        self.assertTrue(any(p[0]["start_ns"] > 0 for p in plans))

    def test_matched_initial_demand_and_distinct_truth(self):
        seed, seconds = 7, 15
        attack = schedule(seed, seconds, "attack")
        flash = schedule(seed, seconds, "flash")
        self.assertEqual(flash, schedule(seed, seconds, "control"))
        self.assertEqual([(e["sources"], e["start_ns"], e["end_ns"]) for e in attack],
                         [(e["sources"], e["start_ns"], e["end_ns"]) for e in flash])
        for port in range(10000, 10100):
            a = flow_packets(seed, seconds, port, attack)
            b = flow_packets(seed, seconds, port, flash)
            self.assertEqual([(t, size, "busy" if role == "attack" else role)
                              for t, size, role in a], b)
