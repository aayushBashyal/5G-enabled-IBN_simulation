"""Presentation checks use fixtures only. Pilot numbers always come from replay."""

from pathlib import Path
from xml.etree import ElementTree
from tempfile import TemporaryDirectory
import json
import unittest

from .figure import PANELS, figure
from .publish import alignment, transitions


class Reporting(unittest.TestCase):
    def test_figure_needs_all_planned_comparisons(self):
        entries = [
            dict(
                condition=c,
                seed=s,
                pct=p,
                status="no_trigger",
                tick="",
                scope="no_trigger",
                timely_genuine_pp="",
            )
            for c, _ in PANELS
            for s in range(40, 48)
            for p in (70, 75, 85, 90)
        ]
        svg = ElementTree.fromstring(figure(entries))
        self.assertTrue(svg.tag.endswith("svg"))
        with self.assertRaises(ValueError):
            figure(entries[:-1])
        with self.assertRaises(ValueError):
            figure(entries[:-1] + [entries[0]])

    def test_restricting_less_does_not_imply_an_improvement(self):
        rows = alignment(
            dict(
                windows=[
                    dict(run="x-70", exposure="0.1", change="0.2"),
                    dict(run="x-80", exposure="0.2", change="0.2"),
                ],
                contrasts=[
                    dict(
                        group="x",
                        pct="70",
                        seed=40,
                        condition="same10",
                        scope="harmful",
                        status="loss",
                        reward_delta="0.004",
                    )
                ],
            )
        )
        self.assertTrue(rows[0]["higher_reward_with_loss"])
        self.assertAlmostEqual(rows[0]["service_before_cost_delta"], -0.001)
        self.assertFalse(rows[0]["higher_without_cost_with_loss"])

    def test_transition_requires_applied_action(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root / "x").mkdir()
            row = dict(tick="1", pct="70", run="x", group="q", delay_ms="5")
            cmd = dict(
                final=[7] * 150,
                branch_pct=70,
                baseline_final=[8] * 150,
                queue_area_ns=25000000000,
                queue_drops=1,
                rates=[6000] * 150,
                rule_sha256="x",
                mode="flow",
            )
            after = dict(
                cmd, active=cmd["final"], branch_reason="follow_up", queue_area_ns=12000000000
            )

            def store():
                (root / "x" / "commands.jsonl").write_text("\n".join(map(json.dumps, [cmd, after])))

            store()
            result = transitions(root, [row])[0]
            self.assertEqual(result["changed_parent_caps"], 50)
            self.assertEqual(result["next_mean_queue_packets"], 12)
            after["active"] = [8] * 150
            store()
            with self.assertRaises(ValueError):
                transitions(root, [row])
