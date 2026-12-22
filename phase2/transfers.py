"""Phase 2B application outcomes and independent feedback checks."""

import csv
import filecmp
from math import isclose

from .metrics import accumulate, ratio, summary
from .workload import NS, uploads


def tcp_queue(directory, service):
    """Include TCP control and data segments in the shared target queue."""
    horizon = len(service.ingress) * NS
    with (directory / "tcp_queue.csv").open() as file:
        rows = csv.reader(file)
        next(rows)
        for row in rows:
            queued, pulled, dropped = map(int, row)
            if not 0 <= queued < horizon or (pulled >= 0 and dropped >= 0):
                raise ValueError("Invalid TCP queue entry")
            end = max(pulled, dropped)
            if end >= 0 and not queued <= end < horizon:
                raise ValueError("Invalid TCP queue exit")
            service.ingress[queued // NS].tcp_packets += 1
            if pulled >= 0:
                service.ingress[pulled // NS].waits.append((pulled - queued) / 1e6)
            if dropped >= 0:
                service.ingress[dropped // NS].tcp_drops += 1
            accumulate(service.occupancy, queued, end if end >= 0 else horizon)


def file_outcomes(meta, scalars):
    files = uploads(meta["seed"], meta["seconds"])
    if files != meta["uploads"]:
        raise ValueError("TCP upload plan mismatch")
    for file in files:
        app = f"ue[{file['ue']}].app[2]"
        sink = f"target.app[{file['sink']}]"

        def value(metric):
            return scalars[app, metric]

        attempt = value("attempted_s")
        established = value("established_s")
        completed = value("completed_s")
        failed = value("failed_s")
        received = int(value("deliveredBytes"))
        sent = int(value("bytesSent"))
        if not isclose(file["start_ms"] / 1000, attempt):
            raise ValueError(f"Incorrect TCP attempt time at {app}")
        if not (0 <= received <= sent <= file["size"] and received == scalars[sink, "bytesRcvd"]):
            raise ValueError(f"TCP byte accounting failed at {app}")
        if (completed >= 0) != (received == file["size"]):
            raise ValueError(f"TCP completion mismatch at {app}")
        if established >= 0 and (established < attempt or sent != file["size"]):
            raise ValueError(f"Invalid established transfer at {app}")
        if completed >= 0:
            if not attempt <= established <= completed:
                raise ValueError(f"Incorrect TCP event order at {app}")
            status = "complete"
        elif failed >= 0:
            status = "failed"
        else:
            status = "censored"
        # Retain every task, including unfinished tasks with a finite observation horizon.
        fct = completed - attempt if completed >= 0 else None
        followup = meta["seconds"] + meta["drain_s"] - attempt
        if followup < 4 or (fct is not None and fct > followup):
            raise ValueError("Invalid upload follow-up")
        samples = int(value("rttSamples"))
        yield dict(ue=file["ue"], sink=file["sink"], requested_bytes=file["size"],
                   submitted_bytes=sent, received_bytes=received, attempt_s=attempt,
                   established_s=established if established >= 0 else None,
                   failed_s=failed if failed >= 0 else None, status=status,
                   completed_s=completed if completed >= 0 else None, completion_s=fct,
                   followup_s=followup, incomplete_time_s=fct if fct is not None else followup,
                   within_4s=int(fct is not None and fct <= 4),
                   rtt_samples=samples, mean_rtt_ms=ratio(1000 * value("rttSum_s"), samples),
                   data_segments=int(value("dataSegments")),
                   repeated_data_starts=int(value("repeatedDataStarts")))


def expected_omissions(candidates, reports):
    """Replay the source's fractional frame budget from reports already received."""
    percent, credit, previous = 100, 0, -NS
    cursor = 0
    for index, (sent, _, role) in enumerate(candidates):
        if role != "busy":
            continue
        while cursor < len(reports) and reports[cursor][0] < sent:
            percent = reports[cursor][2]
            cursor += 1
        if sent - previous >= NS:
            percent, credit = 100, 0
        previous = sent
        credit += percent
        if credit < 100:
            yield index
        else:
            credit -= 100


def media_sends(directory, port, candidates, scenario, traffic, scalars, feedback):
    """Only adaptive media frames can be omitted before entering the network."""
    ue = (port - 10000) // 2
    with (directory / f"skipped-{port}.txt").open() as file:
        skipped = list(map(int, file))
    if skipped != sorted(set(skipped)) or (skipped and not 0 <= skipped[0] <= skipped[-1] < len(candidates)):
        raise ValueError("Invalid media frame indices")
    if skipped and scenario not in ("busy", "mixed", "flash"):
        raise ValueError("Unexpected source-side adaptation")
    with (directory / f"reports-{port}.csv").open() as file:
        rows = csv.reader(file)
        next(rows)
        reports = [tuple(map(int, row)) for row in rows]
    if len(reports) != scalars[f"ue[{ue}].app[0]", "packetReceived:count"]:
        raise ValueError(f"Missing feedback events on {port}")
    for timestamp, rtt, percent in reports:
        if not 0 < rtt <= timestamp or not 25 <= percent <= 100:
            raise ValueError(f"Invalid receiver feedback on {port}")
        feedback.write(ue=ue, received_ns=timestamp, rtt_ns=rtt, percent=percent)
    if scenario in ("busy", "mixed", "flash"):
        if skipped != list(expected_omissions(candidates, reports)):
            raise ValueError(f"Frame admission differs from receiver reports on {port}")
    if not skipped:
        return candidates
    for index in skipped:
        t, size, role = candidates[index]
        if role != "busy":
            raise ValueError("Suppressed ordinary or overload packet")
        counts = traffic[t // NS].counts
        counts["unsent_media_bytes"] += size
        counts["unsent_media_packets"] += 1
    omitted = set(skipped)
    return [packet for i, packet in enumerate(candidates) if i not in omitted]


def application_metrics(output, meta, traffic):
    """Whole-run target outcomes. Keep incomplete transfers in the denominator."""
    with (output / "tcp_files.csv").open() as file:
        files = list(csv.DictReader(file))
    durations = [float(f["completion_s"]) for f in files if f["completion_s"]]
    extra = traffic["busy_sent_bytes"] + traffic["attack_sent_bytes"]
    omitted = traffic["unsent_media_bytes"]
    ordinary = traffic["sent_bytes"] - extra
    delivered = traffic["received_bytes"] - traffic["attack_received_bytes"] - traffic["busy_received_bytes"]
    requested = traffic["legit_sent_bytes"] + omitted
    return dict(seed=meta["seed"], scenario=meta["scenario"],
                udp_extra_requested_bytes=extra + omitted, udp_extra_sent_bytes=extra,
                udp_unsent_media_bytes=omitted, udp_ordinary_delivery=ratio(delivered, ordinary),
                udp_genuine_demand_served=ratio(traffic["legit_received_bytes"], requested),
                udp_queue_drops=traffic["queue_drops_by_send"], tcp_queue_drops=traffic["tcp_queue_drops"],
                reports_sent=traffic["reports_sent"], reports_received=traffic["reports_received"],
                tcp_attempts=len(files), tcp_established=sum(bool(f["established_s"]) for f in files),
                tcp_failed=sum(f["status"] == "failed" for f in files),
                tcp_censored=sum(f["status"] == "censored" for f in files),
                tcp_completed=len(durations), tcp_within_4s=sum(int(f["within_4s"]) for f in files),
                tcp_requested_bytes=sum(int(f["requested_bytes"]) for f in files),
                tcp_delivered_bytes=sum(int(f["received_bytes"]) for f in files),
                mean_incomplete_time_s=sum(float(f["incomplete_time_s"]) for f in files) / len(files),
                repeated_data_starts=sum(int(f["repeated_data_starts"]) for f in files),
                **summary(durations, "completed_only_s"))


def check_control(seed, runs, raw, output):
    """Different purposes with identical send behavior must be indistinguishable."""
    control = runs["control"][0]
    attack = runs["attack"][0]
    for directory, names in ((raw, ("packets.csv", "link.csv", "tcp_queue.csv")),
                             (output, ("observations.csv", "observation_keys.csv", "tcp_files.csv"))):
        for name in names:
            if not filecmp.cmp(directory / control / name, directory / attack / name, shallow=False):
                raise ValueError(f"Seed {seed}: control differs from attack in {name}")
    return dict(seed=seed, identical_packet_events=True, identical_observations=True,
                identical_tcp_outcomes=True)
