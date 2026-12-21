# 5G-enabled IBN simulation

Run a two-cell 5G network with 50 UEs in OMNeT++ and Simu5G. The `Phase1` scenario checks connectivity and measures delivery to two services. The original single-cell baselines are `Normal` (five UEs) and `DDoSAttack` (five UEs plus three simulated attackers).

## Run on a new computer

These steps are for Linux x86-64. The Docker build downloads and compiles OMNeT++ 6.3.0, INET 4.5.4, and Simu5G 1.4.5 inside the image. The first build needs Internet access and takes several minutes. You can reuse the image for later runs.

1. Install [Docker Engine for your Linux distribution](https://docs.docker.com/engine/install/) and check that it works with `docker run --rm hello-world`. If Docker reports a permission error, follow its [Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/).
2. Copy the project folder to the new computer, or clone it if you have a Git remote. You can skip the generated `results/` directory when transferring the folder.
3. Open a terminal in the project folder. Build the image and run a five-second check of the `Normal` scenario:

```bash
./simulate build
./simulate cli Normal --limit 5s
```

Each launch creates a new directory under `results/` for OMNeT++ scalar and vector outputs. To run the full DDoS scenario in the terminal, use `./simulate cli DDoSAttack`. The configured run lasts 1,500 simulated seconds, and the traffic apps stop at 295 simulated seconds.

### Watch the simulation in Qtenv

Open a terminal in a local X11 or XWayland desktop session with `xauth` installed. On Ubuntu, install it with `sudo apt install xauth`.

```bash
./simulate gui DDoSAttack
```

In Qtenv, use **F4** to step through one event, **F5** to run with animation, and **F8** to pause. Use `./simulate gui Normal` to watch the regular traffic scenario. The Python collector is only needed when you want to export training data.

## Phase 1 · 50 UE connectivity

Run `./simulate build` after changing the simulation sources or INI settings. For a quick check, run the first command below. Use the second to explore the same network in Qtenv.

```bash
./simulate cli Phase1 --limit 5s
./simulate gui Phase1
```

The default run lasts 300 simulated seconds. Each gNB serves 25 UEs. Even UE indices attach to gNB 0 and odd indices to gNB 1. Every UE sends ordinary UDP traffic to **both** services on port 5000. All 50 devices use the same UE type. Attack schedules, device roles and mitigation belong to later experiments.

```text
25 UEs ~~ gnb[0] ─┐                    ┌─ ppp[1] → target
                  ├─ UPF → router ─────┤
25 UEs ~~ gnb[1] ─┘                    └─ ppp[2] → background
```

In Qtenv, open `router → ppp[1] → queue` for the target queue, then inspect `target → app[0]` and `background → app[0]` for received packets. Radio links are wireless. Use a short debug run for packet inspection.

| Profile | Recorded time series |
| --- | --- |
| `evaluation` (default) | Per-flow windows, native server app vectors, router queues and the UPF external queue |
| `training` | Per-flow windows only |
| `debug` | Per-flow windows and all enabled native vectors across the protocol stack |

```bash
./simulate cli Phase1 --profile training --interval 500ms --seed 7 --limit 5s
./simulate cli Phase1 --profile debug --seed 7 --limit 5s
```

The profile controls recording. All profiles retain native end-of-run scalars and write to a unique results directory. Phase 1 runs with Docker networking disabled. The training profile produces OMNeT++ measurements for later processing. The original UDP telemetry bridge is available only in the two baseline scenarios.

### Reading and reproducing a run

Open the printed results directory. The `.sca` file contains the effective configuration, seed, node parameters and per-flow `delivered` counts. Compare their sums for each service with the corresponding sink's `packetReceived:count`. For a completed five-second seed 0 check, expect 100 UE/service flows with deliveries and traffic through both gNBs. The `.vci` file indexes the `.vec` time series.

[FlowRecorder](src/FlowRecorder.cc) listens to application send and receive signals. Each UDP source port identifies one UE/service pair. For example, `ue[0].target.receivedBytes` counts payload bytes arriving at the target from UE 0. Per-flow vectors contain sent and received packets and bytes, mean one-way delay in seconds and mean absolute change between consecutive received packet delays in arrival order. The previous delay carries across windows. Delay and variation samples are omitted when there is no observation or pair.

The default interval is 1 s. Samples are timestamped at the end of each window, including a shorter final window. Divide received bytes times eight by the actual window duration for payload goodput in bit/s. Sends and arrivals are counted separately. A packet can cross a window boundary or still be in transit at shutdown, so subtracting counts does not establish packet loss. Use the router queue overflow statistics to identify local drops.

[phase1.ini](simulations/phase1.ini) sets the pilot parameters. The core runs at 10 Gbps. Each server link starts at 10 Mbps with its own 50-packet drop-tail queue. The target application sends 400–800 B at exponentially distributed intervals averaging 110 ms. Background traffic uses 300–700 B and a 1 s mean interval. Both start between 0.1 and 1 s. The two paths share the radio and core.

UEs start at seeded positions around grid points. Set `*.walkSpeed` above zero (e.g. `1mps`) for circular movement with a 12 m radius and fixed serving cells. The [network](simulations/networks/Phase1Network.ned) defines the layout. Repeat with the same source revision, profile, seed (default 0), interval and limit to reproduce the run.

## Baselines · collect data with the existing Python project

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
