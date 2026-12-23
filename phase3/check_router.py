"""Opt-in local Docker tests for release, invalid commands and lost control."""

import csv
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
from unittest.mock import patch

if __package__:
    from . import __main__ as launcher


def fixture(folder, case, ipc):
    """A scripted protocol peer, never a controller for research runs."""
    os.chdir(ipc)
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as server:
        server.bind("control.sock")
        server.listen(1)
        server.settimeout(120)
        (folder / "listening").touch()
        client, _ = server.accept()
        with client:
            client.settimeout(120)
            for tick in range(1, 30):
                observation = client.recv(8192).split()
                if observation[:2] != [b"O", str(tick).encode()]:
                    raise ValueError("Unexpected observation")
                if tick == 7 and case == "disconnect":
                    return
                caps = [0] * 50
                if tick in (5, 6):
                    caps[8] = 128000  # One fixed target UDP socket for this fixture.
                if tick == 7 and case == "reject":
                    caps[8] = 1  # Below the supported floor. Reject the whole batch.
                client.sendall(("C %d " % tick + " ".join(map(str, caps))).encode())
                ack = client.recv(512)
                if tick == 7 and case == "reject":
                    if ack:
                        raise ValueError("Unsafe command was acknowledged")
                    return
                if ack != f"A {tick} {tick*10**9+20000000}".encode():
                    raise ValueError("Wrong ACK")
            if client.recv(16) != b"E":
                raise ValueError("Missing termination")


def check(root, case, source):
    folder = root / case / "7-mixed"
    def peer(module, path, name, ipc):
        return [sys.executable, "-B", str(Path(__file__).resolve()), "fixture", path, name, ipc]

    with patch.object(launcher, "invoke", peer):
        try:
            launcher.run((root, case, 7, "mixed", 30, source))
        except RuntimeError:
            if case == "release":
                raise
    expected_failure = case != "release"
    meta = json.loads((folder / "manifest.json").read_text())
    if meta["status"] != ("failed" if expected_failure else "simulated"):
        raise ValueError("Fault incorrectly marked as valid")
    with (folder / "rules.csv").open() as stream:
        rules = list(csv.DictReader(stream))
    lifecycle = [(row["event"], int(row["time_ns"])) for row in rules if row["port"] == "10016"]
    stop = 7_520_000_000 if expected_failure else 7_020_000_000
    if lifecycle != [("installed", 5_020_000_000), ("superseded", 6_020_000_000),
                     ("installed", 6_020_000_000), ("expired" if expected_failure else "released", stop)]:
        raise ValueError(f"Bad rule lifetime: {lifecycle}")
    failures = [r["command"] for r in rules if r["event"] == "failed"]
    if failures != (["7"] if expected_failure else []):
        raise ValueError("Missing or unexpected controller failure")
    denied = later = 0
    with (folder / "ingress.csv").open() as stream:
        for row in csv.DictReader(stream):
            at = int(row["time_ns"])
            selected = row["port"] == "10016" and 5_020_000_000 <= at < stop
            if not selected and (int(row["denied"]) or int(row["rule_id"])):
                raise ValueError("Unrelated or stale restriction")
            denied += int(row["denied"])
            later += row["port"] == "10016" and at >= stop
    if not denied or not later:
        raise ValueError("Fixture did not exercise both restriction and restoration")
    print(f"Verified {case}: {denied} policed, {later} subsequent packets unrestricted", flush=True)


def main():
    source = launcher.provenance("5g-enabled-ibn-simulation:phase3")
    (launcher.ROOT / "results").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=launcher.ROOT / "results", prefix="router-fixtures-") as tmp:
        for case in ("release", "disconnect", "reject"):
            check(Path(tmp), case, source)


if __name__ == "__main__":
    if sys.argv[1:2] == ["fixture"]:
        fixture(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
    else:
        main()
