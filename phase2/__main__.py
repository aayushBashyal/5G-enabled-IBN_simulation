"""Run one Phase 2 experiment family or a bounded development pilot."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .export import export_experiment, export_run
from .workload import PHASE2B_SCENARIOS, SCENARIOS, prepare, split, upload_options, uploads

ROOT = Path(__file__).resolve().parents[1]
WORK = "/workspace/RL_5G_AttackMitigation/simulations"
CONFIGS = {"training": "Phase2Training", "evaluation": "Phase2", "debug": "Phase2Debug"}


def capture(*command):
    return subprocess.check_output(command, cwd=ROOT, text=True).strip()


def provenance(image):
    image_id = capture("docker", "image", "inspect", "--format", "{{.Id}}", image)
    files = [p.relative_to(ROOT) for sub in ("src", "simulations")
             for p in sorted((ROOT / sub).rglob("*")) if p.suffix in (".cc", ".h", ".ned", ".ini", ".xml")
             and "results" not in p.parts]
    hashes = {str(p): hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in files}
    actual = capture("docker", "run", "--rm", "--network", "none", "-w", str(Path(WORK).parent),
                     "--entrypoint", "sha256sum", image_id, *files)
    if {path: digest for digest, path in (line.split() for line in actual.splitlines())} != hashes:
        raise SystemExit("Simulator sources differ from image. Rebuild before running.")
    for path in sorted((ROOT / "phase2").glob("*.py")):
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(image_id=image_id, revision=capture("git", "rev-parse", "HEAD"),
                source_sha256=hashes, python=platform.python_version())


def simulate(job):
    root, seed, scenario, args, source = job
    directory = root / f"{seed}-{scenario}"
    directory.mkdir()
    print("Starting", directory, flush=True)
    workload = prepare(directory, seed, args.seconds, scenario, args.phase2b)
    config = CONFIGS[args.profile]
    files = []
    ini = "phase2.ini"
    if args.phase2b:
        config = config.replace("Phase2", "Phase2B")
        ini = "phase2b.ini"
        files = uploads(seed, args.seconds)
    drain = 2
    options = ["-u", "Cmdenv", "-c", config, "-r", "0", "-f", ini,
               f"--seed-set={seed}", f"--sim-time-limit={args.seconds + drain}s", *upload_options(files)]
    manifest = dict(source, run_id=f"{root.name}/{directory.name}", seed=seed, split=split(seed),
                    scenario=scenario, seconds=args.seconds, drain_s=drain, window_s=1,
                    profile=args.profile, config=config, options=options, workload=workload, uploads=files,
                    streams="phase2.workload.stream v1", status="running")
    metadata = directory / "manifest.json"
    metadata.write_text(json.dumps(manifest, indent=2) + "\n")
    with (directory / "simulation.log").open("w") as log:
        result = subprocess.run(["docker", "run", "--rm", "--init", "--network", "none",
                                 "--user", f"{os.getuid()}:{os.getgid()}", "--env", "HOME=/tmp",
                                 "--mount", f"type=bind,src={directory},dst={WORK}/results",
                                 source["image_id"], *options], stdout=log, stderr=subprocess.STDOUT)
    manifest["status"] = "failed" if result.returncode else "simulated"
    metadata.write_text(json.dumps(manifest, indent=2) + "\n")
    if result.returncode:
        raise RuntimeError(f"Simulation failed. See {directory}/simulation.log")
    export_run(directory)
    print("Simulated", directory.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="5g-enabled-ibn-simulation:phase2")
    parser.add_argument("--phase2b", action="store_true", help="add TCP files and responsive UDP")
    parser.add_argument("--seconds", type=int, help="whole seconds of offered load")
    parser.add_argument("--profile", choices=CONFIGS, default="evaluation")
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--scenario", choices=[*PHASE2B_SCENARIOS, "all"], default="mixed")
    parser.add_argument("--pilot", action="store_true", help="seeds 0,1,2 x all scenarios")
    parser.add_argument("--simulate-only", action="store_true", help="export raw runs without starting analysis")
    parser.add_argument("--analyze", type=Path, help="reprocess an existing experiment directory")
    args = parser.parse_args()
    if args.analyze:
        root = args.analyze.resolve()
        export_experiment(root)
    else:
        available = PHASE2B_SCENARIOS if args.phase2b else SCENARIOS
        if args.scenario != "all" and args.scenario not in available:
            parser.error("Use ./simulate phase2b for flash and control")
        if args.seconds is None:
            args.seconds = 150 if args.phase2b else 300
        if args.seconds < 10 or not 0 <= args.seed < 1_000_000:
            parser.error("Use >= 10 seconds for a full history and seed 0..999999")
        if args.pilot and (args.seed or args.scenario != "mixed"):
            parser.error("--pilot fixes seeds and scenarios")
        source = provenance(args.image)
        (ROOT / "results").mkdir(exist_ok=True)
        prefix = "Phase2B-" if args.phase2b else "Phase2-"
        root = Path(tempfile.mkdtemp(prefix=prefix, dir=ROOT / "results"))
        print("Experiment:", root, flush=True)
        scenarios = available if args.pilot or args.scenario == "all" else [args.scenario]
        seeds = range(3) if args.pilot else [args.seed]
        jobs = [(root, seed, scenario, args, source) for seed in seeds for scenario in scenarios]
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(simulate, jobs))
    if args.simulate_only:
        return
    code = Path(os.environ.get("IBN_CODE_DIR", ROOT.parent / "5G-enabled-IBN_code")).expanduser().resolve()
    if not (code / "ibn" / "__main__.py").is_file():
        message = f"Export ready at {root}. Set IBN_CODE_DIR to the 5G-enabled-IBN_code checkout for analysis."
        if args.analyze:
            raise SystemExit(message)
        print(message)
        return
    python = code / ".venv" / "bin" / "python"
    subprocess.run([python if python.is_file() else sys.executable, "-m", "ibn", root],
                   cwd=code, check=True)


if __name__ == "__main__":
    main()
