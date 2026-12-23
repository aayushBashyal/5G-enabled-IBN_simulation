"""Keep application demand independent of physical port numbers and placement."""

from phase2.workload import UES, stream


def sockets(seed):
    # Values are binding/routing keys, never features. The first port is the
    # ordinary application's receiver. Numeric order does not convey that role.
    values = stream(seed, "wire-ports-v1").sample(range(12000, 32000), 2 * UES)
    return [values[i:i+2] for i in range(0, len(values), 2)]


def alternate(layout, scenario, role):
    if layout not in ("same", "separate"):
        raise ValueError("Unknown socket layout")
    if scenario == "busy":
        return role == "busy"  # A genuine multi-socket check in both layouts.
    return layout == "separate" and (role == "attack" or
                                      (role == "busy" and scenario in ("flash", "control")))


def bindings(pairs):
    return [f"--*.ue[{ue}].app[0].{key}={port}"
            for ue, pair in enumerate(pairs)
            for key, port in zip(("wirePort", "alternatePort"), pair, strict=True)]
