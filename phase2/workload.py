"""Deterministic, simulation-only workloads for the fixed Phase1Network topology."""

import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

NS = 1_000_000_000
UES = 50
SERVICES = ("target", "background")
SCENARIOS = {"normal": (), "busy": ("busy",), "attack": ("attack",),
             "mixed": ("busy", "attack")}
PHASE2B_SCENARIOS = (*SCENARIOS, "flash", "control")
ROLES = ("ordinary", "busy", "attack")


def stream(seed, *keys):
    # Stable across processes. No global RNG state and no dependence on run order.
    key = json.dumps([seed, *keys], separators=(",", ":")).encode()
    return random.Random(int.from_bytes(hashlib.sha256(key).digest(), "big"))


def split(seed):
    if 100 <= seed < 120:
        return "train"
    if 200 <= seed < 205:
        return "validation"
    if 300 <= seed < 310:
        return "test"
    return "development"


def intervals(seed, role, horizon, attempt=0):
    """Randomly rotate alternating on/off intervals on a circle, then clip."""
    rng = stream(seed, role, "timing", attempt)
    count = rng.randint(2, 4)
    widths = [rng.uniform(0.6, 1.4) for _ in range(count)]
    origin = rng.randrange(horizon)
    cursor = 0
    for event, width in enumerate(widths):
        start = (origin + cursor) % horizon
        span = round(horizon * width / sum(widths))
        duration = round(span * rng.uniform(0.28, 0.62))
        cursor += span
        yield event, start, min(horizon, start + duration)
        if start + duration > horizon:
            yield event, 0, start + duration - horizon


def schedule(seed, seconds, scenario):
    if scenario in ("flash", "control"):
        # Copy the complete distributed demand, including who and when. Use
        # the same random packet stream with a genuine application purpose.
        return [dict(e, role="busy", demand_stream="attack")
                for e in schedule(seed, seconds, "attack")]
    horizon = seconds * NS
    attacks = list(intervals(seed, "attack", horizon))
    # Draw a matched busy workload for both busy and mixed. Require some
    # simultaneous demand without fixing a clock position for either process.
    for attempt in range(100):
        busy = list(intervals(seed, "busy", horizon, attempt))
        overlap = sum(max(0, min(b, d) - max(a, c))
                      for _, a, b in attacks for _, c, d in busy)
        if overlap >= horizon * 0.05:
            break
    else:
        raise ValueError("Could not generate overlapping traffic")
    events = []
    for role in SCENARIOS[scenario]:
        for event, start, end in (attacks if role == "attack" else busy):
            members = stream(seed, role, "members", event)
            intensity = stream(seed, role, "load", event)
            if role == "attack":
                count = members.choice([5, 10])
                total_mbps = intensity.uniform(9, 12)
                rate = total_mbps / count
            else:
                count = members.randint(2, 3)
                rate = intensity.uniform(0.9, 2.4)
            events.append(dict(role=role, event=event, start_ns=start, end_ns=end,
                               sources=sorted(members.sample(range(UES), count)),
                               fraction=count / UES, mbps_per_source=rate))
    return sorted(events, key=lambda e: e["start_ns"])


def burst(rng, start, stop, mean_ns, low, high):
    time = start
    while time < stop:
        yield time, rng.randint(low, high)
        time += max(1, round(rng.expovariate(1 / mean_ns)))


def flow_packets(seed, seconds, port, events):
    ue, service = divmod(port - 10000, 2)
    rng = stream(seed, "ordinary", port)
    ordinary = burst(rng, rng.randrange(NS // 10, NS), seconds * NS,
                     (110_000_000, 1_000_000_000)[service], 400 - 100 * service, 800 - 100 * service)
    packets = [(t, size, "ordinary") for t, size in ordinary]
    if service == 0:
        for event in events:
            if ue not in event["sources"]:
                continue
            role = event["role"]
            rng = stream(seed, event.get("demand_stream", role), "packets", port,
                         event["event"], event["start_ns"])
            mean_ns = 600 * 8 * 1000 / event["mbps_per_source"]
            first = event["start_ns"] + round(rng.expovariate(1 / mean_ns))
            for t, size in burst(rng, first, event["end_ns"], mean_ns, 400, 800):
                packets.append((t, size, role))
    return sorted(packets)


def uploads(seed, seconds):
    """One finite TCP upload per selected UE, independent of UDP assignments."""
    rng = stream(seed, "tcp-files")
    return [dict(ue=ue, sink=i, start_ms=rng.randint(500, seconds * 1000 - 2000),
                 size=rng.randint(128, 384) * 1024)
            for i, ue in enumerate(rng.sample(range(UES), 12), start=1)]


def upload_options(files):
    options = []
    for file in files:
        node = f"--*.ue[{file['ue']}]"
        app = node + ".app[2]"
        options.extend([node + ".numApps=3", f"{app}.sinkIndex={file['sink']}",
                        f"{app}.connectPort={6000 + file['sink']}",
                        f"{app}.tOpen={file['start_ms']}ms", f"{app}.sendBytes={file['size']}B"])
    return options


def prepare(directory: Path, seed, seconds, scenario, phase2b=False, socket_selector=None):
    events = schedule(seed, seconds, scenario)
    (directory / "traffic_schedule.json").write_text(json.dumps(events, indent=2) + "\n")
    inputs = directory / "input"
    inputs.mkdir()
    digests = {role: hashlib.sha256() for role in ROLES}
    counts = defaultdict(int)
    for port in range(10000, 10000 + 2 * UES):
        with (inputs / f"{port}.txt").open("w") as trace:
            for t, size, role in flow_packets(seed, seconds, port, events):
                flag = ""
                if phase2b and port % 2 == 0:
                    flag = " 1" if role == "busy" and scenario != "control" else " 0"
                    if socket_selector is not None:
                        flag += f" {int(socket_selector(role))}"
                trace.write(f"{t} {size}{flag}\n")
                counts[role] += 1
                digests[role].update(f"{port} {t} {size}\n".encode())
    return {role: dict(packets=counts[role], sha256=digest.hexdigest())
            for role, digest in digests.items()}
