"""Export packet roles alongside the raw simulator trace for standalone analysis."""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from .workload import UES, flow_packets, schedule, split, uploads


def export_run(directory):
    manifest = (directory / "manifest.json").read_bytes()
    meta = json.loads(manifest)
    if meta["status"] != "simulated" or meta["split"] != split(meta["seed"]):
        raise ValueError(f"Incomplete run or incorrect seed split in {directory}")
    seconds = meta["seconds"]
    raw = (directory / "traffic_schedule.json").read_bytes()
    events = schedule(meta["seed"], seconds, meta["scenario"])
    if events != json.loads(raw):
        raise ValueError(f"Schedule mismatch in {directory}")
    files = uploads(meta["seed"], seconds) if meta["config"].startswith("Phase2B") else []
    if files != meta.get("uploads", []):
        raise ValueError(f"TCP plan mismatch in {directory}")
    contract = dict(schema_version=2 if "layout" in meta else 1, manifest_sha256=hashlib.sha256(manifest).hexdigest(),
                    schedule_sha256=hashlib.sha256(raw).hexdigest())
    path = directory / "exchange.json"
    if path.exists():
        saved = json.loads(path.read_text())
        if not all(saved.get(k) == v for k, v in contract.items()):
            raise ValueError(f"Export does not match raw run {directory}")
        return

    # One role per planned send, including any frames later suppressed locally.
    roles = {}
    for port in range(10000, 10000 + 2 * UES):
        candidates = flow_packets(meta["seed"], seconds, port, events)
        roles[str(port)] = "".join(role[0] for _, _, role in candidates)
    with tempfile.NamedTemporaryFile("w", dir=directory, delete=False) as pending:
        json.dump(dict(contract, roles=roles), pending)
    Path(pending.name).replace(path)


def export_experiment(root):
    paths = sorted(root.glob("*/manifest.json"))
    if not paths:
        raise ValueError(f"No run manifests under {root}")
    for path in paths:
        export_run(path.parent)
    print(f"Exported {len(paths)} runs in {root}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    export_experiment(parser.parse_args().experiment)
