"""Development-only matched trials. Every arm restarts from time zero."""

from phase4b.workload import profile
from phase5.__main__ import intent
from phase6b4.design import Diagnostic, variant

SEEDS = range(40, 48)
CONDITIONS = {
    "same10": ("mixed", "same", 10, 6),
    "split10": ("mixed", "separate", 10, 6),
    "crowd10": ("flash", "separate", 10, 6),
    "split20": ("mixed", "separate", 20, 14),
}
PROTOCOL = dict(
    budgets=[70, 75, 80, 85, 90],
    reference=80,
    seconds=19,
    earliest=4,
    last=14,
    horizon=3,
    deadline_ms=200,
    primary_pp=1,
    thresholds_pp=[0.5, 1, 2],
    guards=["compromised_ordinary", "harmful_delivery", "pressure_fraction", "genuine_tail"],
    high_demand=1.2,
    minimum_seeds=3,
    resamples=10000,
    resample_seed=6101,
)


def design(pilot=True):
    arms = {}
    for seed in SEEDS if pilot else [7]:
        seconds = PROTOCOL["seconds"]
        v = variant(seed, seconds)
        for condition, (case, layout, mbps, load) in CONDITIONS.items():
            if not pilot and condition != "split10":
                continue
            p = profile(
                seed, seconds, case=case, layout=layout, mbps=mbps, policy="rule", branch_study=True
            )
            group = f"s{seed}-{condition}"
            for pct in PROTOCOL["budgets"]:
                arms[f"{group}-{pct}"] = dict(
                    p,
                    contracts=[intent(stop=seconds + 2)],
                    fixture="",
                    policy_seed=0,
                    start_decision=PROTOCOL["earliest"],
                    rotation=0,
                    variant=v,
                    levels=[[seconds, load]],
                    defer_tcp=False,
                    group=group,
                    condition=condition,
                    pct=pct,
                )
    return arms


class Study(Diagnostic):
    controller = "live6c1"
    modules = (*Diagnostic.modules, "live6c1")

    @staticmethod
    def split(p):
        if p["seed"] not in SEEDS and p["seed"] != 7:
            raise ValueError("Unregistered seed")
        return "development"

    @staticmethod
    def configure(p, cfg, delays):
        Diagnostic.configure(p, cfg, delays)
        cfg["intervention"] = dict(
            owner="lab-operator",
            scope="edge/target/udp5000",
            version=1,
            assigned_pct=p["pct"],
            allowed_pct=PROTOCOL["budgets"],
            max_changes=1,
            last_tick=PROTOCOL["last"],
        )
