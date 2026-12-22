"""Regression checks for matched traffic, time boundaries and packet labels."""

import unittest

from .analysis import periods
from .audit import auc
from .extract import flow_windows
from .metrics import Ingress, Service
from .workload import NS, SCENARIOS, flow_packets, schedule


class Phase2Tests(unittest.TestCase):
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

    def test_full_exposure_only(self):
        event = {"role": "attack", "start_ns": NS // 2, "end_ns": 3 * NS}
        windows = periods([event], 5)
        self.assertEqual(windows, {"before": set(), "during": {1, 2}, "after": {3, 4}})

    def test_compromised_source_and_cross_window_delivery(self):
        # A pair on the same socket straddles a boundary in the router.
        from unittest.mock import Mock, patch
        event = {"role": "attack", "start_ns": 0, "end_ns": NS, "sources": [0]}
        packets = [(1, 500, "ordinary"), (2, 500, "attack")]
        rows = [(10000, 0, 500, 1, 4, NS, -1, NS + 1),
                (10000, 1, 500, 2, 5, -1, 5, -1)]
        meta = {"seed": 0, "seconds": 2, "drain_s": 2}
        with patch("phase2.extract.flow_packets", return_value=packets):
            flows, ingress, _ = flow_windows(10000, rows, meta, [event], Service(4), None,
                                            {"ordinary": Mock(), "attack": Mock()})
        self.assertEqual(flows[0].counts["active_source_legit_delivered_bytes_by_send"], 500)
        self.assertEqual(flows[1].counts["legit_received_bytes"], 500)
        self.assertEqual(flows[0].counts["legit_deadline_misses"], 0)
        self.assertEqual(flows[0].counts["queue_drops_by_send"], 1)
        self.assertIsNone(ingress[0].features()["queue_wait_ms"])
        self.assertEqual(ingress[1].features()["queue_wait_ms"], (NS - 4) / 1e6)

    def test_auc_handles_ties_and_absent_class(self):
        self.assertEqual(auc([(1, True), (1, False)]), 0.5)
        self.assertIsNone(auc([(1, False)]))

    def test_interarrival_cannot_reveal_time_before_history(self):
        windows = [Ingress() for _ in range(12)]
        Service(12).enqueue(windows, (11 * NS, 11 * NS, -1, 600), previous=NS)
        self.assertIsNone(windows[11].features()["iat_mean_ms"])


if __name__ == "__main__":
    unittest.main()
