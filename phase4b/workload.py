"""Exogenous v3 demand. Purpose is an offline attribute, never a packet input."""

import csv
import hashlib
import json

from phase2.workload import NS, burst, flow_packets, schedule, stream, uploads


def profile(
    seed=7,
    seconds=15,
    case="mixed",
    layout="separate",
    policy="adaptive",
    n=50,
    cells=2,
    sockets=2,
    speed=0,
    mbps=10,
    bands=50,
    rr=False,
    stratum=None,
    faults=False,
    expire=False,
    shape="reference",
    matched=False,
    count=None,
    swap=False,
    uneven=False,
    handover=False,
    pose=False,
    batch=None,
    *,
    learning=False,
    branch_study=False,
):
    if (
        (
            seed not in (0, 1, 2, 7)
            and not (branch_study and seed in range(40, 48))
            and not (learning and (104 <= seed <= 119 or 202 <= seed <= 207))
        )
        or n not in (25, 50, 100)
        or cells not in (1, 2)
        or sockets not in (1, 2, 3)
        or seconds < 10
        or seconds > 150
        or mbps not in (6, 10, 20, 100)
        or batch not in (None, "redundant", "requested")
        or layout not in ("same", "separate")
        or (sockets == 1 and layout != "same")
        or shape not in ("reference", "distributed", "sustained", "intermittent")
        or (policy in ("keep", "release")) != (stratum in ("rising", "sustained", "clearing"))
    ):
        raise ValueError("Invalid development profile")
    settings = dict(locals())
    del settings["learning"], settings["branch_study"]
    return settings


def events_for(p):
    seed, n, shape = p["seed"], p["n"], p["shape"]
    cases = schedule(seed, p["seconds"], p["case"])
    result = []
    for e in cases:
        role = e.get("demand_stream", e["role"])
        number = len(e["sources"])
        k = (p["count"] or min(n, 20)) if shape == "distributed" and role == "attack" else number
        if not 1 <= k <= n:
            raise ValueError("Invalid number of sources")
        members = stream(seed, role, "members", e["event"])
        sources = sorted(members.sample(range(n), k)) if n != 50 or k != number else e["sources"]
        entry = dict(
            e, sources=sources, fraction=k / n, mbps_per_source=e["mbps_per_source"] * number / k
        )
        if role == "attack" and shape == "sustained":
            if any(x.get("demand_stream", x["role"]) == "attack" for x in result):
                continue
            entry.update(start_ns=0, end_ns=p["seconds"] * NS)
        if role == "attack" and shape == "intermittent":
            for t in range(e["start_ns"], e["end_ns"], 700_000_000):
                result.append(dict(entry, start_ns=t, end_ns=min(t + 300_000_000, e["end_ns"])))
        else:
            result.append(entry)
    return sorted(result, key=lambda e: e["start_ns"])


def traffic(p, events):
    seed, n, seconds = p["seed"], p["n"], p["seconds"]
    data = {port: [] for port in range(10000, 10000 + 2 * n)}
    # Exact aggregate ordinary trace for fixed-demand scale contrasts.
    base = 50 if p["matched"] else n
    for j in range(2 * base):
        for i, packet in enumerate(flow_packets(seed, seconds, 10000 + j, [])):
            target = (j // 2 + i * base) % n if p["matched"] else j // 2
            data[10000 + 2 * target + j % 2].append(packet)
    if p["matched"] or p["shape"] == "distributed":
        for e in events:
            role = e.get("demand_stream", e["role"])
            rng = stream(seed, "aggregate", role, e["event"], e["start_ns"])
            mean = 4_800_000 / (e["mbps_per_source"] * len(e["sources"]))
            first = e["start_ns"] + round(rng.expovariate(1 / mean))
            for i, (t, size) in enumerate(burst(rng, first, e["end_ns"], mean, 400, 800)):
                ue = e["sources"][i % len(e["sources"])]
                data[10000 + 2 * ue].append((t, size, e["role"]))
    else:
        for port in range(10000, 10000 + 2 * n, 2):
            data[port] = flow_packets(seed, seconds, port, events)
    if p["pose"]:
        # TR 26.926 §5.9.2 viewer profile. 60 B plus 12 B application framing,
        # 8 B UDP and 20 B IPv4. No RTP implementation or radio QoS assumption.
        rng = stream(seed, "pose")
        for ue in rng.sample(range(n), 4):
            offset = rng.randrange(1, 10_000_000)
            data[10000 + 2 * ue].extend(
                (t, 72, "pose") for t in range(offset, seconds * NS, 10_000_000)
            )
    return {k: sorted(v) for k, v in data.items()}


def prepare(folder, p, demand=None, *, events=None):
    n, seed, seconds = p["n"], p["seed"], p["seconds"]
    if events is None:
        events = events_for(p)
    (folder / "traffic_schedule.json").write_text(json.dumps(events, indent=2) + "\n")
    inputs = folder / "input"
    inputs.mkdir()
    ports = []
    # Port reuse is intentional. All users share an address-independent set.
    shared = stream(seed, "shared-v3").sample(range(12000, 32000), p["sockets"])
    for ue in range(n):
        row = list(shared)
        stream(seed, "permutation", ue).shuffle(row)
        ports.append(row[::-1] if p["swap"] else row)
    with (folder / "truth.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["trace", "candidate", "sent_ns", "bytes", "role", "socket"])
        for port, rows in (traffic(p, events) if demand is None else demand).items():
            with (inputs / f"{port}.txt").open("w") as trace:
                for index, (t, size, role) in enumerate(rows):
                    more = role == "attack" or (
                        role == "busy" and p["case"] in ("control", "flash", "busy")
                    )
                    slot = (
                        1 + index % (p["sockets"] - 1) if p["layout"] == "separate" and more else 0
                    )
                    writer.writerow([port, index, t, size, role, slot])
                    responsive = int(role == "busy" and p["case"] != "control")
                    suffix = f" {responsive} {slot}" if port % 2 == 0 else ""
                    trace.write(f"{t} {size}{suffix}\n")
    files = uploads(seed, seconds)
    if p["batch"]:
        # Same finite sender workload for both purposes. No intent field on the wire.
        for file in files:
            file["size"] = 500000
        (folder / "file_truth.json").write_text(
            json.dumps([dict(sink=f["sink"], purpose=p["batch"]) for f in files], indent=2) + "\n"
        )
    if n != 50:
        for f, i in zip(files, stream(seed, "tcp-participants").sample(range(n), 12), strict=True):
            f["ue"] = i
    return ports, files, hashlib.sha256((folder / "truth.csv").read_bytes()).hexdigest()
