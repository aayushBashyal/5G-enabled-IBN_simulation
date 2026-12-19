# 5G-enabled IBN simulation

An OMNeT++ simulation of a single 5G cell with a gNB, UPF, and UDP server. The `Normal` scenario has five legitimate UEs. The `DDoSAttack` scenario adds three simulated attacker UEs. The repository contains the network model, experiment settings, and telemetry bridge.

## Build and run

Use a Linux x86-64 machine with Docker and Internet access for the first build. For Qtenv, use a local X11 or XWayland session with `xauth`. No host OMNeT++ installation is required.

```bash
./simulate build
./simulate cli Normal --limit 5s
./simulate gui DDoSAttack
```

The first build downloads and compiles the dependencies. Each launch writes OMNeT++ scalar and vector results under a new folder in `results/`. Omit `--limit` to use the configured 1,500 simulated seconds. The traffic apps are configured to stop at 295 simulated seconds. In Qtenv, use **F4** to step, **F5** to animate, and **F8** to pause.

## Collect data with the existing Python project

The simulator sends one JSON summary per node per telemetry tick. The effective interval is **one simulated second**, as set in the [NED network](simulations/networks/AttackNetwork.ned). It sends the fields `node`, `time`, `pkt_rate`, `pkt_delta`, `pkt_size`, and `is_attacker`, then sends `SIM_END` on normal finish.

Start the existing Python project's collector in one terminal, from its `RL/python` directory:

```bash
../../.venv/bin/python -u data_collector.py \
  --output results/training_data_new.csv --duration 600
```

From this repository, start the run in another terminal:

```bash
./simulate cli DDoSAttack --telemetry
```

`--telemetry` uses Linux host networking so the existing collector receives datagrams on `127.0.0.1:9999`. Run the collector by itself on that port while collecting a dataset. The simulator's existing feedback socket also reserves UDP port 9998. The collector generates the 13-column training CSV in the Python project. A simulation run by itself produces OMNeT++ result files.

The new CSV uses the existing collector's schema. Keep it separate from the old dataset until you verify the row counts and traffic timeline. The existing trainer splits by simulation time at 900 and 1,200 seconds. Its validation and test ranges are mostly idle for the current traffic schedule, so revise the split before using the new CSV for training.

## Reproduce the configuration

| Component | Pinned source |
| --- | --- |
| OMNeT++ | [6.3.0 core release](https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.3.0), verified by SHA-256 in the build |
| INET | [4.5.4](https://github.com/inet-framework/inet/tree/0a1d4097331b6731639fd07dd742bd560470c720) |
| Simu5G | [1.4.5](https://github.com/Unipisa/Simu5G/tree/894b6978cba3c9a4fae28e2b0ee01282a2e469d1) |

[omnetpp.ini](simulations/omnetpp.ini) selects the network and sets the traffic, mobility, and seed. The launcher uses run 0. The [NED files](simulations/networks) define the nodes and links. [SocketStreamer](src/SocketStreamer.cc) implements the original telemetry wire format. The simulator sources and experiment settings match the working 6.3.0 setup.
