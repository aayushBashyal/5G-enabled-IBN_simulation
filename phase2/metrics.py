"""Packet-cohort accounting and causal router measurements. Times are integer ns."""

from collections import Counter
from dataclasses import dataclass, field
from math import ceil, sqrt
from statistics import fmean

from .workload import NS

HISTORY = 10


def mean(values):
    return fmean(values) if values else None


def summary(values, prefix):
    ordered = sorted(values)
    result = {f"{prefix}_n": len(values), f"{prefix}_mean": mean(values)}
    for percentile in (50, 95, 99):
        index = ceil(len(values) * percentile / 100) - 1
        result[f"{prefix}_p{percentile}"] = ordered[index] if values else None
    return result


def dispersion(values):
    if not values:
        return None
    avg = fmean(values)
    return sqrt(fmean((v - avg) ** 2 for v in values))


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


@dataclass(slots=True)
class Traffic:
    counts: Counter = field(default_factory=Counter)
    delays: list = field(default_factory=list)
    legitimate_delays: list = field(default_factory=list)
    variations: list = field(default_factory=list)
    legitimate_variations: list = field(default_factory=list)

    def add(self, other):
        self.counts.update(other.counts)
        self.delays.extend(other.delays)
        self.legitimate_delays.extend(other.legitimate_delays)
        self.variations.extend(other.variations)
        self.legitimate_variations.extend(other.legitimate_variations)

    def send(self, size, role, compromised, delivered, late, dropped):
        # Cohort results are available retrospectively, never at decision time.
        counts = self.counts
        counts["sent_packets"] += 1
        counts["sent_bytes"] += size
        counts["delivered_by_drain"] += delivered
        counts["deadline_misses"] += late
        counts["queue_drops_by_send"] += dropped
        counts["unresolved"] += not delivered and not dropped
        if role == "attack":
            counts["attack_sent_bytes"] += size
            counts["attack_sent_packets"] += 1
        else:
            counts["legit_sent_bytes"] += size
            counts["legit_sent_packets"] += 1
            counts["legit_deadline_misses"] += late
            counts["legit_delivered_bytes_by_send"] += size * delivered
            if compromised:
                counts["active_source_legit_sent_bytes"] += size
                counts["active_source_legit_delivered_bytes_by_send"] += size * delivered
            if role == "busy":
                counts["busy_sent_bytes"] += size

    def receive(self, size, role, delay_ms, previous, previous_legit):
        counts = self.counts
        counts["received_packets"] += 1
        counts["received_bytes"] += size
        self.delays.append(delay_ms)
        if previous is not None:
            self.variations.append(abs(delay_ms - previous))
        if role == "attack":
            counts["attack_received_bytes"] += size
            counts["attack_received_packets"] += 1
        else:
            counts["legit_received_bytes"] += size
            counts["legit_received_packets"] += 1
            self.legitimate_delays.append(delay_ms)
            if previous_legit is not None:
                self.legitimate_variations.append(abs(delay_ms - previous_legit))
            if role == "busy":
                counts["busy_received_bytes"] += size

    def metrics(self, phase2b=False):
        c = self.counts
        names = (
            "sent_packets sent_bytes received_packets received_bytes delivered_by_drain "
            "deadline_misses queue_drops_by_send unresolved legit_sent_bytes legit_sent_packets "
            "legit_received_bytes legit_received_packets legit_deadline_misses "
            "legit_delivered_bytes_by_send active_source_legit_sent_bytes "
            "active_source_legit_delivered_bytes_by_send busy_sent_bytes busy_received_bytes "
            "attack_sent_bytes attack_sent_packets attack_received_bytes attack_received_packets"
        )
        extra = {}
        if phase2b:
            extra = dict(unsent_media_bytes=c["unsent_media_bytes"],
                         unsent_media_packets=c["unsent_media_packets"],
                         legit_requested_bytes=c["legit_sent_bytes"] + c["unsent_media_bytes"])
        return {
            **extra,
            **{name: c[name] for name in names.split()},
            "offered_bps": 8 * c["sent_bytes"],
            "received_bps": 8 * c["received_bytes"],
            "legit_goodput_bps": 8 * c["legit_received_bytes"],
            "delivery_ratio": ratio(c["delivered_by_drain"], c["sent_packets"]),
            "loss_2s_ratio": ratio(c["deadline_misses"], c["sent_packets"]),
            "legit_loss_2s_ratio": ratio(c["legit_deadline_misses"], c["legit_sent_packets"]),
            "jitter_ms": mean(self.variations), "jitter_n": len(self.variations),
            "legit_jitter_ms": mean(self.legitimate_variations),
            "legit_jitter_n": len(self.legitimate_variations),
            **summary(self.delays, "delay_ms"),
            **summary(self.legitimate_delays, "legit_delay_ms"),
        }


@dataclass(slots=True)
class Ingress:
    sizes: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    waits: list = field(default_factory=list)
    drops: int = 0
    tcp_packets: int = 0
    tcp_drops: int = 0

    def features(self):
        return {
            "router_pps": len(self.sizes), "router_payload_bps": sum(self.sizes) * 8,
            "size_mean_B": mean(self.sizes), "size_sd_B": dispersion(self.sizes),
            "iat_mean_ms": mean(self.gaps), "iat_sd_ms": dispersion(self.gaps),
            "queue_drops": self.drops, "queue_wait_ms": mean(self.waits),
        }


def accumulate(area, start, end, value=1):
    """Integrate a piecewise constant state across half-open one-second windows."""
    while start < end:
        second = start // NS
        until = min(end, (second + 1) * NS)
        area[second] += (until - start) * value
        start = until


class Service:
    def __init__(self, duration, phase2b=False):
        self.phase2b = phase2b
        self.traffic = [Traffic() for _ in range(duration)]
        self.occupancy = [0] * duration
        self.utilization = [0] * duration
        self.ingress = [Ingress() for _ in range(duration)]
        self.active = [0] * duration

    def enqueue(self, windows, record, previous):
        queued, pulled, dropped, size = record
        index = queued // NS
        ingress = windows[index]
        ingress.sizes.append(size)
        if previous is not None and previous >= (index + 1 - HISTORY) * NS:
            ingress.gaps.append((queued - previous) / 1e6)
        if dropped >= 0:
            windows[dropped // NS].drops += 1
        if pulled >= 0:
            windows[pulled // NS].waits.append((pulled - queued) / 1e6)
        end = max(pulled, dropped)
        accumulate(self.occupancy, queued, end if end >= 0 else len(windows) * NS)

    def add_flow(self, windows, traffic):
        for second, ingress in enumerate(windows):
            self.traffic[second].add(traffic[second])
            self.active[second] += bool(ingress.sizes)
            aggregate = self.ingress[second]
            aggregate.sizes.extend(ingress.sizes)
            aggregate.drops += ingress.drops
            aggregate.waits.extend(ingress.waits)

    def features(self, second):
        ingress = self.ingress[second]
        extra = {}
        if self.phase2b:
            extra = dict(tcp_queue_pps=ingress.tcp_packets, tcp_queue_drops=ingress.tcp_drops)
        return {
            **extra,
            "service_router_pps": len(ingress.sizes),
            "service_payload_bps": sum(ingress.sizes) * 8,
            "active_flows": self.active[second],
            "mean_queue_packets": self.occupancy[second] / NS,
            "service_queue_drops": ingress.drops + ingress.tcp_drops,
            "service_queue_wait_ms": mean(ingress.waits),
            "link_utilization": self.utilization[second] / NS,
        }
