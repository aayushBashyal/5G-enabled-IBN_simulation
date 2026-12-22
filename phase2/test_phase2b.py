"""Phase 2B checks that do not require a running simulator."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from .audit import Example, matched_diagnostic
from .metrics import Traffic
from .transfers import file_outcomes, media_sends
from .workload import NS, flow_packets, schedule, uploads


class ApplicationTests(unittest.TestCase):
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

    def test_control_ambiguity(self):
        attack = Example(11, 1, 22, 999, True, False)
        control = attack._replace(attack=False, busy=True)
        rows = matched_diagnostic({0: {"attack": [attack], "control": [control]}})
        self.assertEqual(rows[0]["rate_only_auc"], 0.5)
        self.assertEqual(rows[0]["equal_rates"], 1)

    def test_media_omissions_are_never_network_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "reports-10000.csv").write_text("received_ns,rtt_ns,percent\n90000000,89000000,50\n")
            (directory / "skipped-10000.txt").write_text("1\n")
            packets = [(1000000, 600, "busy"), (NS // 4, 400, "busy"), (NS // 2, 500, "ordinary")]
            traffic = [Traffic()]
            scalars = {("ue[0].app[0]", "packetReceived:count"): 1}
            sent = media_sends(directory, 10000, packets, "flash", traffic, scalars, Mock())
            self.assertEqual(sent, [packets[0], packets[2]])
            self.assertEqual(traffic[0].metrics(True)["unsent_media_bytes"], 400)
            self.assertEqual(traffic[0].metrics(True)["deadline_misses"], 0)
            with self.assertRaises(ValueError):
                media_sends(directory, 10000, packets, "control", traffic, scalars, Mock())
            (directory / "skipped-10000.txt").write_text("2\n")
            with self.assertRaises(ValueError):
                media_sends(directory, 10000, packets, "mixed", traffic, scalars, Mock())

    def test_completion_requires_last_byte(self):
        files = uploads(7, 15)
        meta = dict(seed=7, seconds=15, drain_s=2, uploads=files)
        scalars = {}
        for job in files:
            start = job["start_ms"] / 1000
            complete = job["sink"] == 1
            received = job["size"] if complete else 100
            fields = dict(attempted_s=start, established_s=start + 0.1,
                          completed_s=start + 1 if complete else -1, failed_s=-1,
                          deliveredBytes=received, bytesSent=job["size"], rttSamples=0,
                          rttSum_s=0, dataSegments=10, repeatedDataStarts=1)
            for name, value in fields.items():
                scalars[f"ue[{job['ue']}].app[2]", name] = value
            scalars[f"target.app[{job['sink']}]", "bytesRcvd"] = received
        results = list(file_outcomes(meta, scalars))
        self.assertEqual(sum(row["within_4s"] for row in results), 1)
        self.assertEqual(results[1]["status"], "censored")
        self.assertIsNone(results[1]["completion_s"])
        self.assertIsNone(results[1]["mean_rtt_ms"])
        scalars["target.app[1]", "bytesRcvd"] -= 1
        with self.assertRaises(ValueError):
            list(file_outcomes(meta, scalars))
