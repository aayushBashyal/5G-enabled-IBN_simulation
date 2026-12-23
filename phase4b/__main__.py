"""Launch the isolated Phase 4B study or re-audit recorded evidence."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from phase2.workload import stream, upload_options
from phase3.__main__ import CODE, ROOT, invoke, run_simulator
from phase3b.__main__ import sources

from .workload import prepare, profile


def plan_for(mode, seconds=None):
    if mode == "pilot":
        return {
            f"{seed}-{group}-{arm}": profile(seed, seconds or 30, policy=arm, stratum=group)
            for seed in (0, 1, 2, 7)
            for group in ("rising", "sustained", "clearing")
            for arm in ("keep", "release")
        }
    if mode == "checks":

        def check(**kwargs):
            return profile(seconds=seconds or 15, **kwargs)

        return dict(
            reference=check(),
            fifo=check(policy="pass"),
            rr=check(policy="pass", rr=True),
            swapped=check(swap=True),
            single=check(sockets=1, layout="same"),
            triple=check(sockets=3),
            faults=check(faults=True),
            expires=check(expire=True),
            scale25=check(n=25, matched=True),
            scale50=check(matched=True),
            scale100=check(n=100, matched=True),
            per25=check(n=25),
            per100=check(n=100),
            onecell=check(cells=1),
            uneven=check(uneven=True),
            mobile=check(speed=3),
            access=check(bands=6, mbps=100),
            core=check(mbps=6),
            combined=check(bands=6, mbps=6),
            distributed=check(shape="distributed"),
            few=check(shape="distributed", count=5),
            sustained=check(shape="sustained"),
            intermittent=check(shape="intermittent"),
            **{case: check(case=case) for case in ("attack", "control", "flash", "normal", "busy")},
        )
    if mode == "scores":
        return {
            f"{case}-{mode}": profile(7, seconds or 20, case=case, policy=mode)
            for case in ("mixed", "attack", "control", "flash")
            for mode in ("adaptive", "frozen", "aware")
        }
    if mode == "identity":
        # Activate meters before the epoch ends. One request lands after authorisation expires.
        return {
            name: profile(seconds=seconds or 12, shape="sustained", expire=name == "late_binding")
            for name in ("unknown_flow", "late_binding", "all_known")
        }
    if mode == "radio":
        # Passive diagnostic. Keep identical authority for the edge controller.
        return {
            name: profile(seconds=seconds or 15, **config)
            for name, config in (
                ("radio_only", dict(bands=6, mbps=100)),
                ("combined", dict(bands=18, mbps=6)),
                ("edge", dict(mbps=6)),
                ("ordinary", dict(case="normal")),
                ("handover", dict(handover=True)),
                ("handover_normal", dict(handover=True, case="normal")),
            )
        }
    if mode == "extensions":

        def ext(**kwargs):
            return profile(seconds=seconds or 15, **kwargs)

        tcp = {
            f"{purpose}-{discipline}": ext(
                case="normal", mbps=6, policy="pass", rr=discipline == "rr", batch=purpose
            )
            for purpose in ("requested", "redundant")
            for discipline in ("fifo", "rr")
        }
        return dict(
            **tcp,
            pose_normal=ext(case="normal", pose=True),
            pose_mixed=ext(pose=True),
            moderate_radio=ext(bands=18, mbps=6),
            fast_edge=ext(mbps=100),
        )
    if mode == "handover":
        return {"handover": profile(seconds=seconds or 15, handover=True)}
    return {"reference": profile(seconds=seconds or 12)}


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(job, extension=None):
    root, name, p, src, models = job
    folder = root / name
    folder.mkdir()
    print("Starting", name, flush=True)
    ports, files, truth = (extension.prepare if extension else prepare)(folder, p)
    seed, seconds = p["seed"], p["seconds"]
    rng = stream(seed, "delay-v3")
    delays = [rng.choice([5, 20, 50, 100]) for _ in range(seconds - 1)]
    faults = {}
    if p["faults"]:
        delays[0] = 1300
        delays[6] = 1700
        faults = {
            str(i): kind
            for i, kind in zip((3, 4, 5, 6), ("duplicate", "missing", "reordered", "stale"))
        }
    if name == "late_binding":
        delays[4] = 100
    (folder / "delays.txt").write_text("".join(f"{d}\n" for d in delays))
    known_limit = 1 if name == "unknown_flow" else 8
    cfg = dict(
        version=3,
        widths=[min(known_limit, len(v)) for v in ports],
        budget_bps=min(8000000, p["mbps"] * 800000),
        stratum=p["stratum"],
        faults=faults,
    )
    if extension:
        extension.configure(p, cfg, delays)
        (folder / "delays.txt").write_text("".join(f"{d}\n" for d in delays))
    write(folder / "contract.json", cfg)
    if p["policy"] in ("frozen", "aware"):
        shutil.copyfile(models[p["policy"]], folder / "score.json")
    end = 5.05 if name == "late_binding" else (5 if p["expire"] else seconds + 3)
    end = p.get("binding_end", end)
    options = [
        "-u",
        "Cmdenv",
        "-c",
        "Phase4B",
        "-r",
        "0",
        "-f",
        "phase4b.ini",
        f"--seed-set={seed}",
        f"--sim-time-limit={seconds + 2}s",
        f"--*.audit.controlSeconds={seconds}",
        f"--*.audit.bindingUntil={end}s",
        f"--*.audit.maxKnownFlows={known_limit}",
        "--*.audit.ruleTtl=1500ms",
        f"--*.ue[*].app[0].probeSeconds={seconds}",
        f"--*.numUe={p['n']}",
        f"--*.numCells={p['cells']}",
        f"--*.targetRate={p['mbps']}Mbps",
        f"--*.walkSpeed={p['speed']}mps",
        f"--*.carrierAggregation.componentCarrier[0].numBands={p['bands']}",
        *upload_options(files),
    ]
    for ue, row in enumerate(ports):
        options.append(f'--*.ue[{ue}].app[0].sessionPorts="' + " ".join(map(str, row)) + '"')
    if src["record_radio"]:
        options += [
            "--**.avgServedBlocksUl:vector.vector-recording=true",
            "--**.servingCell:vector.vector-recording=true",
        ]
    if p["rr"]:
        options.append('--*.router.ppp[1].queue.typename="SourceRoundRobin"')
    if p["uneven"]:
        options.append("--*.ue[0..14].nrServingNodeId=1")
    if p["handover"]:
        options[3] = "Phase4BMobile"
    if extension:
        options.extend(extension.options(p))
    meta = dict(
        version=3,
        run_id=root.name + "/" + name,
        profile=p,
        split=extension.split(p) if hasattr(extension, "split") else "development",
        epoch=1,
        known_limit=known_limit,
        until_s=end,
        delay_ms=delays,
        ttl_ms=1500,
        burst_bytes=3200,
        window_s=1,
        drain_s=2,
        options=options,
        inputs_sha256=truth,
        contract_sha256=sha(folder / "contract.json"),
        ports=ports,
        uploads=files,
        status="running",
        **src,
    )
    write(folder / "manifest.json", meta)
    start = time.monotonic()
    try:
        run_simulator(
            folder,
            p["policy"],
            src["image_id"],
            options,
            extension.controller if extension else "live4b",
        )
        meta["status"] = "simulated"
    except BaseException:
        meta["status"] = "failed"
        raise
    finally:
        meta["runtime_wall_s"] = time.monotonic() - start
        write(folder / "manifest.json", meta)
    print("Finished", name, round(meta["runtime_wall_s"], 1), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=2)
    parser.add_argument("--seconds", type=int, choices=(12, 15, 20, 30, 60))
    parser.add_argument("--image", default="5g-enabled-ibn-simulation:phase4b")
    parser.add_argument("--simulate-only", action="store_true")
    group = parser.add_mutually_exclusive_group()
    for mode in ("pilot", "checks", "scores", "handover", "extensions", "radio", "identity"):
        group.add_argument("--" + mode, dest="mode", action="store_const", const=mode)
    group.add_argument("--analyze", type=Path)
    group.add_argument("--replay", nargs=2, type=Path, metavar=("PHASE3B", "PHASE4"))
    parser.add_argument("--models", nargs=2, type=Path, metavar=("PHASE4", "REPLAY"))
    args = parser.parse_args()
    if args.replay:
        subprocess.run(
            invoke("replay4b", *(p.resolve() for p in args.replay)), cwd=CODE, check=True
        )
        return
    if args.analyze:
        if args.simulate_only:
            parser.error("Analysis cannot be skipped in analyze mode")
        root = args.analyze.resolve()
        recorded = json.loads((root / "plan.json").read_text())
        # Allow earlier v3 manifests that predate the optional pose and batch profiles.
        arms = {k: dict({"pose": False, "batch": None}, **p) for k, p in recorded["arms"].items()}
        if arms != plan_for(recorded["mode"], recorded["seconds"]):
            parser.error("Unregistered or modified experiment plan")
    else:
        mode = args.mode or "smoke"
        plan = plan_for(mode, args.seconds)
        models = {}
        if mode == "scores":
            if not args.models:
                parser.error("Provide --models PHASE4 REPLAY")
            models = dict(
                frozen=args.models[0] / "analysis/risk.json", aware=args.models[1] / "action.json"
            )
            if json.loads(models["aware"].read_text())["training"] != [0, 1, 2]:
                parser.error("Seed 7 must be outside model fitting")
        src = sources(args.image)
        src["record_radio"] = mode == "radio"
        for path in [*sorted((ROOT / "phase4b").glob("*.py")), ROOT / "phase2/__main__.py"]:
            src["source_sha256"][str(path.relative_to(ROOT))] = sha(path)
        src["controller_files"] = {
            n: sha(CODE / "ibn" / n) for n in ("live4b.py", "risk.py", "live.py")
        }
        src["models"] = {k: sha(v) for k, v in models.items()}
        (ROOT / "results").mkdir(exist_ok=True)
        root = Path(tempfile.mkdtemp(dir=ROOT / "results", prefix="Phase4B-" + mode + "-"))
        print(root, flush=True)
        write(
            root / "plan.json",
            dict(version=3, mode=mode, seconds=args.seconds, arms=plan, source=src),
        )
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(run, [(root, k, v, src, models) for k, v in plan.items()]))
    if not args.simulate_only:
        subprocess.run(
            invoke("phase4b", root, "--jobs", str(min(args.jobs, 4))), cwd=CODE, check=True
        )


if __name__ == "__main__":
    main()
