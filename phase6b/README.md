# Phase 6B · Train and check a service protection policy

**Sajilo bhasa ma** — controller le network herera surakshit options madhye euta chhanchha. Simu5G ma tyo choice lagu hunchha. Dui second pachhi service ko report aauchha. Tyo experience bata model le arko patak ke garne sikchha. Training pachi chhuttai network seeds ma Phase 5 sanga compare garchhau.

[Fixed protocol](protocol.md) · [Design and seeds](design.py) · [Phase 6A environment](../phase6a/README.md) · [Safety and CPOMDP](../phase5/README.md#cpomdp-for-the-learning-stage)

## Decision after validation

**Keep the Phase 5 rule.** All 141 runs passed the replay audit. None of the six learned checkpoints met the predeclared three-part no-regression rule. The pilot did not change a deployed controller or replace the Phase 5 default.

| Policy | Genuine UDP on time ↑ | Ordinary delivery on active compromised UEs ↑ | Harmful delivery ↓ | Observable reward ↑ |
|---|---:|---:|---:|---:|
| Phase 5 rule | 79.70% | 56.06% | 52.84% | 0.6114 |
| Clock plus legal mask | 79.19% | 54.97% | 52.84% | 0.6161 |
| Release after warm-up | 79.46% | 66.57% | 65.05% | 0.6056 |
| Fit 11, episode 20 | 79.79% | 58.43% | 56.10% | 0.6128 |
| Fit 23, episode 20 | 79.42% | 54.95% | 52.83% | 0.6148 |
| Fit 37, episode 20 | 79.93% | 57.36% | 54.17% | 0.6112 |

The first column measures timely genuine bytes divided by original genuine demand. The second measures eventual delivery of ordinary bytes sent during active compromised intervals. The third measures harmful bytes delivered divided by harmful demand. The first three columns determine eligibility using full precision. The final column is the service proxy used during learning. Results give equal weight to each seed and each timing within it.

- **A real trade-off.** Fit 37 at episode 20 gained 0.23 percentage points of timely genuine delivery and 1.30 points of ordinary delivery on compromised UEs. Harmful delivery increased by 1.33 points. Fit 23 at episode 20 reduced harmful delivery slightly but both genuine metrics fell. Two episode-10 checkpoints matched the release control on all three aggregate outcomes.
- **Timing and capacity remain important.** The clock comparator earned a higher observable score than any learned checkpoint while serving less genuine demand than the rule. In seed 202, fit 37 at episode 20 changed from −0.60 points of timely genuine delivery versus the rule to +2.01 points after rotation. This is sensitivity to timing and service interaction. It does not demonstrate the agent memorized time. Seed 204 at 20 Mbps provided zero scored choices in both timings. The other two independent families supplied almost all the information about policy differences.
- **No deadline guarantee.** Every comparator missed the 95% within 200 ms target in 103 of 126 overlapping validation windows. Even normal service at 10 Mbps missed every window on seeds 202 and 203. In both, unshifted release had a higher reply ratio than the normal reference, so a positive reference loss was unavailable. Do not interpret blank recovery values as zero.

The audit reconciled 5,745 acknowledged decisions. Of 1,148 commands installing nonzero meters, 1,132 had a recorded denial. These are simulator observations. Frequency of a denial alone does not measure success. One initial training attempt stopped while saving a NumPy counter as JSON. After converting that counter to a native integer, we archived those six runs and reran them from scratch. The first three post-update model files matched the reconstructed originals byte-for-byte. Only the corrected 141-run study contributes to the tables.

[All six candidates and baselines](evidence/validation.csv) · [Per-seed differences](evidence/paired.csv) · [Run metrics](evidence/runs.csv) · [Source and report hashes](evidence/registry.json)

## Three problems from Phase 6A

### Does the clock give away the answer?

We draw a slice of an existing 120 s workload using a seeded offset independent of the episode horizon. Training durations vary from 48 to 72 s. The initial rule period varies from 4 to 9 s. File starts have a separate random stream within the episode. Their range still depends on the episode duration. Each training run starts a fresh network, so startup and file progress can still reveal time.

The controller receives three frames and four legal-action bits. It never receives elapsed time, episode index, simulation duration, seed, true role or a future observation. During training only, the exploration schedule depends on episode number. In dedicated checks, we rotate **all UDP demand** by 8 s in development and 10 s in validation. We verify each rotated timestamp, session, socket, size and role against the original trace. TCP, radio seed and command delay schedules remain fixed. A shift changes the interaction between services. A performance difference alone cannot prove clock memorization.

A ridge probe with penalty 1 fits on one development seed and predicts elapsed seconds on the other, then reverses the split. It uses the common interval 9–23 s across all 12 conditions per seed. Average absolute error for a constant predicted time was 3.73 s on each fold. The full view gave 3.89 s and 3.55 s. The mask alone gave 3.85 s and 3.76 s. This mixed result leaves residual time cues possible. Phase 6A used a different time range and workloads, so its absolute errors are not directly comparable. [Clock results](evidence/clock.csv)

### Can average performance hide poorly served sessions?

For every second, rank sending sessions by the fraction of sent UDP payload delivered within 200 ms. Take the mean of the worst ceil(10% of active sessions). For 50 senders that is 5. Combine 75% of the all-session mean with 25% of that lower-tail mean. Idle sessions do not count.

For example, if the mean is 90% and the bottom group gets 30%, the UDP term is 75%. The controller gets an incentive to help that group. A high-volume sender can also fall in that group. The primary reward never sees the purpose of its packets.

We keep the [Phase 6A costs](../phase6a/README.md#reward-and-safety). The primary utility averages three service terms, with equal weight for on-time interactive replies, adjusted UDP delivery and TCP receiver progress per open file. Stalled open files score zero. If there are no open files, only the other two terms count. Subtract 0.10 × queue pressure, 0.05 × restricted fraction and 0.02 × an indicator of a changed rate vector. Keep the 95% reply target separate.

In eight development comparisons of uniform choice versus the rule, 26 of 124 matched scored seconds moved reward and timely genuine bytes in opposite directions, compared with 27 under the mean-only reward. The count includes tied seconds in the denominator. One pair reversed ranking across the three tail weights. This is weak evidence for alignment. Validation separately checks true service, including unsent demand and the ordinary traffic of compromised devices. The offline whole-run genuine lower tail and the per-second online tail have different populations and denominators. [Sensitivity results](evidence/sensitivity.csv)

### When is the edge unable to help?

| Matched normal controls | Replies within 200 ms | Failed 10 s windows | Nonzero meter commands |
|---|---:|---:|---:|
| 10 Mbps | 2,150 / 2,400 (89.58%) | 30 / 30 | 0 |
| 20 Mbps | 2,357 / 2,400 (98.21%) | 0 / 30 | 0 |

The same two seeds, file starts, application demand and radio settings were used at both rates. These controls show that the lower-capacity workload already struggles. They do not establish a universal link requirement. At 20 Mbps one mixed workload still missed the target without any useful alternative action. Retain those windows and report the limitation. The controlled gateway sits downstream of the UPF and cannot recover time already lost in the radio path.

## How learning works

1. The agent reads the [Phase 6A view](../phase6a/README.md#what-crosses-the-policy-boundary). The safety gate resolves the active intent, permits only legal modes, removes duplicate rate vectors and validates the final request. It retains Phase 5 session-first sharing, expiry and abstention. Same-flow traffic can still suffer collateral loss.
2. A small NumPy network takes 60 features and the four-bit mask, then two 128-unit ReLU layers. A value head and four advantages produce `Q = V + A − mean(A)`. Exploration samples uniformly among legal requests. Greedy decisions discard illegal actions. One decision concerns the whole network.
3. A request at time t has a next view at t+1. The score for [t,t+1) is available at t+2. Current limits still apply before the acknowledgement. The simulator logs the request, actual installation, client report and restriction evidence. Any missing view, changed intent version, late or ineffective installation under the Phase 6A validity rule, or an unavailable final score excludes that record from replay. Single-choice transitions still teach continuation values. Report their count separately.
4. Three initializations each collect two live episodes per round with frozen parameters. The learner combines those transitions in episode order. It samples 64 records uniformly without replacement per update from a buffer of at most 20,000. It updates once per new usable transition once the buffer reaches 64. A frozen target network evaluates the best **legal** next action selected by the online network. The target is reward + 0.95 × that future value. A time limit never injects a fabricated terminal zero. Checkpoint replay starts from the initialization and reuses earlier records in order, preserving optimizer and sampling state without loading executable objects.
5. Huber loss, Adam at 0.0003 and a hard target copy every 250 updates are fixed. Epsilon decreases linearly from 1.0 at episode 1 to 0.05 at episode 20. The validation policies use zero exploration. Checkpoints 10 and 20 are evaluated for every initialization. The learning curve shows each pair's observed reward before updating and its subsequent mean optimization loss. Because the workload changes, a rising curve alone cannot establish improvement.

The simulator and Python policy communicate over a local socket. The only exploration is inside isolated Simu5G containers. Synchronized, trustworthy application reports are assumed. Real-world telemetric delay, authentication, reachability, possible dishonest reports and integration with a 5G core need separate tests.

## What the training runs teach us

![Two-episode reward and loss for all three initializations](evidence/learning.svg)

| Initialization | Joint decisions | Scored updates | Scored with a choice | Release | Hold | Session | Flow |
|---|---:|---:|---:|---:|---:|---:|---:|
| 11 | 1,180 | 1,039 | 295 | 76 | 28 | 112 | 79 |
| 23 | 1,180 | 1,039 | 291 | 101 | 46 | 69 | 75 |
| 37 | 1,180 | 1,039 | 293 | 86 | 11 | 128 | 68 |

Action counts cover scored decisions with a choice only. The 60 episodes yielded 3,117 usable transitions, of which 879 had multiple distinct commands. Eight of 20 episodes per fit had no such choice. Some were deliberately quiet controls. These steps still teach the future value of having only one authorized command. Uniform exploration and greedy choice can both produce the same request.

All 30 post-update checkpoints reproduced exactly from the logged training data. The curves move together as the workload varies. For example, the high pair reward at episode 16 includes an ordinary service control. Loss still fluctuates, so convergence is unestablished. The training run averaged about 100 wall seconds per episode under concurrent execution. [Raw curve values](evidence/learning.csv)

## Bounded experiment

| Stage | Runs | Design |
|---|---:|---|
| 6B.1 | 24 | Development seeds 1 and 2 × 10 and 20 Mbps × six conditions, 24 s each |
| 6B.2 training | 60 | Initializations 11, 23 and 37 × the same 20 episodes, 1,200 simulated seconds per fit |
| 6B.2 validation | 57 | Seeds 202–204 × two timings × nine policies, plus a normal reference per seed |

The six diagnostics are normal, responsive genuine crowd, mixed rule, mixed uniform, shifted mixed rule and shifted mixed uniform. In development seed 1 uses the same flow and seed 2 separate flows. Training seeds 104–119 cover normal, busy, responsive crowd, matched-purpose control, mixed and overload workloads at both capacities across the curriculum. Four network seeds recur with a new application slice. Across training there are three intents. Validation uses balanced intent, with seed 203 on the same flow and seed 204 at 20 Mbps. These three families are too few to isolate layout, capacity or intent effects. Final seeds 300–309 remain reserved.

The comparison includes the Phase 5 rule, release after common warm-up, a clock-plus-mask comparator and six learned checkpoints. The clock comparator ranks actions by average immediate training reward within each five-second bin, using only steps with multiple choices. It is a shortcut diagnostic. The learned policies cannot read that table. The matched pure release reference shares the initial rule period, so it does not measure a network that never had enforcement.

## Reproduce

Keep the simulation and Python repositories side by side. Use the [pinned Python setup](../phase4/README.md#reproduce) for NumPy. No new simulator image is needed if the verified Phase 6A image matches the current C++ and network sources. Otherwise build it first.

```bash
./simulate build Phase6A
./simulate phase6b
./simulate phase6b --pilot --jobs 6
```

The default command is a separate 12 s socket and audit smoke check using seeded uniform actions. The pilot writes a unique directory under `results/`. Use 1–6 workers depending on memory. Training uses at most six simultaneous episodes and single-threaded linear algebra. The study fixes the arm list, source checksums, learner settings and selection rule. Run from the same revisions to resume. A file lock prevents concurrent writers. Completed arms are retained, and interrupted ones are archived. Re-running an analysis creates a new directory.

```bash
./simulate phase6b --resume results/phase6b-XXXXXXXX --jobs 6
./simulate phase6b --analyze results/phase6b-XXXXXXXX --jobs 4
python3 -B -m phase6b.publish results/phase6b-XXXXXXXX/analysis-XXXXXXXX results/phase6b-report
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m unittest discover)
```

Use `--simulate-only` to separate collection and fitting from the final audit. Publishing checks the plan, tables, checkpoint hashes and destination. Raw histories and model arrays stay under the ignored experiment directory. The compact evidence includes the complete learning curve, report hashes and source registry. Timing and memory can change across reruns.

**Reading the reports.** In [runs.csv](evidence/runs.csv), `equal` is the legacy equal-weight score and `primary` uses the new UDP term. `tail` measures the online bottom group for all observed traffic. `genuine_tail` uses actual whole-run genuine demand per session offline. `scored_choices` counts eligible steps with more than one distinct vector. `return_90`, `return_95` and `return_99` are normalized discounted rewards on the same trajectories, with the exponent reset at gaps. These sensitivity calculations do not refit the model. Empty cells mean no eligible denominator. Recovery compares whole-run timely replies with the release and normal references and is reported only for an unshifted run with positive reference loss. A small denominator can make this measure unstable.
