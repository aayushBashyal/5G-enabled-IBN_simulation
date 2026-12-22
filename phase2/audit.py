"""Leave-one-family-out development diagnostics. Never tune on final test runs."""

import csv
from collections import Counter, defaultdict
from itertools import groupby
from math import ceil
from typing import NamedTuple

from .metrics import ratio, summary


class Example(NamedTuple):
    second: int
    time_bin: int
    ue: int
    rate: int
    attack: bool
    busy: bool


def examples(path, seconds):
    with (path / "ground_truth.csv").open() as file:
        truth = {(int(row["second"]), int(row["ue"])): row for row in csv.DictReader(file)
                 if row["service"] == "target"}
    with (path / "observations.csv").open() as features, (path / "observation_keys.csv").open() as keys:
        for row, key in zip(csv.DictReader(features), csv.DictReader(keys), strict=True):
            if key["service"] != "target":
                continue
            t, ue = int(key["second"]), int(key["ue"])
            label = truth[t, ue]
            # Score only unambiguous full-exposure or fully inactive windows.
            fraction = float(label["attack_fraction"])
            busy = float(label["busy_fraction"])
            if fraction not in (0.0, 1.0) or busy not in (0.0, 1.0):
                continue
            yield Example(t, 10 * t // seconds, ue, int(row["router_payload_bps"]),
                          fraction == 1.0, busy == 1.0)


def auc(scores):
    groups = defaultdict(Counter)
    for score, label in scores:
        groups[score][label] += 1
    return grouped_auc(groups)


def grouped_auc(groups):
    """Fraction of positive-negative pairs ranked correctly, with half credit for ties."""
    positives = negatives = 0
    correct = 0
    for _, counts in sorted(groups.items()):
        correct += counts[True] * (negatives + counts[False] / 2)
        positives += counts[True]
        negatives += counts[False]
    return ratio(correct, positives * negatives)


def frequencies(train, field):
    counts = defaultdict(Counter)
    for row in train:
        counts[getattr(row, field)][row.attack] += 1

    return {key: (group[True] + 1) / (group.total() + 2) for key, group in counts.items()}


def clock_control(train, held):
    # Freeze the training lookup. Shift all held scenarios together, preserving
    # serial dependence and class counts. Offsets are controls, not extra seeds.
    scores = frequencies(train, "time_bin")
    by_second = defaultdict(Counter)
    bins = {}
    for row in held:
        by_second[row.second][row.attack] += 1
        bins[row.second] = row.time_bin
    seconds = sorted(by_second)
    values = []
    for offset in range(len(seconds)):
        groups = defaultdict(Counter)
        for index, second in enumerate(seconds):
            shifted = seconds[(index + offset) % len(seconds)]
            groups[scores.get(bins[shifted], 0.5)].update(by_second[second])
        value = grouped_auc(groups)
        if value is None:
            return dict(time_only_auc=None, **summary([], "shifted_time_auc"))
        values.append(value)
    return dict(time_only_auc=values[0], **summary(values[1:], "shifted_time_auc"))


def rate_threshold(train):
    # Optimize sensitivity + specificity on other development families only.
    positives = sum(row.attack for row in train)
    negatives = len(train) - positives
    if not positives or not negatives:
        return None
    best, threshold = -1, None
    tp = fp = 0
    for rate, rows in groupby(sorted(train, key=lambda r: -r.rate), key=lambda r: r.rate):
        for row in rows:
            tp += row.attack
            fp += not row.attack
        score = tp / positives - fp / negatives
        if score > best:
            best, threshold = score, rate
    return threshold


def diagnostic(by_seed):
    results = []
    for seed, held in sorted(by_seed.items()):
        train = [row for other, rows in by_seed.items() if other != seed for row in rows]
        threshold = rate_threshold(train)
        if threshold is None or not held:
            continue
        decisions = Counter((row.attack, row.rate >= threshold) for row in held)
        tp, fn = decisions[True, True], decisions[True, False]
        fp, tn = decisions[False, True], decisions[False, False]
        busy = [row for row in held if row.busy and not row.attack]
        identities = frequencies(train, "ue")
        results.append(dict(
            held_seed=seed, **clock_control(train, held),
            identity_only_auc=auc((identities.get(row.ue, 0.5), row.attack) for row in held),
            rate_only_auc=auc((row.rate, row.attack) for row in held),
            threshold_bps=threshold, tp=tp, fp=fp, tn=tn, fn=fn,
            precision=ratio(tp, tp + fp), recall=ratio(tp, tp + fn),
            f1=ratio(2 * tp, 2 * tp + fp + fn), fpr=ratio(fp, fp + tn), fnr=ratio(fn, fn + tp),
            busy_negatives=len(busy),
            busy_fpr=ratio(sum(row.rate >= threshold for row in busy), len(busy))))
    return results


def time_distribution(by_seed):
    rows = []
    for seed, data in sorted(by_seed.items()):
        for decile in range(10):
            bucket = [item for item in data if item.time_bin == decile]
            positives = sum(item.attack for item in bucket)
            rows.append(dict(seed=seed, time_decile=decile, examples=len(bucket),
                             attack_examples=positives, fraction=ratio(positives, len(bucket))))
    return rows


def matched_diagnostic(families):
    """Restrict the comparison to the same participating devices and seconds."""
    rows = []
    for seed, runs in sorted(families.items()):
        if not runs.get("attack"):
            continue
        attack = runs["attack"]
        for scenario in ("flash", "control"):
            if scenario not in runs:
                continue
            genuine = runs[scenario]
            if [(r.second, r.ue) for r in genuine] != [(r.second, r.ue) for r in attack]:
                raise ValueError("Unmatched crowd membership")
            scores = [(r.rate, r.attack) for r in attack + genuine]
            rows.append(dict(seed=seed, genuine=scenario, matched_ue_seconds=len(genuine),
                             rate_only_auc=auc(scores),
                             equal_rates=sum(a.rate == b.rate for a, b in zip(attack, genuine))))
    return rows


def rate_distribution(by_seed):
    """Check overlap using observed payload rates, including quiet seconds."""
    rows = []
    for seed, data in sorted(by_seed.items()):
        for attack, busy in ((False, False), (False, True), (True, False), (True, True)):
            rates = [item.rate for item in data if item.attack == attack and item.busy == busy]
            rows.append(dict(seed=seed, attack=int(attack), busy=int(busy),
                             router_payload_bps_p05=sorted(rates)[ceil(0.05 * len(rates)) - 1] if rates else None,
                             **summary(rates, "router_payload_bps")))
    return rows
