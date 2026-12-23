"""Matched workload families. No policy outcomes participate in scheduling."""

from phase2.workload import NS, stream, burst, schedule
from phase4b.workload import prepare
from phase4b.__main__ import write
from phase6b.design import FITS, RULE, slice_workload
from phase6b3.design import Calibration, setting

LEGACY = "d0705e9e524cbc2e87aa61b165b51245a2e7a673dc7ffc64f3d163896205a4bf"
TESTED = (
    "rule",
    "pass",
    "legacy",
    *(f"{reward}{fit}" for reward in ("service", "oracle") for fit in FITS),
)
PROTOCOL = {
    k: v for k, v in RULE.items() if k not in ("sensitivity", "discount_sensitivity", "checkpoints")
}
PROTOCOL.update(
    episodes=8,
    checkpoints=[8],
    opportunity_decay=100,
    application_ms=100,
    target_ms=200,
    legacy_sha256=LEGACY,
    validation_seeds=[205, 206, 207],
    screen=[
        "timely_genuine",
        "compromised_ordinary",
        "harmful_delivery",
        "pressure_fraction",
        "genuine_tail",
    ],
    rewards=["service", "oracle"],
    strong_points=10,
    continuity_tail=0.5,
    latency_reply_weight=2,
)


def variant(seed, seconds):
    # Reject only missing coverage in the exogenous schedule, before any simulation.
    events = schedule(seed, 120, "mixed")
    for v in range(64, 164):
        start = stream(seed, "window6b", v).randrange(0, 46) * NS
        span = sum(
            max(0, min(e["end_ns"], start + seconds * NS) - max(e["start_ns"], start))
            for e in events
            if e["role"] == "attack"
        )
        if 3 * NS <= span <= (seconds - 3) * NS:
            return v
    raise ValueError("No paired interval")


def arm(
    seed,
    cap,
    policy,
    case="normal",
    seconds=18,
    layout="separate",
    load=0,
    bands=50,
    defer=False,
    goal="balanced",
    fit=0,
    episode=0,
    reward="none",
    shift=False,
):
    p = setting(
        seed,
        cap,
        policy,
        case,
        layout,
        scaled=bool(load),
        duration=seconds,
        variant=variant(seed, seconds),
        shift=shift,
        fit=fit,
        episode=episode,
        goal=goal,
        checkpoint=episode - 1 if episode else 8 if fit else 0,
    )
    # Fixed demand for diagnostic contrasts. Variable segment count and widths elsewhere.
    levels = []
    if load == "vary":
        rng = stream(seed, "service64", seconds)
        count = rng.randint(4, 7)
        cuts = sorted(rng.sample(range(1, seconds - count + 1), count - 1))
        ends = [k + i + 1 for i, k in enumerate(cuts)] + [seconds]
        rates = rng.sample([25, 45, 65, 80, 90, 105, 120], count)
        levels = [[end, cap * rate / 100] for end, rate in zip(ends, rates, strict=True)]
    elif load:
        levels = [[seconds, load]]
    return dict(p, levels=levels, bands=bands, defer_tcp=defer, reward=reward)


