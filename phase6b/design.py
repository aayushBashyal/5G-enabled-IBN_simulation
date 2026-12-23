"""Frozen development diagnostics, paired training curriculum and validation blocks."""

from phase2.workload import NS, split, stream
from phase4b.workload import events_for, prepare, profile, traffic
from phase4b.__main__ import write
from phase5.__main__ import intent
from phase6a.__main__ import Learning

FITS = [11, 23, 37]
CHECKPOINTS = [10, 20]
RULE = dict(
    udp_tail=0.25,
    tail_fraction=0.10,
    sensitivity=[0, 0.25, 0.5],
    criterion="no-regression",
    weights=[1, 1, 1],
    stress_ppm=950000,
    discount=0.95,
    discount_sensitivity=[0.9, 0.95, 0.99],
    hidden=[128, 128],
    optimizer="adam",
    lr=0.0003,
    batch=64,
    replay=20000,
    sync=250,
    epsilon_start=1.0,
    epsilon_end=0.05,
    episodes_per_round=2,
    fits=FITS,
    checkpoints=CHECKPOINTS,
)


def arm(
    seed,
    duration,
    policy,
    mbps=10,
    case="mixed",
    layout="separate",
    *,
    shift=False,
    fit=0,
    episode=0,
    checkpoint=0,
    goal="balanced",
    variant=0,
):
    p = profile(seed, duration, case=case, policy=policy, layout=layout, mbps=mbps, learning=True)
    return dict(
        p,
        contracts=[intent(goal, stop=duration + 2)],
        fixture="",
        policy_seed=stream(fit, seed, "exploration", episode).randrange(2**31),
        start_decision=stream(seed, "start6b", variant).randint(4, 9),
        rotation=duration // 3 if shift else 0,
        variant=variant,
        fit=fit,
        episode=episode,
        checkpoint=checkpoint,
    )


def plan(pilot):
    if not pilot:
        return {"smoke": arm(7, 12, "uniform")}
    runs = {}
    for seed in (1, 2):
        for mbps in (10, 20):
            for name, case, mode, shift in (
                ("normal", "normal", "rule", False),
                ("rule", "mixed", "rule", False),
                ("uniform", "mixed", "uniform", False),
                ("shift-rule", "mixed", "rule", True),
                ("shift-uniform", "mixed", "uniform", True),
                ("flash", "flash", "rule", False),
            ):
                runs[f"d-{seed}-{mbps}-{name}"] = arm(
                    seed, 24, mode, mbps, case, "same" if seed == 1 else "separate", shift=shift
                )
    # Every fit sees the same 20 episodes, including four repeated network seeds
    # with a new application slice. Each pair is a synchronous collection round.
    seeds = list(range(104, 120)) + [104, 109, 114, 119]
    cases = [
        "mixed",
        "flash",
        "mixed",
        "normal",
        "mixed",
        "busy",
        "attack",
        "mixed",
        "control",
        "mixed",
        "mixed",
        "flash",
        "mixed",
        "attack",
        "mixed",
        "normal",
        "mixed",
        "control",
        "mixed",
        "mixed",
    ]
    durations = [48, 54, 60, 66, 72] * 4
    stream(0, "horizon6b").shuffle(durations)
    for e, (seed, case, duration) in enumerate(zip(seeds, cases, durations, strict=True), 1):
        for fit in FITS:
            runs[f"t-{fit}-{e:02}"] = arm(
                seed,
                duration,
                "learn",
                20 if e in (3, 6, 10, 12, 15, 16, 19) else 10,
                case,
                "same" if e % 4 in (1, 2) else "separate",
                fit=fit,
                episode=e,
                variant=int(e > 16),
                checkpoint=e - 1 - (e - 1) % 2,
                goal=("balanced", "latency", "continuity", "balanced")[(e - 1) % 4],
            )
    for seed in (202, 203, 204):
        cap = 20 if seed == 204 else 10
        layout = "same" if seed == 203 else "separate"
        runs[f"v-{seed}-normal"] = arm(seed, 30, "rule", cap, "normal", layout)
        for shift in (False, True):
            prefix = f"v-{seed}-" + ("shift-" if shift else "")
            for policy in ("rule", "clock", "pass"):
                runs[prefix + policy] = arm(seed, 30, policy, cap, layout=layout, shift=shift)
            for fit in FITS:
                for ck in CHECKPOINTS:
                    runs[prefix + f"q{fit}-{ck}"] = arm(
                        seed, 30, "greedy", cap, layout=layout, shift=shift, fit=fit, checkpoint=ck
                    )
    return runs


def slice_workload(p):
    # Draw from one fixed-length parent. An episode's end does not compress its demand cycle.
    seed, seconds, variant = p["seed"], p["seconds"], p["variant"]
    parent = dict(p, seconds=120)
    events = events_for(parent)
    origin = stream(seed, "window6b", variant).randrange(0, 46) * NS
    end = origin + seconds * NS
    width = seconds * NS
    delta = p["rotation"] * NS
    data = traffic(parent, events)
    cropped = {
        k: sorted(
            ((t - origin + delta) % width, b, role) for t, b, role in rows if origin <= t < end
        )
        for k, rows in data.items()
    }
    schedule = []
    for ev in events:
        a, b = max(origin, ev["start_ns"]), min(end, ev["end_ns"])
        if a >= b:
            continue
        left = (a - origin + delta) % width
        right = left + b - a
        schedule.append(dict(ev, start_ns=left, end_ns=min(width, right)))
        if right > width:
            schedule.append(dict(ev, start_ns=0, end_ns=right - width))
    return cropped, sorted(schedule, key=lambda e: e["start_ns"])


class Study(Learning):
    @staticmethod
    def split(p):
        return split(p["seed"])

    @staticmethod
    def prepare(folder, p):
        demand, events = slice_workload(p)
        ports, files, sha = prepare(folder, p, demand, events=events)
        # A separate application clock, independent of the workload slice and learner.
        for f in files:
            rng = stream(p["seed"], "file6b", p["variant"], f["sink"])
            f["start_ms"] = rng.randint(500, p["seconds"] * 1000 - 1500)
        write(folder / "intents.json", p["contracts"])
        stop = p["contracts"][0]["until_ns"]
        (folder / "authority.txt").write_text(
            "".join(f"{i} 1 {stop}\n" for i in range(1, p["seconds"]))
        )
        return ports, files, sha
