"""Join the OMNeT++ audit with replayed packet labels and verify native scalars."""

import csv
import gzip
import hashlib
import json
from collections import Counter
from contextlib import ExitStack
from itertools import groupby, zip_longest
from math import isclose
from statistics import fmean

from .metrics import HISTORY, Ingress, Service, Traffic, accumulate, summary
from .transfers import file_outcomes, media_sends, tcp_queue
from .workload import NS, ROLES, SERVICES, UES, flow_packets, schedule, split


class Table:
    def __init__(self, stack, path):
        self.file = stack.enter_context(path.open("w", newline=""))
        self.writer = None

    def write(self, **row):
        if self.writer is None:
            self.writer = csv.DictWriter(self.file, fieldnames=list(row))
            self.writer.writeheader()
        self.writer.writerow(row)


def verify(condition, message):
    if not condition:
        raise ValueError(message)


def read_scalars(path, meta):
    scalars = {}
    attributes = {}
    with path.open() as file:
        for line in file:
            if line.startswith("attr "):
                _, key, value = line.strip().split(maxsplit=2)
                attributes[key] = value
            elif line.startswith("scalar Phase2Network."):
                parts = line.split()
                if len(parts) == 4:
                    scalars[parts[1].removeprefix("Phase2Network."), parts[2]] = float(parts[3])
    verify(attributes["configname"] == meta["config"], "Native recording profile mismatch")
    verify(int(attributes["seedset"]) == meta["seed"], "Native seed mismatch")
    verify(scalars["recorder", "observedSeconds"] == meta["seconds"] + meta["drain_s"],
           "Truncated simulation")
    return scalars


def check_service(scalars, index, service, duration):
    counts = Counter()
    for window in service.traffic:
        counts.update(window.counts)
    sink = SERVICES[index] + ".app[0]"
    queue = f"router.ppp[{index + 1}].queue"
    iface = f"router.ppp[{index + 1}].ppp"
    checks = [
        (sink, "packetReceived:count", counts["received_packets"]),
        (sink, "packetReceived:sum(packetBytes)", counts["received_bytes"]),
        (queue, "incomingPackets:count", sum(len(w.sizes) + w.tcp_packets for w in service.ingress)),
        (queue, "outgoingPackets:count", sum(len(w.waits) for w in service.ingress)),
        (queue, "droppedPacketsQueueOverflow:count",
         counts["queue_drops_by_send"] + sum(w.tcp_drops for w in service.ingress)),
        (queue, "queueLength:timeavg", sum(service.occupancy) / (duration * NS)),
        (iface, "transmissionState:timeavg", sum(service.utilization) / (duration * NS)),
    ]
    for module, metric, value in checks:
        native = scalars[module, metric]
        verify(isclose(native, value, abs_tol=1e-7, rel_tol=1e-6),
               f"{module} {metric}: {native} != {value}")
    return counts


def link_usage(path, services, duration):
    started = {}
    with path.open() as file:
        rows = csv.reader(file)
        next(rows)
        for row in rows:
            index, timestamp, busy = map(int, row)
            if busy:
                verify(index not in started, "Overlapping PPP transmissions")
                started[index] = timestamp
            elif index in started:
                accumulate(services[index].utilization, started.pop(index), timestamp)
    for index, start in started.items():
        accumulate(services[index].utilization, start, duration * NS)


def active(events, ue, t):
    return any(e["start_ns"] <= t < e["end_ns"] and ue in e["sources"] for e in events)


def exposure(events, ue, second):
    start = second * NS
    return sum(max(0, min(start + NS, e["end_ns"]) - max(start, e["start_ns"]))
               for e in events if ue in e["sources"]) / NS


