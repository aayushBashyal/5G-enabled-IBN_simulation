"""Matched intent experiments and fail-safe engineering fixtures."""

import json
import subprocess
from phase3.__main__ import CODE, invoke

from phase4c.__main__ import launch
from phase4b.workload import profile, prepare
from phase4b.__main__ import write
from phase2.workload import NS


def intent(name="balanced", version=1, start=0, stop=30):
    return dict(
        owner="lab-operator",
        scope="edge/target/udp5000",
        purpose=name,
        version=version,
        start_ns=round(start * NS),
        until_ns=round(stop * NS),
        priority=1,
        minimum_bps=0,
        deadline_ms=200,
        target_pct=95,
        window_s=10,
        allowed=["release", "hold", "session", "flow"],
        rollback="expire",
    )


def plan(pilot):
    arms = {}

    def add(name, objective="balanced", seed=7, layout="separate", case="mixed", fixture="", **kw):
        p = profile(seed, 12, case=case, layout=layout, policy="intent", **kw)
        contracts = [intent(objective)]
        if fixture == "switch":
            contracts = [intent("latency", stop=6), intent("continuity", 2, start=6)]
        if fixture == "conflict":
            contracts.append(intent("latency", 2))
        if fixture == "withdraw":
            contracts = [intent(stop=5.05)]
        if fixture == "binding":
            p["binding_end"] = 5.05
        arms[name] = dict(p, contracts=contracts, fixture=fixture)

    if not pilot:
        add("smoke")
        return arms
    for seed in (0, 7):
        for layout in ("same", "separate"):
            for name in ("latency", "continuity", "balanced"):
                add(f"{seed}-{layout}-{name}", name, seed, layout)
        add(f"{seed}-normal", seed=seed, case="normal")
    for scenario in ("attack", "control"):
        add(scenario, case=scenario)
    for f in (
        "switch",
        "telemetry",
        "binding",
        "delayed",
        "forbidden",
        "withdraw",
        "radio",
        "conflict",
    ):
        args = dict(mbps=100, bands=6) if f == "radio" else {}
        add(f, fixture=f, **args)
    return arms


class Intent:
    controller = "live5"
    modules = ("live", "live4b", "risk", "live5", "intent5")

    @staticmethod
    def custom(contracts):
        p = profile(seed=7, seconds=20, mbps=20, case="mixed", policy="intent")
        command = invoke("compile5", str(p["seconds"]), str(p["mbps"] * 1000000))
        tape = json.loads(
            subprocess.check_output(command, cwd=CODE, input=json.dumps(contracts), text=True)
        )
        return {"custom": dict(p, contracts=contracts, fixture="custom", grants=tape)}

    @staticmethod
    def prepare(folder, p):
        result = prepare(folder, p)
        # Independent authority tape. No grants in the deliberately conflicting case.
        lines = []
        for t in range(1, p["seconds"]):
            active = [i for i in p["contracts"] if i["start_ns"] <= t * NS < i["until_ns"]]
            v, end = (active[0]["version"], active[0]["until_ns"]) if len(active) == 1 else (0, 0)
            lines.append(f"{t} {v} {end}\n")
        if "grants" in p:
            lines = [f"{t} {version} {end}\n" for t, version, end in p["grants"]]
        (folder / "authority.txt").write_text("".join(lines))
        write(folder / "intents.json", p["contracts"])
        return result

    @staticmethod
    def configure(p, cfg, delays):
        cfg.update(
            version=5,
            capacity_bps=p["mbps"] * 1000000,
            queue_packets=50,
            budget_bps=p["mbps"] * 800000,
            contracts=p["contracts"],
        )
        if p["fixture"] in ("withdraw", "binding"):
            delays[4] = 100
        if p["fixture"] == "delayed":
            delays[2] = 1700
        if p["fixture"] == "telemetry":
            cfg["faults"] = {
                "3": "missing",
                "4": "stale",
                "5": "reordered",
                "6": "duplicate",
                "7": "missing_client",
            }
        if p["fixture"] == "forbidden":
            cfg["faults"] = {"3": "forbidden", "5": "forbidden"}

    @staticmethod
    def options(p):
        return ["--*.audit.intentControl=true"]


if __name__ == "__main__":
    launch("phase5", plan, Intent)
