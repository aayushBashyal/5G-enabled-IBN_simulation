# Phase 6B.4 · Where does service fail, and what should RL learn?

**Sajilo bhasa ma** — phone bata request gayo, server le reply pathayo, tara 200 ms bhitra farkena. Packet kata parkhiyo? Limit lagauda genuine user ko kaam pura bhayo? Naya experiment le yi dui kura chhuttai napchha.

[Protocol before collection](protocol.md) · [Training addendum](training.md) · [Schedule](design.py) · [Earlier pilot](../phase6b3/README.md) · [Reproduce](#reproduce)

## Decision · Keep Phase 5

**Tinai service models le Phase 5 bhanda badi harmful traffic pass gare.** All three also increased local queue pressure and reduced timely genuine service for the weakest tenth. No candidate cleared the five checks. The simulator retained the rule as the fallback. Nothing was deployed.

| Policy | Genuine on time ↑ | Ordinary on actively compromised UEs ↑ | Harmful delivery ↓ | Queue pressure ↓ | Weakest tenth ↑ |
|---|---:|---:|---:|---:|---:|
| **Phase 5** | **62.94%** | **36.22%** | **28.65%** | **41.30%** | **20.59%** |
| Prior 6B.3 fit 37 | 62.01% | 35.55% | 27.10% | 41.30% | 20.69% |
| Service 11 | 63.80% | 43.63% | 45.31% | 74.64% | 19.61% |
| Service 23 | 62.55% | 38.51% | 40.46% | 67.39% | 19.98% |
| Service 37 | 62.86% | 36.14% | 37.29% | 68.12% | 20.00% |

![Signed differences across all five service checks](evidence/validation.svg)

- **Service 11 always released.** It chose release in all 92 multi-choice decisions. The [actual command receipts](evidence/actions.csv) matched the release-after-warm-up baseline in all six comparisons. A 7.41 percentage-point improvement in ordinary service on compromised UEs came with 16.66 points more harmful delivery.
- **Effects varied by workload.** In the same-flow family (206), Service 11 increased ordinary delivery on compromised UEs from 20.30% to 31.23%, while harmful delivery rose from 24.83% to 38.75%. In family 205, ordinary service fell from 48.92% to 39.27%. See [per-run differences](evidence/paired.csv). One same-flow seed cannot establish a layout effect.
- **Privileged training also struggled.** Even the best of the three oracle fits on harmful delivery allowed 33.96%, versus 28.65% under Phase 5. This short pilot cannot establish that labels are useless. It shows that adding labels to training alone did not resolve the trade-off here.
- **The stress target still failed.** The matched normal validation controls averaged 89.94% of replies on time. Phase 5 under mixed traffic reached 81.90%. Each policy and the normal reference missed all 90 rolling windows in its group. Light controls in the separate diagnostics did meet the target under some conditions.

The [complete validation table](evidence/validation.csv) includes the release and oracle comparisons, TCP completions and starvation. Across the 132 runs, the audit reconciled 2,910 acknowledged commands and 152,100 interactive requests. Of these, 126,018 completed on time, 14,675 were late, 5,842 had a confirmed queue drop and 5,565 remained unresolved. These pooled counts verify accounting across different workloads. They are not the policy comparison.

## A · Diagnose service before blaming the controller

Every 18-second diagnostic condition runs twice, with 50 requests per second. The intent requires at least 95% of interactive replies within 200 ms in **each** rolling ten-second window. Each row pools 1,800 requests and 18 overlapping windows. The two network seeds are the independent units. No training uses these runs.

| Application demand | Target link | Replies on time | Failed windows | Edge meter commands |
|---|---:|---:|---:|---:|
| Light, with TCP | 10 Mbps | 88.83% | 17 / 18 | 0 |
| Same light demand | 20 Mbps | 97.33% | 0 / 18 | 0 |
| Light, TCP deferred | 10 Mbps | 99.00% | 0 / 18 | 0 |
| Busy, 8 Mbps ordinary target UDP | 10 Mbps | 89.50% | 18 / 18 | 5 |
| Same busy demand | 20 Mbps | 93.44% | 16 / 18 | 0 |
| Busy, TCP deferred | 10 Mbps | 95.61% | 7 / 18 | 0 |
| Busy, radio reduced from 50 to 18 bands | 10 Mbps | 82.17% | 18 / 18 | 0 |
| Genuine overload, 12 Mbps ordinary target UDP | 10 Mbps | 90.83% | 18 / 18 | 34 |
| Same 12 Mbps demand | 20 Mbps | 95.89% | 4 / 18 | 0 |
| Overload, release after warm-up | 10 Mbps | 85.94% | 18 / 18 | 12 |

The final four runs compare Phase 5 and the graded rule under mixed traffic. See [all runs](evidence/runs.csv), [paired changes](evidence/diagnostics.csv) and [probe paths](evidence/paths.csv).

**Three different failure patterns appeared.**

1. In the light 10 Mbps runs, 169 of 200 late replies first crossed the deadline between the UPF's return transmission and client receipt. One additional request never completed during observation. With the same UDP workload at 20 Mbps the corresponding late count was seven. Deferring uploads at 10 Mbps brought it to zero. TCP and link configuration interact with service. A controller that only meters forward UDP has limited leverage here.
2. With the same busy application demand, reducing radio resources raised mean observed UL block allocation from about 27% to 73% of configured bands. Requests already late at gNB egress rose from 62 to 208. The reported average includes sampled cell-seconds. HARQ attempts are per-UE means averaged across reporting clients. Neither counter measures a particular probe's retransmission history.
3. With 12 Mbps genuine demand on the 10 Mbps link, Phase 5 reduced confirmed interactive queue drops from 192 to 18 relative to release after warm-up. Timely genuine UDP fell from about 72.4% to 65.0%. Protecting one service can hurt another, even without harmful traffic.

**What the path labels mean.** The opt-in observer joins each probe's client send, gNB egress, UPF egress, gateway queue, server receipt, server output queue, reverse router queue, UPF return queue and client receipt. The server immediately echoes the probe. The first measured boundary after 200 ms defines the late segment. A confirmed queue drop is counted once. An unfinished path at the end of the two-second drain is unresolved. Segment delay percentiles include only paths that traversed that segment. They cannot be summed to obtain an end-to-end percentile.

Access segments include propagation, scheduling and processing. A late boundary does not prove that the last segment caused the entire delay. Radio counters and failure attribution are offline evidence. The downstream gateway has no authority to change gNB scheduling. Local pressure remains necessary for new limits, and the IBN check retains session-first sharing, expiry and the six bounded requests. No production radio-control interface is assumed.

## B · Replace byte credit with complete application updates

**Example.** One socket sends four parts in the same 100 ms capture interval. If three arrive on time and the fourth is late, this update earns zero. If all arrive within 200 ms of their respective send times it earns one. A second socket forms a separate update. The pilot defines these groups synthetically. It does not simulate a codec, retransmission protocol or verified application semantics.

The simulated sender records session, socket and send time. The target records receipts with the original timestamp. After collection the learner builds one outcome per active session per second. Its value is the fraction of complete updates across its sockets. The audit reconstructs these records separately from packet traces. An idle session does not count. A session sending traffic but completing no updates contributes to the starvation measure. An idle second resets its consecutive streak.

| Operator intent | UDP service term | Relative weights for reply / UDP / TCP |
|---|---|---|
| Balanced | 75% session mean + 25% mean of worst tenth | 1 / 1 / 1 |
| Latency | Same as balanced | 2 / 1 / 1 |
| Continuity | 50% session mean + 50% mean of worst tenth | 1 / 1 / 1 |

Round the bottom group's size up. The reward averages available components, omitting file progress when no TCP file is active. Subtract 0.05 times the restricted fraction and 0.02 times the normalized change in effective ceilings. Moving the queue term to a separate selection check avoids paying a policy merely for clearing a queue. The live gate still checks local pressure. A model may violate the selection constraints during this isolated training pilot.

**Observable service vs privileged comparison.** The service learner uses endpoint counts and meter costs. It needs trustworthy source counts and verified receiver timing. A compromised endpoint could misreport demand. Complete harmful updates can still earn credit, and interleaved packets can spoil an entire same-socket update. In the research-only oracle, timely genuine bytes divided by genuine demand replace UDP update credit, and the fraction of harmful demand eventually delivered is subtracted when present. Only this comparator uses simulator purpose during fitting. Both use the same observations and safety rules when acting. Ground truth is also used for offline checks. The oracle is neither a deployable actor candidate nor a guaranteed performance upper bound.

**Historical check.** The [16 earlier comparisons](evidence/history.csv) reconstruct socket groups from the previously saved traces. In 152 paired seconds, the old reward moved against timely genuine bytes 37 times, the new reward 36 times, and the privileged reward 27 times. Excluding ties in either difference gives denominators of 83, 82 and 85 respectively. This is weak evidence for improvement. The checks use correlated outcomes, and the rewards value multiple services.

On the [fresh service-versus-rule pairs](evidence/alignment.csv), the old score and timely genuine bytes moved in opposite directions in 136 of 273 non-tied comparisons. The new score did so in 115 of 275. However, **12 of 18 whole paired runs disagreed under either score** when comparing mean score change with change in genuine demand served over the scored cohort. Better agreement on individual seconds did not produce a safer policy ranking.

## C · Compare paired policies in the simulator

| Stage | Design | Runs |
|---|---|---:|
| Network diagnosis | Two development seeds × twelve arms | 24 |
| Training | Two reward definitions × three initializations × eight live episodes | 48 |
| Validation | Three new validation seeds × two timings × ten arms | 60 |

The training seeds are 104–111. Episode durations vary from 21 to 27 seconds. Each reward pair starts with identical weights, exploration seed and traffic. The episode uses four to seven ordinary-demand bands with randomized durations and rates. Ten of 50 sessions have five times the ordinary demand of their peers. The underlying traffic generator retains busy users, matched controls and same-flow and separate-flow cases. For mixed comparisons the first seeded slice with at least three seconds each of active and inactive harmful traffic is chosen before simulation. This deliberately conditions the study on having both periods. File starts are drawn independently.

The same masked Dueling Double DQN and three-frame observation from [6B.3](../phase6b3/README.md) control the gateway. Absolute time, user identity, packet purpose, future outcomes and episode length are excluded. Only acknowledged, stable decisions with complete feedback are scored. The next view is at t+1 and the previous service cohort matures at t+2. Updates happen after each episode. The oracle uses eventual outcomes from completed training runs only.

Each initialization uses two 128-unit ReLU layers, Adam at 0.0003, discount 0.95, a 20,000-record buffer and probability-corrected batches of 64, split equally between forced and multi-choice transitions where available. Exploration declines from 1 to 0.05 over 100 genuine choices. The first update comes after episode four when the buffer reaches 64 samples, including pending updates from earlier episodes. The [training addendum](training.md) records the 40-update target refresh and one-episode cadence before fitting. The [offline refits](evidence/offline.csv) compare exact repetition, uniform replay, shuffled episode order and the former 250-update target refresh. Disagreement on the recorded states cannot establish a live service benefit.

**Validation.** Seeds 205 and 206 use 10 Mbps, seed 207 uses 20 Mbps. Seed 206 uses the same flow. Each runs a 24-second balanced-intent workload twice. The second timing rotates UDP demand by eight seconds and holds TCP starts fixed. Each timing includes a matched normal control with Phase 5, a mixed Phase 5 reference, release after common warm-up, [archived 6B.3 fit 37](reference/fit-37-30.npz), three service fits and three oracle fits. The earlier actor had different training demand and a larger budget. Its comparison does not isolate the effect of reward. Validation cannot separate seed effects from layout or capacity. Test seeds 300–309 are untouched.

Five checks use unrounded equal means across the three seeds and both timings. Timely genuine UDP demand served, ordinary delivery during active compromise, and mean timely genuine delivery of the lowest tenth of sessions must each be at least Phase 5's value. Harmful delivery and the fraction of decision windows with a queue drop or at least half-full average edge queue must each be no higher. The bottom group is ranked over the whole run using genuine demand including unsent demand. It is different from the reward's per-second group. Only the three service fits can qualify. The 95% stress target, subgroup losses and starvation streaks are reported separately. These aggregate checks give no per-user guarantee.

### Learning stability

All six fits made 126 updates and refreshed the target network three times. The first four episodes used initial weights. In the remaining four episodes, service and oracle policies first chose different cap vectors in [9 of 12 matched pairs](evidence/training_pairs.csv). In all nine pairs, the next queue observation changed. This demonstrates a live effect. Service quality requires a separate check.

| Fixed-log change | Service fits · greedy choices changed | Oracle fits · greedy choices changed |
|---|---:|---:|
| Repeat exactly | 0% | 0% |
| Uniform replay | 1.3–7.5% | 6.4–16.3% |
| Shuffle episode order | 20.5–43.8% | 32.1–46.3% |
| Refresh every 250 updates | 20.5–63.8% | 43.6–61.3% |

These ranges span three initializations per objective. With only 126 updates, the 250-update variant never refreshed its target. Neither these [fixed-log differences](evidence/offline.csv) nor the [learning records](evidence/learning.csv) establish convergence. The first three loss fields per fit are blank because training had yet to begin.

**Timing check.** A [supplementary random forest](evidence/clock.csv) estimated elapsed seconds on the common interval 9–20. Each of four folds held out two complete training seeds including all initializations and reward arms. Over 576 views the mean absolute error was 3.85 seconds using the full view, 3.47 using only the mask, and 3.00 for the median baseline. No fold beat the baseline. This limited probe cannot rule out timing shortcuts. Service 37's genuine-delivery difference from Phase 5 moved from −0.46 percentage points to +0.29 under the timing shift. Rotating UDP also changes its interaction with TCP and radio scheduling.

## Reproduce

Keep both repositories side by side. Install the [pinned Python environment](../phase4/README.md#reproduce). Build the current sources once. The full build includes Simu5G and INET.

```bash
./simulate build Phase6B4
```

For the incremental build used here, an existing compatible local Phase 6A image already contains the simulators and Makefile. The command below recompiles the project with networking disabled.

```bash
docker build --network none -t 5g-enabled-ibn-simulation:phase6b4 -f phase6b4/Dockerfile .
```

Run the optional smoke test, then the pilot. Up to six workers can run concurrently. The pilot verifies the diagnostic records before training and reconstructs all fits after validation.

```bash
./simulate phase6b4 --jobs 1
./simulate phase6b4 --pilot --jobs 6
```

For a staged run, use `--diagnose` instead of `--pilot`, then resume using the directory printed at registration. Keep source files and image unchanged. Completed simulations are reused, interrupted attempts are archived, and each analysis writes a new directory. Re-analysis uses saved records and does not need Docker.

```bash
./simulate phase6b4 --resume results/phase6b4-XXXXXXXX --jobs 6
./simulate phase6b4 --analyze results/phase6b4-XXXXXXXX --jobs 4
python3 -B -m phase6b4.publish results/phase6b4-XXXXXXXX/analysis-XXXXXXXX results/report64
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m unittest discover)
```

For the optional historical table, append `--history results/phase6b3-XXXXXXXX/analysis-XXXXXXXX` to the publisher. Choose an unused destination. The [registry](evidence/registry.json) includes checksums and resolved settings. Detailed per-decision scores, per-cell radio records, endpoint logs and checkpoints stay under the raw experiment directory. Controller socket bytes exclude offline instrumentation. Endpoint CSV sizes measure recording overhead only. Timings and memory can change on new runs.
