"""Capacity calibration by ordinary application demand. Offline labels never reach the policy."""

from phase2.workload import NS, stream, burst
from phase4b.workload import prepare
from phase4b.__main__ import write
from phase6b.design import Study, arm, slice_workload, RULE, FITS

PROTOCOL = dict(
    RULE,
    checkpoints=[30],
    episodes=30,
    opportunity_decay=400,
    service_kbps=128,
    sensitivity=[64, 128, 256],
    strong_points=10,
    choice_fraction=0.5,
    minimum_opportunities=12,
    minimum_fraction=0.20,
    minimum_strong=5,
)
LEVELS = [40, 70, 90, 110, 140]


def setting(seed, cap, policy, case, layout="separate", scaled=True, duration=20, **kw):
    p = arm(seed, duration, policy, cap, case, layout, **kw)
    return dict(
        p,
        scaled=scaled,
        levels=stream(seed, "levels63", p["variant"]).sample(LEVELS, 5) if scaled else [],
    )


def design(pilot=True):
    runs = {}
    if not pilot:
        return {"smoke": setting(7, 10, "uniform", "normal", duration=12)}
    for seed in (1, 2):
        for cap in (10, 20):
            for label, case, layout, scaled in (
                ("quiet", "normal", "separate", False),
                ("fixed", "mixed", "separate", False),
                ("relative", "normal", "separate", True),
                ("flash", "flash", "separate", True),
                ("same", "mixed", "same", True),
                ("separate", "mixed", "separate", True),
            ):
                runs[f"d-{seed}-{cap}-{label}"] = setting(seed, cap, "graded", case, layout, scaled)
            for layout in ("same", "separate"):
                for mode in ("rule", "uniform", "graded"):
                    runs[f"d-{seed}-{cap}-check-{layout}-{mode}"] = setting(
                        seed, cap, mode, "mixed", layout, variant=1, shift=True
                    )
    # Thirty matched episodes per initialization. Introduce contention first, then
    # alternate difficult cases with genuine controls. Episode length is pre-shuffled.
    cases = (
        "normal normal flash busy mixed normal mixed control flash mixed "
        "attack mixed normal mixed flash mixed control mixed busy mixed "
        "mixed attack mixed flash mixed control mixed normal mixed mixed"
    ).split()
    durations = [30, 36, 42] * 10
    stream(63, "duration").shuffle(durations)
    for e, (case, seconds) in enumerate(zip(cases, durations, strict=True), 1):
        for fit in FITS:
            runs[f"t-{fit}-{e:02}"] = setting(
                104 + (e - 1) % 16,
                20 if e % 4 in (0, 1) else 10,
                "learn",
                case,
                "same" if e % 4 in (1, 3) else "separate",
                scaled=e not in (1, 13, 28),
                duration=seconds,
                episode=e,
                fit=fit,
                checkpoint=(e - 1) // 2 * 2,
                goal=("balanced", "latency", "balanced", "continuity", "balanced")[e % 5],
                variant=10 + e,
                shift=e % 3 == 0,
            )
    for seed in (202, 203, 204):
        cap = 20 if seed == 204 else 10
        layout = "same" if seed == 203 else "separate"
        for shift in (False, True):
            prefix = f"v-{seed}-" + ("shift-" if shift else "")
            for mode in ("normal", "pass", "rule", "clock", "graded", "myopic", *FITS):
                learned = mode in FITS
                name = f"q{mode}-30" if learned else mode
                runs[prefix + name] = setting(
                    seed,
                    cap,
                    "greedy" if learned else "rule" if mode == "normal" else mode,
                    "normal" if mode == "normal" else "mixed",
                    layout,
                    duration=30,
                    shift=shift,
                    fit=mode if learned else 0,
                    checkpoint=30 if learned else 0,
                )
    return runs


def workload(p):
    data, events = slice_workload(p)
    if not p["scaled"]:
        return data, events
    # Replace only the ordinary target application. Other registered streams are unchanged.
    seed, variant, n = p["seed"], p["variant"], p["n"]
    length = p["seconds"] * NS
    hot = set(stream(seed, "active63", variant).sample(range(n), 10))
    for ue in range(n):
        port = 10000 + 2 * ue
        data[port] = [x for x in data[port] if x[2] != "ordinary"]
        share = (5 if ue in hot else 1) / (n + 4 * len(hot))
        for i, level in enumerate(p["levels"]):
            rng = stream(seed, "genuine63", variant, ue, i)
            mean = 4_800_000 / (p["mbps"] * level / 100 * share)
            first = i * length // 5 + max(1, round(rng.expovariate(1 / mean)))
            for t, b in burst(rng, first, (i + 1) * length // 5, mean, 400, 800):
                data[port].append(((t + p["rotation"] * NS) % length, b, "ordinary"))
        data[port].sort()
    return data, events


class Calibration(Study):
    controller = "live63"
    modules = (*Study.modules, "gate63", "live63")

    @staticmethod
    def prepare(folder, p):
        data, events = workload(p)
        ports, files, sha = prepare(folder, p, data, events=events)
        for f in files:
            rng = stream(p["seed"], "file6b", p["variant"], f["sink"])
            f["start_ms"] = rng.randint(500, p["seconds"] * 1000 - 1500)
        write(folder / "intents.json", p["contracts"])
        stop = p["contracts"][0]["until_ns"]
        (folder / "authority.txt").write_text(
            "".join(f"{i} 1 {stop}\n" for i in range(1, p["seconds"]))
        )
        return ports, files, sha

    @staticmethod
    def configure(p, cfg, delays):
        Study.configure(p, cfg, delays)
        cfg.update(strong_points=10)