def design(pilot=True):
    if not pilot:
        return dict(smoke=arm(7, 10, "uniform", "mixed", seconds=12, load=5))
    runs = {}
    for seed in (1, 2):
        for name, cap, load in (
            ("light10", 10, 0),
            ("light20", 20, 0),
            ("busy10", 10, 8),
            ("busy20", 20, 8),
            ("over10", 10, 12),
            ("over20", 20, 12),
        ):
            runs[f"d-{seed}-{name}"] = arm(seed, cap, "rule", load=load)
        for name, kw in (
            ("lightNoTCP", dict(defer=True)),
            ("busyNoTCP", dict(defer=True, load=8)),
            ("radio", dict(bands=18, load=8)),
        ):
            runs[f"d-{seed}-{name}"] = arm(seed, 10, "rule", **kw)
        runs[f"d-{seed}-overRelease"] = arm(seed, 10, "pass", load=12)
        for mode in ("rule", "graded"):
            runs[f"d-{seed}-mixed-{mode}"] = arm(
                seed, 10, mode, "mixed", load=6, layout="same" if seed == 1 else "separate"
            )
    for i, (seconds, case, cap, goal, layout) in enumerate(
        (
            (24, "normal", 10, "balanced", "separate"),
            (27, "mixed", 20, "latency", "same"),
            (21, "control", 10, "continuity", "separate"),
            (24, "mixed", 10, "balanced", "same"),
            (27, "flash", 20, "continuity", "same"),
            (24, "mixed", 10, "latency", "separate"),
            (21, "mixed", 20, "balanced", "separate"),
            (27, "mixed", 10, "balanced", "separate"),
        ),
        1,
    ):
        for reward in PROTOCOL["rewards"]:
            for f in FITS:
                runs[f"t-{reward}{f}-{i}"] = arm(
                    103 + i,
                    cap,
                    "learn",
                    case,
                    seconds,
                    layout,
                    "vary",
                    fit=f,
                    episode=i,
                    reward=reward,
                    goal=goal,
                    shift=i % 3 == 0,
                )
    for seed in PROTOCOL["validation_seeds"]:
        for sh in (False, True):
            for label in (*TESTED, "normal"):
                fit = next((f for f in FITS if label in (f"service{f}", f"oracle{f}")), 0)
                reward = label[:-2] if fit else "none"
                mode = "greedy" if fit else "rule" if label == "normal" else label
                runs[f"v-{seed}-{int(sh)}-{label}"] = arm(
                    seed,
                    20 if seed == 207 else 10,
                    mode,
                    "normal" if label == "normal" else "mixed",
                    24,
                    "same" if seed == 206 else "separate",
                    "vary",
                    fit=fit,
                    reward=reward,
                    shift=sh,
                )
    return runs


def workload(p):
    data, events = slice_workload(p)
    if not p["levels"]:
        return data, events
    seed = p["seed"]
    hot = set(stream(seed, "hot64").sample(range(p["n"]), 10))
    for ue in range(p["n"]):
        port = 10000 + 2 * ue
        data[port] = [item for item in data[port] if item[2] != "ordinary"]
        share = (5 if ue in hot else 1) / (p["n"] + 4 * len(hot))
        start = 0
        for i, (end, mbps) in enumerate(p["levels"]):
            rng = stream(seed, "application64", ue, i)
            mean = 4_800_000 / (mbps * share)
            first = start * NS + max(1, round(rng.expovariate(1 / mean)))
            for t, b in burst(rng, first, end * NS, mean, 400, 800):
                data[port].append(((t + p["rotation"] * NS) % (p["seconds"] * NS), b, "ordinary"))
            start = end
        data[port].sort()
    return data, events


class Diagnostic(Calibration):
    @staticmethod
    def split(p):
        if p["seed"] in (1, 2, 7):
            return "development"
        if 104 <= p["seed"] <= 111:
            return "train"
        if p["seed"] in PROTOCOL["validation_seeds"]:
            return "validation"
        raise ValueError("Unregistered seed")

    @staticmethod
    def prepare(folder, p):
        data, events = workload(p)
        ports, files, sha = prepare(folder, p, data, events=events)
        for f in files:
            rng = stream(p["seed"], "file64", f["sink"])
            f["start_ms"] = (
                (p["seconds"] + 5) * 1000
                if p["defer_tcp"]
                else rng.randint(500, p["seconds"] * 1000 - 1500)
            )
        write(folder / "intents.json", p["contracts"])
        stop = p["contracts"][0]["until_ns"]
        (folder / "authority.txt").write_text(
            "".join(f"{i} 1 {stop}\n" for i in range(1, p["seconds"]))
        )
        return ports, files, sha

    @staticmethod
    def options(p):
        return [*Calibration.options(p), "--*.audit.pathReports=true"]
