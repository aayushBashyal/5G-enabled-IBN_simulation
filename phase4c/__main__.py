"""Capacity and service experiments on isolated Simu5G. No external traffic."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile

from phase2.workload import NS, burst, flow_packets, stream
from phase3.__main__ import ROOT, CODE, invoke
from phase3b.__main__ import sources
from phase4b.__main__ import run, sha, write
from phase4b.workload import prepare, profile

LEVELS = (20, 40, 70, 90, 120, 150)
CAPACITIES = (10, 20, 100)


def levels(seed):
    return stream(seed, "calibration-order").sample(LEVELS, len(LEVELS))


def demand(p):
    """Shared random draws, 50 ordinary clients and a seeded skew in legitimate demand."""
    seed, n = p["seed"], p["n"]
    large = set(stream(seed, "active-clients").sample(range(n), 16))
    out = {}
    for ue in range(n):
        port = 10000 + 2 * ue
        weight = (5 if ue in large else 1) / (n + 4 * len(large))
        data = []
        for j, pct in enumerate(levels(seed)):
            rng = stream(seed, "app", ue, pct)
            mean = 4800 * 1000 / (p["reference_mbps"] * pct / 100 * weight)
            start = 2 * j * NS + max(1, round(rng.expovariate(1 / mean)))
            data.extend(
                (t, b, "ordinary") for t, b in burst(rng, start, 2 * (j + 1) * NS, mean, 400, 800)
            )
        out[port] = data
        out[port + 1] = flow_packets(seed, p["seconds"], port + 1, [])
    return out


class Calibration:
    controller = "live4b"
    modules = ("live4b", "live", "risk")

    @staticmethod
    def prepare(folder, p):
        return prepare(folder, p, demand(p))

    @staticmethod
    def configure(p, cfg, delays):
        cfg["budget_bps"] = p["budget"]

    @staticmethod
    def options(p):
        return [f"--*.router.ppp[1].queue.packetCapacity={p['queue']}"]


def plan(pilot):
    arms = {}
    for seed in (0, 7) if pilot else (7,):
        for cap in CAPACITIES if pilot else (10,):

            def add(label, ref=cap, policy="pass", queue=50, bands=50, legacy=False):
                p = profile(seed, 12, case="normal", policy=policy, mbps=cap, bands=bands)
                arms[f"{seed}-{cap}-{label}"] = dict(
                    p,
                    reference_mbps=ref,
                    queue=queue,
                    budget=8000000 if legacy else cap * 800000,
                    contrast=label,
                    levels=levels(seed),
                )

            add("scaled")
            add("relative", policy="adaptive")
            if cap != 10:
                add("fixed", ref=10)
                add("legacy", policy="adaptive", legacy=True)
            if cap == 10:
                add("shallow", queue=25)
                add("radio", bands=18)
    return arms


def launch(stage, design, extension):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pilot", action="store_true")
    group.add_argument("--analyze", type=Path)
    if stage == "phase5":
        group.add_argument(
            "--intents", type=Path, help="Local JSON intent list for a 20 s service experiment"
        )
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--simulate-only", action="store_true")
    parser.add_argument(
        "--image", default="5g-enabled-ibn-simulation:" + getattr(extension, "image", "phase5")
    )
    args = parser.parse_args()
    if args.analyze:
        root = args.analyze.resolve()
        spec = json.loads((root / "plan.json").read_text())
        expected = design(spec["pilot"])
        if stage == "phase5" and "custom" in spec["arms"] and not spec["pilot"]:
            expected = extension.custom(spec["arms"]["custom"]["contracts"])
        if spec["stage"] != stage or spec["arms"] != expected or args.simulate_only:
            parser.error("Unexpected design or analysis arguments")
    else:
        arms = design(args.pilot)
        if getattr(args, "intents", None):
            arms = extension.custom(json.loads(args.intents.read_text()))
        src = sources(args.image)
        src["record_radio"] = False
        for pkg in {"phase4b", "phase4c", stage, *getattr(extension, "dependencies", ())}:
            for path in (ROOT / pkg).glob("*.py"):
                src["source_sha256"][str(path.relative_to(ROOT))] = sha(path)
        src["controller_files"] = {
            m + ".py": sha(CODE / "ibn" / (m + ".py")) for m in extension.modules
        }
        if "custom" in arms:
            src["controller_files"]["compile5.py"] = sha(CODE / "ibn/compile5.py")
        (ROOT / "results").mkdir(exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix=stage + "-", dir=ROOT / "results"))
        print(root, flush=True)
        write(root / "plan.json", dict(stage=stage, pilot=args.pilot, arms=arms, source=src))

        def execute(item):
            name, p = item
            run((root, name, p, src, {}), extension)

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(execute, arms.items()))
    if not args.simulate_only:
        subprocess.run(invoke(getattr(extension, "audit", "audit5"), root), cwd=CODE, check=True)


if __name__ == "__main__":
    launch("phase4c", plan, Calibration)
