"""Invariants for the Phase 3B matched socket experiment."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from phase2.workload import prepare, UES
from .layout import alternate, bindings, sockets
from .verify_ordinary import recount
from .__main__ import pending, plan_for


class LayoutTests(unittest.TestCase):
    def test_ports_repeat_by_seed_and_are_bound_in_both_arms(self):
        pairs = sockets(0)
        self.assertEqual(pairs, sockets(0))
        self.assertNotEqual(pairs, sockets(1))
        self.assertEqual(len(set(p for pair in pairs for p in pair)), 2 * UES)
        self.assertEqual(len(bindings(pairs)), 2 * UES)
        self.assertEqual({a < b for a, b in pairs}, {True, False})
        for scenario in ("busy", "flash", "attack", "control", "mixed", "normal"):
            for layout in ("same", "separate"):
                self.assertFalse(alternate(layout, scenario, "ordinary"))
                self.assertTrue(alternate(layout, "busy", "busy"))
                self.assertFalse(alternate(layout, "mixed", "busy"))
                for case in ("flash", "control"):
                    self.assertEqual(alternate(layout, case, "busy"),
                                     alternate(layout, "attack", "attack"))

    def test_switch_only_changes_socket_and_retains_ordinary_service(self):
        def generate(name, scenario, layout):
            path = Path(tmp) / name
            path.mkdir()
            select = (lambda role: alternate(layout, scenario, role)) if layout else None
            demand = prepare(path, 7, 10, scenario, True, select)
            return demand, {x.name: x.read_text().splitlines() for x in (path/"input").iterdir()}

        with tempfile.TemporaryDirectory() as tmp:
            demand, old = generate("old", "mixed", None)
            activated = 0
            for layout in ("same", "separate"):
                current, traces = generate(layout, "mixed", layout)
                self.assertEqual(demand, current)
                for key, lines in traces.items():
                    if int(key[:-4]) % 2:
                        self.assertEqual(lines, old[key])
                        continue
                    self.assertEqual([line.rsplit(" ", 1)[0] for line in lines], old[key])
                    if any(line.endswith(" 1") for line in lines):
                        self.assertEqual(layout, "separate")
                        self.assertTrue(any(line.endswith(" 0 0") for line in lines))
                        activated += 1
                _, attack = generate(layout+"-attack", "attack", layout)
                _, control = generate(layout+"-control", "control", layout)
                self.assertEqual(attack, control)
            self.assertGreater(activated, 0)

    def test_ordinary_recount_rejects_missing_or_ambiguous_matches(self):
        header = "port,seq,bytes,sent_ns,queued_ns,pulled_ns,dropped_ns,received_ns\n"
        sent = "10000,0,400,1,2,3,-1,4\n"
        expected = {(10000, 1, 400)}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "packets.csv"
            path.write_text(header + sent)
            self.assertEqual(recount(path, expected), (400, 400))
            for count in (0, 2):
                path.write_text(header + sent*count)
                with self.assertRaisesRegex(ValueError, "ambiguous ordinary"):
                    recount(path, expected)

    def test_fixed_pilot_excludes_held_out_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(len(pending(Path(tmp), plan_for(True), {})), 54)
            for s in (100, 200, 300):
                with self.assertRaises(ValueError):
                    plan_for(False, s)
            with self.assertRaises(ValueError):
                pending(Path(tmp), dict(plan_for(True), seconds=15), {})

    def test_resume_archives_partial_runs_and_preserves_verified_ones(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "experiment"
            plan = plan_for(False)
            source = dict(image_id="a")
            for policy, status in (("pass", "simulated"), ("ue", "running")):
                folder = root / "same" / policy / "7-mixed"
                folder.mkdir(parents=True)
                (folder/"manifest.json").write_text(json.dumps(dict(
                    **source, status=status, layout="same", policy=policy, seed=7,
                    scenario="mixed", seconds=15)))
            with self.assertRaisesRegex(ValueError, "original revisions"):
                pending(root, plan, dict(image_id="b"))
            self.assertTrue(folder.exists())
            with patch("phase3b.__main__.export_run") as export:
                self.assertEqual(len(pending(root, plan, source)), 5)
                export.assert_called_once_with(root/"same/pass/7-mixed")
            self.assertFalse(folder.exists())
            self.assertEqual(len(list(Path(tmp).glob("interrupted-*/same-ue-7-mixed/manifest.json"))), 1)
