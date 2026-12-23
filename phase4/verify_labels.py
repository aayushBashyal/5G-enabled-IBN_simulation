"""Independent PASS-only check of one-second risk targets from the simulator packet ledger."""

import argparse
import csv
from itertools import groupby
from pathlib import Path

from .__main__ import pilot


def rows(path):
    with path.open() as f:
        yield from csv.DictReader(f)


def above_share(demands, ue):
    # If satisfying everyone up to this UE's demand would break the budget,
    # this UE lies above the water level. No allocation or trained model needed.
    return sum(min(v, demands[ue]) for v in demands) > 8_000_000


def verify(output):
    count = 0
    arms = {(a["group"], a["layout"], str(a["seed"]), a["scenario"]) for a in pilot()["arms"]}
    for split in ("train", "validation", "pilot_holdout"):
        files = [rows(output/split/(name+".csv")) for name in ("keys", "observations", "outcomes")]
        for key, block in groupby(zip(*files, strict=True),
                                  lambda r: tuple(r[0][k] for k in ("group", "layout", "seed", "scenario"))):
            group, layout, seed, case = key
            if group != split or key not in arms:
                raise ValueError(f"Unexpected arm {key}")
            arms.remove(key)
            run = Path(layout)/"pass"/f"{seed}-{case}"
            bps = [[0]*50 for _ in range(30)]
            for packet in rows(output.parent/run/"packets.csv"):
                # Even logical ports are target UDP. Every PASS ingress joins its queue.
                port, queued = int(packet["port"]), int(packet["queued_ns"])
                if port % 2 or queued < 0:
                    continue
                sec = queued//10**9
                if sec < 30:
                    bps[sec][(port-10000)//2] += int(packet["bytes"])*8
            pressure = {int(r["second"]): int(r["service_queue_drops"]) > 0 or
                        float(r["mean_queue_packets"]) >= 25
                        for r in rows(output/"audit"/run/"services.csv") if r["service"] == "target"}
            expected = {(tick, ue) for tick in range(3, 30) for ue in range(50)}
            for k, obs, truth in block:
                tick, ue = int(k["decision_s"]), int(k["ue"])
                if (tick, ue) not in expected:
                    raise ValueError(f"Unexpected row {k}")
                expected.remove((tick, ue))
                if float(obs["ue_mbps"]) != bps[tick-1][ue]/1e6:
                    raise ValueError(f"Current demand mismatch {k}")
                if int(truth["overload_next"]) != int(pressure[tick] and above_share(bps[tick], ue)):
                    raise ValueError(f"Next window mismatch {k}")
                count += 1
            if expected:
                raise ValueError(f"Missing observations in {run}")
    if arms:
        raise ValueError("Missing experiment arms")
    print(f"Verified {count} observations and future labels against PASS packet and queue records")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    verify(parser.parse_args().analysis.resolve())
