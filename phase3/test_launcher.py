"""The bounded development pilot must survive interruption without mixing revisions."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .__main__ import pending_pilot, pilot_plan


class LauncherTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "pilot"
        self.plan = pilot_plan(2)
        self.source = {"revision": "simulation", "live_revision": "controller"}

    def create_run(self, policy, status, revision="simulation"):
        path = self.root / policy / "0-normal"
        path.mkdir(parents=True)
        meta = dict(self.source, status=status, revision=revision, seconds=150, seed=0,
                    policy=policy, scenario="normal")
        (path / "manifest.json").write_text(json.dumps(meta))
        return path

    def test_new_plan_rejects_partial_family_or_mutated_inputs(self):
        jobs = pending_pilot(self.root, self.plan, self.source)
        self.assertEqual(len(jobs), 36)
        self.assertEqual({j[2] for j in jobs}, {0, 1, 2})
        for key, value in [("seconds", 60), ("policies", ["pass"]), ("seeds", [300])]:
            with self.assertRaisesRegex(ValueError, "pilot"):
                pending_pilot(self.root, {**self.plan, key: value}, self.source)

    @patch("phase3.__main__.export_run")
    def test_resume_retains_complete_and_archives_partial(self, export):
        complete = self.create_run("pass", "simulated")
        partial = self.create_run("adaptive", "running")
        jobs = pending_pilot(self.root, self.plan, self.source)
        export.assert_called_once_with(complete)
        self.assertTrue(complete.exists())
        self.assertFalse(partial.exists())
        self.assertTrue(list(self.root.parent.glob("interrupted-*/adaptive-0-normal/manifest.json")))
        self.assertEqual(len(jobs), 35)
        self.assertEqual(jobs[0][1:4], ("adaptive", 0, "normal"))

    def test_mismatch_aborts_before_archiving_anything(self):
        partial = self.create_run("pass", "failed")
        self.create_run("adaptive", "simulated", "other")
        with self.assertRaisesRegex(ValueError, "original image"):
            pending_pilot(self.root, self.plan, self.source)
        self.assertTrue(partial.exists())


if __name__ == "__main__":
    unittest.main()
