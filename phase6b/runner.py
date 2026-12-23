"""One directory per experiment, an immutable manifest per run and resumable batches."""

import json
import tempfile
import fcntl
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from phase3.__main__ import ROOT, CODE
from phase3b.__main__ import sources
from phase4b.__main__ import write, sha, run
from .design import Study, plan, RULE


def source(image, modules):
    src = sources(image)
    src["record_radio"] = False
    for pkg in ("phase4b", "phase4c", "phase5", "phase6a", "phase6b"):
        for file in (ROOT / pkg).glob("*.py"):
            if pkg != "phase6b" or file.name in ("__init__.py", "design.py", "runner.py"):
                src["source_sha256"][str(file.relative_to(ROOT))] = sha(file)
    src["controller_files"] = {m + ".py": sha(CODE / "ibn" / (m + ".py")) for m in modules}
    return src


def locked(root):
    lock = (root / "study.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return lock


def create(image, pilot):
    src = source(image, Study.modules)
    (ROOT / "results").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="phase6b-", dir=ROOT / "results"))
    arms = plan(pilot)
    write(
        root / "design.json",
        dict(stage="phase6b", pilot=pilot, arms=arms, protocol=RULE, source=src),
    )
    print(root, flush=True)
    return root


def read_design(root):
    spec = json.loads((root / "design.json").read_text())
    if (
        spec["stage"] != "phase6b"
        or spec["protocol"] != RULE
        or spec["arms"] != plan(spec["pilot"])
    ):
        raise ValueError("Design changed")
    return spec


def batch(root, spec, names, jobs, study=Study):
    def execute(name):
        folder = root / name
        arm = spec["arms"][name]
        meta = folder / "manifest.json"
        if meta.exists():
            info = json.loads(meta.read_text())
            if info["profile"] != arm or any(info[k] != v for k, v in spec["source"].items()):
                raise ValueError("Run from another plan")
            if info["status"] == "simulated":
                return
        for item in (folder, root / (".ipc-" + name)):
            if item.exists():
                archive = Path(tempfile.mkdtemp(dir=root, prefix="interrupted-"))
                item.rename(archive / item.name)
        run((root, name, arm, spec["source"], {}), study)

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(execute, names))


def diagnostics(root, jobs):
    spec = read_design(root)
    batch(
        root,
        spec,
        [name for name in spec["arms"] if name.startswith("d-") or name == "smoke"],
        jobs,
    )
