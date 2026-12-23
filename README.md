# Attack mitigation using RL in 5G-enabled IBN

Can a controller reduce overload while protecting legitimate users, including busy users and devices sending a mix of genuine and harmful traffic?

**[Phase 6C.1 · One decision under congestion](phase6c1/README.md)** compared five UDP budgets across 160 paired simulation runs. With harmful demand present, only one of 16 eligible groups had a change that improved timely genuine delivery by at least one percentage point and passed all four safeguards. Both simple rules selected the original 80% budget on every eligible held-out group. **Keep Phase 5.** [All comparisons](phase6c1/evidence/comparison.svg) · [Reward check](phase6c1/evidence/reward.csv) · [Reproduce](phase6c1/README.md#reproduce)

**[Phase 6B.4 · Network diagnosis and service-aware learning](phase6b4/README.md)** traced interactive requests in both directions and tested complete UDP updates as a learning signal. In 132 runs, none of the three service models met all five requirements. **Phase 5 remains the fallback.** One model removed limits whenever given a choice. See the [comparison chart](phase6b4/evidence/validation.svg), [diagnostic results](phase6b4/evidence/diagnostics.csv) and [reproduction steps](phase6b4/README.md#reproduce).

**[Phase 6B.3 · More choices under congestion](phase6b3/README.md)** increased the share of scored training steps with distinct actions from 28.2% to 75.2%. All three models reduced ordinary delivery on actively compromised devices relative to Phase 5. **Keep Phase 5 as the fallback.** Even the matched normal controls missed the 95% reply target. See the [192-run design](phase6b3/protocol.md), [training curves](phase6b3/evidence/learning.svg), [validation results](phase6b3/evidence/validation.csv) and [reproduction steps](phase6b3/README.md#reproduce).

**[Phase 6B · Live RL training and validation](phase6b/README.md)** trained Dueling Double DQN three times in Simu5G. None of six checkpoints preserved both genuine-service measures while keeping harmful delivery at or below Phase 5. The rule remains the fallback. See the [validation results](phase6b/evidence/validation.csv), [training curves](phase6b/evidence/learning.svg) and [141-run protocol](phase6b/protocol.md).

**[Phase 6A · Live environment for RL](phase6a/README.md)** connects a Python policy to Simu5G. In 24 development runs, 152 of 482 decision points had both distinct choices and a usable score. The rule baseline beat safe random choice on score in three of four matched pairs. [Timing](phase6a/evidence/clock.csv) and [genuine-service checks](phase6a/evidence/paired.csv) motivated the Phase 6B checks.

**[Phase 5 · Intent and safety](phase5/README.md)** runs three service priorities through an enforced safety check. Both normal controls missed the deadline target. See the [CPOMDP and worked decision](phase5/README.md#cpomdp-for-the-learning-stage), [operator example](phase5/example.json) and [verified comparisons](phase5/evidence/paired.csv). This deterministic controller is the reference for learned policies.

**[Phase 4C · Capacity calibration](phase4c/README.md)** compares 10, 20 and 100 Mbps server links with fixed and scaled genuine demand. Follow the [build and pilot commands](phase4c/README.md#reproduce) to run both stages.

**[Phase 4B · When should a restriction end?](phase4b/README.md)** We replayed the same simulation up to a decision and compared keeping the current limits with releasing them. Keeping limits reduced queue pressure, but ordinary traffic from compromised devices suffered. The [81-run development study](phase4b/evidence/runs.csv) also checks source-port reuse, handovers, delayed commands, interactive service, scheduling and model shortcuts.

**[Phase 4 · Predict overload one second ahead](phase4/README.md)** uses three seconds of router observations to estimate each device’s risk of exceeding its fair share during congestion. The pilot compares predictions with actual overload and separately checks what happens when a genuine crowd looks identical to an attack. The score triggers no restrictions.

[Phase 3B · Same flow vs separate flows](phase3b/README.md) asks whether a device can keep its ordinary service while sending harmful traffic. We compare no limit, one shared device limit and individual flow limits inside that same device budget. These are rule-based baselines.

| Goal | Where to start |
|---|---|
| Understand the keep/release trade-off or reproduce Phase 4B | [Findings](phase4b/README.md) · [Commands](phase4b/README.md#reproduce) · [Paired results](phase4b/evidence/pairs.csv) |
| Reproduce the 64-run risk pilot and see its limitations | [Phase 4 results](phase4/README.md#what-the-pilot-found) and [commands](phase4/README.md#reproduce) |
| Compare both layouts and see what happens to a compromised UE | [Phase 3B guide](phase3b/README.md) |
| Revisit the original one-flow mitigation pilot | [Phase 3 guide](phase3/README.md) |
| Run a short mixed workload | [Quick start](#quick-start) |
| Compare TCP uploads and UDP application behaviour | [Phase 2B](phase2/README.md#phase-2b) |
| Understand the results and reviewer concerns | [Phase 2 guide](phase2/README.md) |
| Check the original two-cell network | [Phase 1](#phase-1) |
| Run the older single-cell examples | [Legacy scenarios](#legacy-scenarios) |

## Quick start

With the sibling Python checkout and [pinned environment](phase4/README.md#reproduce), run five matched 19-second smoke episodes and replay them.

```bash
./simulate build Phase6B4
./simulate phase6c1 --jobs 2
```

See the [budget study](phase6c1/README.md#reproduce) for the 160-run pilot and the [training guide](phase6b4/README.md#reproduce) for the earlier 132-run pilot or an incremental build with local Phase 6A dependencies. The launcher checks simulator source hashes. For earlier compatible experiments, pass `--image 5g-enabled-ibn-simulation:phase6b4` to use the current build. The additional path and message logs are opt-in.

Keep the two checkouts side by side. This repository runs the network and generates traffic. `5G-enabled-IBN_code` verifies the raw runs and builds the analysis tables. If the code checkout is elsewhere, set `IBN_CODE_DIR` to its absolute path. The launcher uses its `.venv` when available, otherwise the current Python interpreter.

Use Linux x86-64 with Git, Python 3.10+ and [Docker Engine](https://docs.docker.com/engine/install/). Run commands from the repository root. The first build needs internet access. Rebuild after changing simulator sources or configuration.

For Phase 4, follow the [pinned Python setup and pilot commands](phase4/README.md#reproduce).

For a short Phase 3B comparison, run the six combinations of layout and policy on the same 15-second mixed workload. Open `analysis/overview.csv` in the printed experiment directory. A blank metric means there was no eligible traffic or window.

```bash
./simulate build Phase3B
./simulate phase3b --jobs 2
```

[Reproduce the full 54-run pilot](phase3b/README.md#reproduce-the-pilot) or see [how traffic is generated](phase2/README.md).

### Original Phase 3 comparison

Run the 30-second mixed workload with PASS and the original adaptive controller. Read `analysis/paired.csv` for the changes in service.

```bash
./simulate build Phase3
./simulate phase3 --jobs 2
```

### Phase 2 without mitigation

```bash
./simulate build Phase2
./simulate phase2 --seed 7 --seconds 16
```

Look for `Verified analysis` in the terminal. Open the printed directory and read `totals.csv` for packet counts and `7-mixed/services.csv` for one-second measurements. Each invocation creates a new experiment under `results/`.

To generate data independently, add `--simulate-only`. Without the code checkout the simulator also stops after export. To analyze saved runs later, use `./simulate phase2 --analyze results/Phase2-XXXXXXXX` with your experiment folder. See the [handoff between repositories](phase2/README.md#two-repositories).

For the full comparison, run the 12 development simulations. This takes longer and uses several GB. Reduce `--jobs` to run fewer simulations concurrently.

```bash
./simulate phase2 --pilot --jobs 4
```

Read `analysis/paired.csv` for each seed, `summary.csv` for averages and `leakage.csv` for shortcut checks. [How to interpret the pilot](phase2/README.md#pilot-results)

## Phase 2B · TCP files and matched UDP traffic

Use the same `./simulate build Phase2` image. Run a quick flash crowd or the complete 18-run pilot (3 seeds × 6 conditions, 150 seconds plus drain).

```bash
./simulate phase2b --scenario flash --seed 7 --seconds 15
./simulate phase2b --pilot --jobs 4
```

Start with `analysis/applications.csv`. The pilot also checks whether the genuine feedback-off control and the overload run have identical observable behaviour in `controls.csv`. See [how to read the results](phase2/README.md#phase-2b).

## Phase 1

The connectivity checkpoint is commit `0b55edd` on branch `phase1`. Phase 1 uses ordinary UDP traffic. Build its image separately.

```bash
./simulate build
./simulate cli Phase1 --limit 5s --seed 0
```

Expect 2,060 target and 270 background arrivals. Each of the 50 devices sends traffic to both services.

```text
25 UEs ~~ gnb[0] ─┐                    ┌─ ppp[1] → target
                  ├─ UPF → router ─────┤
25 UEs ~~ gnb[1] ─┘                    └─ ppp[2] → background
```

<details>
<summary>Phase 1 recording profiles, GUI and measurement definitions</summary>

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

</details>


<details>
<summary>Reproduce the three 300-second connectivity runs</summary>

### Phase 1 reference results

Rebuild after switching revisions. To reproduce the 300-second evaluation runs, use the default one-second windows.

```bash
./simulate build
for seed in 0 1 2; do
  ./simulate cli Phase1 --profile evaluation --seed "$seed"
done
```

| Seed | UDP packets sent | Target received | Background received | Target offered Mbps | Background offered Mbps |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 151,119 | 135,752 | 15,004 | 2.1788 | 0.2002 |
| 1 | 151,545 | 136,214 | 15,154 | 2.1822 | 0.2017 |
| 2 | 151,553 | 136,231 | 14,740 | 2.1901 | 0.1972 |

These values come from saved Phase 1 scalar files. Sent counts combine both services. For each service, sum the source applications' `packetSent:sum(packetBytes)`, multiply by eight and divide by 300,000,000 to get offered payload Mbps. All 100 flows delivered packets in each run. Recorder totals matched the combined sink counts, and both server-facing router queues recorded zero overflow. These checks establish connectivity under this load. They leave end-to-end loss and mitigation effectiveness open.

For a quick cross-check, the five-second seed 0 runs recorded 2,060 target and 270 background arrivals in each of the three profiles.

</details>

## Legacy scenarios

`Normal` has five users. `DDoSAttack` adds three simulated attackers. Both use a single cell and the default image from `./simulate build`.

```bash
./simulate cli Normal --limit 5s
./simulate cli DDoSAttack --limit 5s
```

The full DDoS scenario lasts 1,500 simulated seconds and traffic stops at 295 seconds.


<details>
<summary>Watch in Qtenv</summary>

### Watch the simulation in Qtenv

Open a terminal in a local X11 or XWayland desktop session with `xauth` installed. On Ubuntu, install it with `sudo apt install xauth`.

```bash
./simulate gui DDoSAttack
```

In Qtenv, use **F4** to step through one event, **F5** to run with animation, and **F8** to pause. Use `./simulate gui Normal` to watch the regular traffic scenario. The optional Python collector is specific to the two single-cell baselines.

</details>


<details>
<summary>Optional legacy Python collector</summary>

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

</details>


<details>
<summary>Pinned dependencies and simulator configuration</summary>

## Reproduce the configuration

| Component | Pinned source |
| --- | --- |
| OMNeT++ | [6.3.0 core release](https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.3.0), verified by SHA-256 in the build |
| INET | [4.5.4](https://github.com/inet-framework/inet/tree/0a1d4097331b6731639fd07dd742bd560470c720) |
| Simu5G | [1.4.5](https://github.com/Unipisa/Simu5G/tree/894b6978cba3c9a4fae28e2b0ee01282a2e469d1) |

[omnetpp.ini](simulations/omnetpp.ini) selects the network and sets the traffic, mobility, and seed. The launcher uses run 0. The [NED files](simulations/networks) define the nodes and links. [SocketStreamer](src/SocketStreamer.cc) implements the original telemetry wire format. The simulator sources and experiment settings match the working 6.3.0 setup.

</details>
