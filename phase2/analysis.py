"""Reconcile run outputs, form matched contrasts and publish analysis atomically."""

import csv
import hashlib
import json
import tempfile
from collections import defaultdict
from math import ceil, sqrt
from pathlib import Path
from statistics import fmean, stdev

from .audit import diagnostic, examples, matched_diagnostic, rate_distribution, time_distribution
from .extract import extract, verify
from .metrics import ratio
from .transfers import application_metrics, check_control
from .workload import NS, SERVICES


def write_csv(path, rows):
    if rows:
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def periods(events, seconds):
    """Complete active windows, plus up to 10 contiguous clear seconds per side."""
    segments = [(e["start_ns"], e["end_ns"]) for e in events if e["role"] == "attack"]
    during, clear = set(), set(range(seconds))
    before, after = set(), set()
    for start, end in segments:
        during.update(range(ceil(start / NS), end // NS))
        clear.difference_update(range(start // NS, ceil(end / NS)))
    for start, end in segments:
        for i in range(start // NS - 1, start // NS - 11, -1):
            if i not in clear:
                break
            before.add(i)
        for i in range(ceil(end / NS), ceil(end / NS) + 10):
            if i not in clear:
                break
            after.add(i)
    # In a short gap a window can be adjacent to two events. Avoid double counting.
    return {"before": before - after, "during": during, "after": after - before}


def paired_metrics(path, windows, service, members):
    sent = delivered = missed = count = received = attack = 0
    source_sent = source_delivered = 0
    unsent = source_unsent = 0
    delays, jitter, users = [], [], defaultdict(int)
    with (path / "flows.csv").open() as file:
        for row in csv.DictReader(file):
            second = int(row["second"])
            if row["service"] != service or second not in windows:
                continue
            ue = int(row["ue"])
            suppressed = int(row.get("unsent_media_bytes", 0))
            unsent += suppressed
            sent += int(row["legit_sent_bytes"])
            delivered += int(row["legit_delivered_bytes_by_send"])
            count += int(row["legit_sent_packets"])
            missed += int(row["legit_deadline_misses"])
            received += int(row["legit_received_bytes"])
            users[ue] += int(row["legit_received_bytes"])
            attack += int(row["attack_received_bytes"])
            if ue in members.get(second, ()):
                source_unsent += suppressed
                source_sent += int(row["legit_sent_bytes"])
                source_delivered += int(row["legit_delivered_bytes_by_send"])
            if row["legit_delay_ms_mean"]:
                delays.append((float(row["legit_delay_ms_mean"]), int(row["legit_delay_ms_n"])))
            if row["legit_jitter_ms"]:
                jitter.append((float(row["legit_jitter_ms"]), int(row["legit_jitter_n"])))

    def weighted(pairs):
        return ratio(sum(value * n for value, n in pairs), sum(n for _, n in pairs))

    scale = 8 / len(windows) / 1e6
    return dict(legit_sent_bytes=sent, legit_requested_bytes=sent + unsent,
                legit_demand_served=ratio(delivered, sent + unsent),
                legit_goodput_mbps=received * scale,
                legit_delivered_fraction=ratio(delivered, sent), loss_2s=ratio(missed, count),
                delay_ms=weighted(delays), jitter_ms=weighted(jitter), attack_mbps=attack * scale,
                per_ue_p05_mbps=sorted(users.values())[ceil(len(users) * 0.05) - 1] * scale,
                active_source_legit_sent_bytes=source_sent,
                active_source_requested_bytes=source_sent + source_unsent,
                active_source_demand_served=ratio(source_delivered, source_sent + source_unsent),
                active_source_legit_delivery=ratio(source_delivered, source_sent))


def compare(seed, runs, source, output):
    rows = []
    for base, added in (("normal", "attack"), ("busy", "mixed")):
        if base not in runs or added not in runs:
            continue
        directory, meta = runs[added]
        events = json.loads((source / directory / "traffic_schedule.json").read_text())
        members = {i: e["sources"] for e in events if e["role"] == "attack"
                   for i in range(ceil(e["start_ns"] / NS), e["end_ns"] // NS)}
        for phase, windows in periods(events, meta["seconds"]).items():
            if not windows:
                continue
            for name in SERVICES:
                clean = paired_metrics(output / runs[base][0], windows, name, members)
                affected = paired_metrics(output / directory, windows, name, members)
                for key in ("legit_requested_bytes", "active_source_requested_bytes"):
                    verify(clean[key] == affected[key], f"Unmatched {key}")
                rows.append(dict(seed=seed, reference=base, scenario=added, service=name,
                                 period=phase, seconds=len(windows),
                                 **{"reference_" + k: v for k, v in clean.items()},
                                 **{"observed_" + k: v for k, v in affected.items()},
                                 goodput_delta_mbps=affected["legit_goodput_mbps"] - clean["legit_goodput_mbps"]))
    return rows


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        if row["period"] == "during":
            groups[row["scenario"], row["service"]].append(row["goodput_delta_mbps"])
    results = []
    for (scenario, service), values in groups.items():
        n = len(values)
        sd = stdev(values) if n > 1 else None
        # Student t, 0.975 quantile, df=2 for the three-family development pilot.
        half = 4.30265273 * sd / sqrt(n) if n == 3 else None
        avg = fmean(values)
        results.append(dict(scenario=scenario, service=service, independent_seeds=n,
                            mean_delta_mbps=avg, sd_mbps=sd,
                            pilot_ci95_low=avg - half if half is not None else None,
                            pilot_ci95_high=avg + half if half is not None else None))
    return results


def analyze(root):
    runs = defaultdict(dict)
    by_seed = defaultdict(list)
    pairs, totals = [], []
    applications, controls = [], []
    matched = defaultdict(dict)
    manifests = sorted(root.glob("*/manifest.json"))
    verify(manifests, "No simulation manifests found")
    for path in manifests:
        meta = json.loads(path.read_text())
        family = runs[meta["seed"]]
        verify(meta["scenario"] not in family, "Duplicate seed/scenario")
        family[meta["scenario"]] = (path.parent.name, meta)
    plans = {(m["seconds"], m["split"], m["config"], m["image_id"])
             for family in runs.values() for _, m in family.values()}
    verify(len(plans) == 1, "Analyze one duration, split, profile and simulator image at a time")
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        output = Path(temporary)
        for seed, family in runs.items():
            digests = {}
            for scenario, (directory, meta) in family.items():
                print("Checking", directory, flush=True)
                for role, details in meta["workload"].items():
                    if details["packets"]:
                        stream = "attack" if scenario in ("flash", "control") and role == "busy" else role
                        verify(digests.setdefault(stream, details) == details, f"Unmatched {role} packets")
                destination = output / directory
                destination.mkdir()
                report = extract(root / directory, meta, destination)
                if meta.get("uploads"):
                    applications.append(application_metrics(destination, meta, report["target"]))
                for name, counts in report.items():
                    totals.append(dict(seed=seed, scenario=scenario, service=name,
                                       sent=counts["sent_packets"], received=counts["received_packets"],
                                       queue_drops=counts["queue_drops_by_send"],
                                       unresolved=counts["unresolved"],
                                       deadline_misses=counts["deadline_misses"]))
                if meta["split"] == "development":
                    data = list(examples(destination, meta["seconds"]))
                    if scenario != "control":
                        by_seed[seed].extend(data)
                    if meta.get("uploads") and scenario in ("flash", "control", "attack"):
                        matched[seed][scenario] = [r for r in data if r.attack or r.busy]
            if {"control", "attack"} <= family.keys():
                controls.append(check_control(seed, family, root, output))
            pairs.extend(compare(seed, family, root, output))
        write_csv(output / "applications.csv", applications)
        write_csv(output / "controls.csv", controls)
        write_csv(output / "matched_rates.csv", matched_diagnostic(matched))
        write_csv(output / "totals.csv", totals)
        write_csv(output / "paired.csv", pairs)
        write_csv(output / "summary.csv", summarize(pairs))
        write_csv(output / "leakage.csv", diagnostic(by_seed))
        write_csv(output / "time_distribution.csv", time_distribution(by_seed))
        write_csv(output / "rate_distribution.csv", rate_distribution(by_seed))
        hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in Path(__file__).parent.glob("*.py")}
        (output / "analysis_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n")
        target = root / "analysis"
        if target.exists():
            target = root / ("analysis-" + output.name)
        output.rename(target)
    print("Verified analysis:", target)
