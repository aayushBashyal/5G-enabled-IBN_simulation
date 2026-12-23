"""Run live decision-environment checks. No learning or final evaluation."""

from phase2.workload import stream
from phase4b.workload import profile
from phase4c.__main__ import launch
from phase5.__main__ import intent, Intent


class Learning(Intent):
    image = "phase6a"
    controller = "live6a"
    modules = ("env6a", "live6a", "intent5", "live4b", "live", "risk", "enforcement", "phase3")
    dependencies = ("phase5",)
    audit = "audit6a"

    @staticmethod
    def prepare(folder, p):
        ports, files, truth = Intent.prepare(folder, p)
        if p["defer_tcp"]:
            for f in files:
                f["start_ms"] = (p["seconds"] + 5) * 1000
        return ports, files, truth

    @staticmethod
    def configure(p, cfg, delays):
        Intent.configure(p, cfg, delays)
        cfg.update(version=6, policy_seed=p["policy_seed"], start_decision=p["start_decision"])

    @staticmethod
    def options(p):
        return [*Intent.options(p), "--*.audit.learningReports=true"]


def plan(pilot):
    arms = {}
    for seed in (0, 7) if pilot else (7,):

        def add(
            name,
            case="mixed",
            mode="uniform",
            layout="separate",
            duration=15,
            capacity=10,
            bands=50,
            goal="balanced",
            fixture="",
            defer=False,
        ):
            p = profile(
                seed, duration, case=case, policy=mode, layout=layout, mbps=capacity, bands=bands
            )
            arms[f"{seed}-{name}"] = dict(
                p,
                contracts=[intent(goal, stop=duration + 2)],
                fixture=fixture,
                defer_tcp=defer,
                policy_seed=stream(seed, "choices6a").randrange(2**31),
                start_decision=stream(seed, "offset6a", duration).randint(4, 6),
            )

        if not pilot:
            add("smoke", duration=12)
            continue
        add("speed", duration=60, goal="continuity" if seed else "latency")
        for layout in ("same", "separate"):
            for mode in ("rule", "uniform"):
                add(f"{layout}-{mode}", mode=mode, layout=layout, duration=20 if seed == 0 else 24)
        for case in ("attack", "control", "flash"):
            add(case, case=case)
        add("normal", case="normal")
        add("fast", case="normal", capacity=20)
        add("deferred", case="normal", defer=True)
        if seed == 0:
            add("radio", capacity=100, bands=6)
        else:
            add("fault", fixture="telemetry")
    return arms


if __name__ == "__main__":
    launch("phase6a", plan, Learning)
