# Phase 6B.3 · Can more meaningful choices protect service?

**Sajilo bhasa ma** — 20 Mbps ko link khali chha bhane meter lagaune reason hudaina. Pahila yasto bela matra dherai aauthyo. Aba demand badhda ra ghatda, kun bela limit lagaune, kati kada banaune ra kahile hataune bhanera model le practice garchha. Akhir ma genuine packet kati bachyo bhanera chhuttai janchinchha.

[Fixed protocol](protocol.md) · [Experiment design](design.py) · [Previous pilot](../phase6b/README.md) · [IBN safety and CPOMDP](../phase5/README.md#cpomdp-for-the-learning-stage)

## Result · Keep Phase 5

**Model le sikna paune chance badhyo, tara tinai model le compromised UE ko ordinary service ghataye.** All 192 runs replayed. All 5,628 commands received acknowledgements. The audit recorded 3,319 commands installing meters, 3,308 of which actually denied at least one packet. No learned model passed the registered validation rule.

| Policy | Genuine bytes within 200 ms ↑ | Ordinary delivery on actively compromised UEs ↑ | Harmful delivery ↓ | Observable reward ↑ |
|---|---:|---:|---:|---:|
| **Phase 5** | **59.14%** | **30.47%** | **31.15%** | **0.4725** |
| Release after warm-up | 63.70% | 35.33% | 40.96% | 0.4160 |
| Graded rule | 58.72% | 28.83% | 30.90% | 0.4720 |
| Clock plus mask | 58.30% | 26.33% | 31.99% | 0.4730 |
| Immediate reward only | 58.21% | 26.49% | 31.78% | 0.4761 |
| Fit 11 | 60.01% | 29.44% | 33.59% | 0.4628 |
| Fit 23 | 58.77% | 26.91% | 31.31% | 0.4605 |
| Fit 37 | 58.21% | 28.31% | 30.01% | 0.4760 |

These are the [six matched validation workloads per policy](evidence/validation.csv). Column one measures on-time target UDP payload against genuine demand. Columns two and three measure eventual delivery during the recorded run and drain. The second includes only ordinary bytes sent while the same device was actively contributing harmful traffic. All comparisons use unrounded values.

- Fit 11 gained 0.87 percentage points in timely genuine delivery but lost 1.04 points in compromised-device service and delivered 2.44 points more harmful traffic. Its compromised-device difference moved from +0.46 to −2.54 points after the timing shift.
- Fit 37 reduced harmful delivery by 1.14 points, but lost 0.93 points in timely genuine service and 2.16 points in compromised-device service. It also trailed the graded rule on both genuine measures. Fit 23 failed all three conditions against Phase 5.
- At 128 kbps the immediate-reward baseline earned the highest average score while failing all three service checks. At 64 kbps fit 37 narrowly led that baseline. At 256 kbps the immediate-reward baseline led again. The [run-level sensitivity columns](evidence/runs.csv) rescore fixed trajectories. They do not retrain the policies.
- **The stress target failed even without harmful traffic.** The matched normal references delivered 85.56% of interactive replies within 200 ms. Phase 5 under mixed demand delivered 82.23%. Each policy and the normal references missed 95% in all 126 rolling windows per group. These windows overlap. Keeping Phase 5 is a fallback decision, with no service guarantee.

[Paired differences](evidence/paired.csv) give each policy minus Phase 5 and the three principal differences versus the graded rule. Recovery divides the reply improvement over release by the normal-to-release gap and is empty when that gap is nonpositive. A small gap can make the ratio unstable. The full [run table](evidence/runs.csv) also reports tail service, TCP completions, control bytes, computation time and memory. Blank cells indicate unavailable denominators.

## Why change the pilot?

The historical [141-run recount](evidence/history.csv) found **879 choices in 3,117 scored training steps**. At 10 Mbps, 879 of 2,019 steps offered multiple distinct meter vectors. At 20 Mbps, zero of 1,098 did. Of all remaining steps, 1,904 offered one legal action and 334 offered multiple names for the same outcome. These records help learn future value, but cannot show which action is preferable at that step.

| Earlier weakness | Change | Check |
|---|---|---|
| Too few decisions at 20 Mbps | Vary ordinary UDP demand relative to capacity. Retain quiet and fixed controls. | Count distinct options only after safety checks and a usable outcome. |
| High volume can dominate the UDP objective | Cap per-session service credit at 128 kbps of demand. | Re-score the same outcomes at 64 and 256. Compare to genuine bytes offline. |
| Too few control strengths | Add a stronger session and flow budget when the local queue shows pressure. | Check feasibility, actual cap vectors, acknowledgements and first packet denials. |
| Exploration spent on forced decisions | Decrease exploration on choices only. Sample two groups with probability correction. | Compare uniform replay and shuffled episode order on the same logged experience. |
| Possible timing shortcut | Randomize traffic order, observation start, application slice, file starts and episode length. | Rotate validation traffic, fit a clock baseline and test a time predictor across seeds. |
| A better reward can still harm users | Compare against the Phase 5 rule and a graded deterministic rule. | Require all three service and harm criteria before a model is eligible. |

## What the controller can do

The simulated 5G path keeps the radio, UPF and a downstream edge gateway. The operator supplies an intent. The gateway meters only the target UDP service. It cannot reverse a radio delay, meter TCP directly or distinguish two identical packets by intent. One global request selects a rule for the gateway. The original Phase 5 allocator satisfies small demands first, shares the remaining budget among sessions, then optionally allocates each session's share among its flows.

- **Release** removes limits. **Hold** keeps existing limits for a permitted clearing window.
- **Session** limits an entire session. **Flow** adds limits inside that same share. Opening another socket does not buy another parent share.
- **Strong** lowers the session or flow allocation budget by ten percentage points of link capacity. At 10 Mbps a balanced intent uses 8 Mbps normally and 7 Mbps in the strong variant. Latency uses 70% or 60%, continuity 90% or 80%. These are allocation settings. Bursts, changed demand and meter floors can change the realized total.
- A strong request needs a queue drop or at least half-full average queue, a permitted base mode and a feasible floor. Equal cap vectors collapse into one choice. The gate rechecks the action and owns the rates, authority, expiry and fallback. The agent cannot block a UE. Existing regular limits may be renewed while pressure clears.

The learner sees three consecutive one-second summaries of 29 features and a six-bit legal mask. Additions include the busiest tenth's demand share, concentration, multi-flow prevalence, queue and service changes, and reply shortfall. The policy receives no absolute time, seed, UE identity, episode length, traffic role, event schedule or future outcome. The clock comparator alone gets a five-second time bin. The simulation assumes timely, trustworthy session and client feedback. Deploying this would require verified reporting, session bindings and an authorized enforcement interface. The experiment does not implement a production 5G control plane.

## What earns reward?

For a session sending 40,000 bytes in one second, 8,000 bytes arriving within 200 ms earn half credit at 128 kbps. The target is 16,000 bytes. A session sending only 4,000 earns full credit if all 4,000 arrive on time. Idle sessions are omitted. **128 kbps is a synthetic utility threshold**, separate from the meter's minimum supported rate. Heavy genuine traffic above that threshold still matters in the offline evaluation.

```text
session credit = min(1, timely bytes / min(sent bytes, 16,000))
UDP = 0.75 × mean credit + 0.25 × mean of lowest ceil(10% of active sessions)
reward = mean(on-time reply fraction, UDP, mean TCP file progress)
         − 0.10 × queue cost − 0.05 × restricted fraction − 0.02 × change magnitude
```

Omit TCP when no file is active. Queue cost reaches one on a drop, otherwise it follows mean occupancy. Change magnitude averages the largest parent or child rate change per session, normalized to link capacity, treating an uncapped rate as link capacity. Repeated restrictions incur repeated costs. Session-seconds use one-second snapshots. A decision at t has a next observation at t+1. Its client report for [t,t+1) matures at t+2. Only acknowledged installations with matching effective limits, complete views and a stable intent enter training. The audit reconstructs reports from packet and file records.

The reward covers **all reported traffic**, including harmful traffic. In [16 matched comparisons](evidence/checks.csv), the new reward and timely genuine bytes changed in opposite directions in **37 of 152** paired seconds, versus **35** with the previous reward. The 64 and 256 settings gave 37 and 35. Ties contribute to the denominator. These repeated seconds are correlated. Across whole scored comparisons, 6 of 16 moved in opposite directions at 128, versus 7 with the old reward. This is mixed evidence. All 16 pairs changed a meter vector, but just 5 changed the queue in the very next window.

## Experiment and training

| Stage | Runs | Design |
|---|---:|---|
| Calibration | 24 | Seeds 1, 2 × 10, 20 Mbps × six conditions, 20 s |
| Matched checks | 24 | Same seeds and capacities × two layouts × rule, graded and uniform, 20 s |
| Training | 90 | Three initializations × 30 episodes, 30/36/42 s, seeds 104–119 |
| Validation | 54 | Three seed families × two timings × nine arms, 30 s |
| **Total** | **192** | **Final test seeds 300–309 remain reserved.** |

Each scaled workload shuffles five equal-duration ordinary demand bands targeting 40%, 70%, 90%, 110% and 140% of link capacity before other traffic. Ten randomly chosen sessions have five times the ordinary demand of their peers. The simulator retains packet-level roles, other application streams and both flow layouts. Offered traffic and demand arriving at the gateway can differ. Fixed band structure can still reveal timing indirectly.

**Before fitting**, the scaled calibration arms yielded 79 choices in 92 scored steps at 10 Mbps and 78 in 92 at 20 Mbps. Of these, 37 and 30 respectively offered a strong option. This cleared the [registered gate](protocol.md). All four quiet controls had zero pressured windows and zero meter commands. A linear time predictor trained on one development seed and tested on the other gave [3.08 and 3.36 s mean absolute error](evidence/clock.csv) versus 2.73 s for a constant median. This small probe covers seconds 9–19. It cannot exclude nonlinear or longer-horizon shortcuts.

Each fit uses two 128-unit ReLU layers and separate value and advantage heads. Double DQN selects a legal next action with online weights and evaluates it with target weights. The first experiences are genuine controls. Later episodes interleave mixed cases, genuine crowds, busy users, overload and matched controls. Each fit sees the same sequence of exogenous workloads with its own exploration. Two episodes use a frozen checkpoint, then their logs feed the next update in fixed order.

- Exploration falls from 1 to 0.05 over 400 multi-choice opportunities. Each parallel episode starts at the previous pair's cumulative count and adds local choices. End-of-episode decisions may consume exploration without a mature score.
- The 20,000-record buffer supplies 64 distinct examples per update. Aim for 32 multi-choice and 32 forced examples, redistributing shortages. Weight each by the group's buffer fraction divided by its batch fraction. This preserves the full-buffer objective. When most steps already offer choices, this design can draw fewer of them than uniform sampling.
- Use Huber loss, Adam at 0.0003, discount 0.95 and a hard target copy every 250 updates. The first pair has fewer than 64 records, so its pending updates carry forward. Only episode 30 enters validation.
- Offline refits change sampling, shuffle episode order or set the discount to 0.90 or 0.99. They measure disagreement on recorded multi-choice views. They cannot establish live service gains or isolate the effect of the collection curriculum.

## What the training logs show

| Scored steps with distinct choices | Previous training | Phase 6B.3 |
|---|---:|---:|
| 10 Mbps | 879 / 2,019 (43.5%) | 1,095 / 1,302 (84.1%) |
| 20 Mbps | 0 / 1,098 (0%) | 749 / 1,149 (65.2%) |
| Overall | 879 / 3,117 (28.2%) | 1,844 / 2,451 (75.2%) |

More decisions were informative even though shorter episodes gave fewer total scored records. Both the traffic and the available actions changed, so these differences do not isolate a learning algorithm effect. The [run records](evidence/runs.csv) count 429 releases, 216 holds, 272 session limits, 522 flow limits, 155 strong session limits and 250 strong flow limits among scored multi-choice steps.

![Training opportunities, exploration, reward and loss](evidence/learning.svg)

Each fit made 817 updates. The [45 checkpoints](evidence/learning.csv) reproduced exactly using the recorded inputs. The [fixed-log comparisons](evidence/offline.csv) show how much the choice of training method matters.

| Change from the registered fit | Fraction of greedy choices that changed across the three fits |
|---|---:|
| Repeat identical training | 0% |
| Uniform replay | 32.2–42.3% |
| Shuffle episodes before pairing | 41.1–47.7% |
| Discount 0.90 | 23.7–37.7% |
| Discount 0.99 | 24.6–31.9% |

Uniform replay drew 36,076–36,899 multi-choice examples out of 52,288 per fit. Equal allocation drew 26,144. In this study, choices became common enough that a 50/50 batch **reduced** their frequency. A live comparison would be needed to say which protects users better.

**Supplementary clock check.** A [random forest](evidence/training_clock.csv) predicted elapsed seconds from the common interval 9–29 in all 90 training runs. Four folds held out consecutive blocks of four network seeds, keeping repeated workloads and all fits together by seed. With 100 trees, depth at most 8, leaf size at least 5 and random seed 63, the row-weighted error over 1,890 observations was 5.20 seconds for the full view, 5.31 for the legal mask and 5.24 for a constant median. One held-out block achieved 4.31 seconds with the full view. Some timing information may remain. This exploratory check was added after collection started and did not affect training or model selection.

## How validation works

Seeds 202 and 203 use 10 Mbps, seed 204 uses 20 Mbps. Only 203 uses the same flow. Each uses balanced intent and both original and ten-second rotated UDP schedules. TCP starts stay fixed. Each timing has a matched ordinary-only reference, release after common warm-up, Phase 5, graded rule, clock plus mask, a zero-discount fit using fit 11's logs, and three learned policies without exploration. The normal reference retains other background applications. Only mixed arms enter policy ranking.

Average each timing equally within each seed, then average seeds equally. Any drop in timely genuine byte fraction or ordinary byte delivery on actively compromised UEs, or any increase in harmful byte delivery, disqualifies a fit against Phase 5. Missing required metrics stop evaluation. Among eligible models prefer higher timely genuine delivery, lower harmful delivery, less churn and lower fit number, in order. The separate stress check requires 95% of interactive replies within 200 ms over rolling ten-second windows.

The three validation seeds were previously examined. Rotations share a workload and fits share network seeds. These are exploratory comparisons. They cannot establish convergence, generalization to unseen networks, or separate effects of layout and capacity. Same-flow traffic still shares a meter. A better reward alone cannot certify genuine service.

## Reproduce

Keep both repositories side by side. Use the [pinned Python environment](../phase4/README.md#reproduce) and matching Phase 6A image. Build it if missing. Run the 12-second smoke check separately from the study.

```bash
./simulate build Phase6A
./simulate phase6b3 --jobs 1
./simulate phase6b3 --pilot --jobs 6
```

Alternatively start with `--calibrate` to stop after the 48-run check, then resume. Substitute the printed experiment and analysis directories. Keep the same source files and image. Completed simulations are reused and unfinished attempts are archived. Re-analysis creates a fresh directory.

```bash
./simulate phase6b3 --resume results/phase6b3-XXXXXXXX --jobs 6
./simulate phase6b3 --analyze results/phase6b3-XXXXXXXX --jobs 4
python3 -B -m phase6b3.publish results/phase6b3-XXXXXXXX/analysis-XXXXXXXX results/phase6b3-report
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m unittest discover)
```

Add `--history results/phase6b-XXXXXXXX/analysis-XXXXXXXX` to the publisher to repeat the optional recount using the earlier verified experiment. Choose an unused output path. The [registry](evidence/registry.json) records source, report, chart and provenance hashes. Raw records, model arrays and per-step `decisions.csv` remain in the experiment directory. Wall time, memory use and file hashes involving timing can vary across fresh simulations.