def flow_windows(port, rows, meta, events, service, truth, digests, *,
                 directory=None, scalars=None, feedback=None):
    ue, index = divmod(port - 10000, 2)
    seconds = meta["seconds"]
    duration = seconds + meta["drain_s"]
    traffic = [Traffic() for _ in range(duration)]
    ingress = [Ingress() for _ in range(duration)]
    attacks = [event for event in events if event["role"] == "attack"]
    expected = flow_packets(meta["seed"], seconds, port, events)
    for t, size, role in expected:
        digests[role].update(f"{port} {t} {size}\n".encode())
    if meta.get("uploads") and index == 0:
        expected = media_sends(directory, port, expected, meta["scenario"], traffic, scalars, feedback)
    queue_records, arrivals = [], []
    for seq, (row, packet) in enumerate(zip_longest(rows, expected)):
        verify(row is not None and packet is not None, f"Missing/extra send on port {port}")
        actual_port, number, size, sent, queued, pulled, dropped, received = row
        t, length, role = packet
        verify((actual_port, number, sent, size) == (port, seq, t, length),
               f"Replay mismatch {port}/{seq}")
        compromised = active(attacks, ue, sent)
        if truth is not None:
            truth.writerow([ue, SERVICES[index], seq, sent, size, role, int(compromised)])
        verify(queued == -1 or queued >= sent, "Queue event before send")
        verify(pulled == -1 or 0 <= queued <= pulled, "Pull without push")
        verify(dropped == -1 or (0 <= queued <= dropped and pulled == received == -1),
               "Invalid queue drop")
        verify(received == -1 or 0 <= pulled <= received, "Delivery without dequeue")
        traffic[sent // NS].send(size, role, compromised, received >= 0,
                                 received < 0 or received - sent > 2 * NS, dropped >= 0)
        if queued >= 0:
            queue_records.append((queued, pulled, dropped, size))
        if received >= 0:
            arrivals.append((received, seq, size, role, (received - sent) / 1e6))

    previous = None
    for record in sorted(queue_records):
        service.enqueue(ingress, record, previous)
        previous = record[0]
    previous = previous_legit = None
    for received, _, size, role, delay in sorted(arrivals):
        traffic[received // NS].receive(size, role, delay, previous, previous_legit)
        previous = delay
        if role != "attack":
            previous_legit = delay
    service.add_flow(ingress, traffic)
    span = (expected[-1][0] - expected[0][0]) / NS if expected else None
    return traffic, ingress, span


def extract(directory, meta, output):
    verify(meta["status"] == "simulated", f"Incomplete run {directory}")
    verify(meta["split"] == split(meta["seed"]), "Wrong seed split")
    seconds = meta["seconds"]
    duration = seconds + meta["drain_s"]
    events = json.loads((directory / "traffic_schedule.json").read_text())
    verify(events == schedule(meta["seed"], seconds, meta["scenario"]), "Schedule mismatch")
    attacks = [e for e in events if e["role"] == "attack"]
    bursts = [e for e in events if e["role"] == "busy"]
    phase2b = meta["config"].startswith("Phase2B")
    verify(phase2b == bool(meta.get("uploads")), "Inconsistent TCP configuration")
    services = [Service(duration, phase2b) for _ in SERVICES]
    link_usage(directory / "link.csv", services, duration)
    scalars = read_scalars(directory / (meta["config"] + ".sca"), meta)
    digests = {role: hashlib.sha256() for role in ROLES}
    features = []
    with ExitStack() as stack:
        feedback = None
        if phase2b:
            tcp_queue(directory, services[0])
            files = Table(stack, output / "tcp_files.csv")
            for transfer in file_outcomes(meta, scalars):
                files.write(**transfer)
            feedback = Table(stack, output / "feedback.csv")
        flow_table = Table(stack, output / "flows.csv")
        ue_table = Table(stack, output / "ues.csv")
        service_table = Table(stack, output / "services.csv")
        labels = Table(stack, output / "ground_truth.csv")
        totals = Table(stack, output / "flow_totals.csv")
        observations = Table(stack, output / "observations.csv")
        keys = Table(stack, output / "observation_keys.csv")
        truth = None
        if meta["profile"] != "training":
            file = stack.enter_context(gzip.open(output / "packet_truth.csv.gz", "wt", compresslevel=1))
            truth = csv.writer(file)
            truth.writerow(["ue", "service", "seq", "sent_ns", "bytes", "role", "active_source"])
        file = stack.enter_context((directory / "packets.csv").open())
        rows = csv.reader(file)
        next(rows)
        groups = groupby((tuple(map(int, row)) for row in rows), key=lambda row: row[0])
        current, group = next(groups, (None, ()))
        for ue in range(UES):
            aggregate = [Traffic() for _ in range(duration)]
            for index, name in enumerate(SERVICES):
                port = 10000 + ue * 2 + index
                packets = group if current == port else ()
                traffic, ingress, span = flow_windows(
                    port, packets, meta, events, services[index], truth, digests,
                    directory=directory, scalars=scalars, feedback=feedback)
                if current == port:
                    current, group = next(groups, (None, ()))
                sent = sum(w.counts["sent_packets"] for w in traffic)
                sent_bytes = sum(w.counts["sent_bytes"] for w in traffic)
                received = sum(w.counts["received_packets"] for w in traffic)
                source = f"ue[{ue}].app[{index}]"
                verify(sent == scalars[source, "packetSent:count"], "Source packet count mismatch")
                verify(sent_bytes == scalars[source, "packetSent:sum(packetBytes)"],
                       "Source payload mismatch")
                verify(received == scalars["recorder", f"ue[{ue}].{name}.delivered"],
                       "Recorder delivery mismatch")
                totals.write(ue=ue, service=name, send_span_s=span, sent_packets=sent,
                             received_packets=received)
                history = []
                for second, (window, router) in enumerate(zip(traffic, ingress)):
                    aggregate[second].add(window)
                    flow_table.write(ue=ue, service=name, second=second, **window.metrics(phase2b))
                    if second >= seconds:
                        continue
                    target = index == 0
                    labels.write(ue=ue, service=name, second=second,
                                 attack_fraction=exposure(attacks, ue, second) if target else 0,
                                 busy_fraction=exposure(bursts, ue, second) if target else 0,
                                 attack_packets=window.counts["attack_sent_packets"],
                                 legitimate_packets=window.counts["legit_sent_packets"])
                    values = router.features()
                    history.append(values["router_payload_bps"])
                    if len(history) >= HISTORY:
                        values.update(mean_bps_5s=fmean(history[-5:]), peak_bps_5s=max(history[-5:]),
                                      mean_bps_10s=fmean(history[-HISTORY:]))
                        features.append((second, ue, index, values))
            for second, window in enumerate(aggregate):
                ue_table.write(ue=ue, second=second, **window.metrics(phase2b))
        verify(current is None, "Unexpected packet group")
        for role, digest in digests.items():
            verify(digest.hexdigest() == meta["workload"][role]["sha256"], f"Bad {role} trace")
        report = {}
        for index, service in enumerate(services):
            report[SERVICES[index]] = check_service(scalars, index, service, duration)
            if phase2b and index == 0:
                counts = report[SERVICES[index]]
                counts["tcp_queue_drops"] = sum(w.tcp_drops for w in service.ingress)
                counts["reports_sent"] = int(scalars["target.app[0]", "reportsSent"])
                counts["reports_received"] = int(sum(scalars[f"ue[{ue}].app[0]", "packetReceived:count"]
                                                    for ue in range(UES)))
            for second, window in enumerate(service.traffic):
                service_table.write(service=SERVICES[index], second=second, drain=int(second >= seconds),
                                    **window.metrics(phase2b), **service.features(second),
                                    **summary(service.ingress[second].waits, "queue_wait_ms"))
        for second, ue, index, values in sorted(features):
            keys.write(ue=ue, service=SERVICES[index], second=second)
            observations.write(**values, **services[index].features(second))
    (output / "verified.json").write_text(json.dumps(report, indent=2) + "\n")
    return report
