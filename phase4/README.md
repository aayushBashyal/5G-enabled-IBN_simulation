# Phase 4 · Can we predict overload one second ahead?

**Sajilo bhasa ma** — router le pachhilla 3 second ko traffic herchha. Arko 1 second ma queue ma pressure huda kun device le aafno fair share bhanda badhi load dina sakchha? Model le harek device lai 0 dekhi 1 samma ko risk score dinchha.

Genuine user le pani overload ma contribute garna sakchha. High score aaudai ma attacker bhanera block garna mildaina. **Yo phase ma router le traffic restrict gardaina.** We run PASS and measure forecast quality. The [Phase 3B experiment](../phase3b/README.md) tests what actually happens under enforcement.

## What the pilot found

Random Forest had the lower validation Brier score and was selected before scoring the two unseen pilot seeds. Brier is the mean squared error of the predicted probability. Lower is better. The primary threshold was fixed at 0.50 for reporting. It has no enforcement effect.

| Predictor | Validation Brier | Unseen pilot Brier | Unseen pilot F1 |
|---|---:|---:|---:|
| Training prevalence | 0.02604 | 0.02492 | 0.000 |
| Clock only, diagnostic | 0.02651 | 0.02519 | 0.000 |
| Assume current overload continues | 0.01170 | 0.01919 | 0.607 |
| Risk estimated from current overload status | 0.01073 | 0.01609 | 0.607 |
| Logistic regression, current UE rate only | 0.01263 | 0.01927 | 0.191 |
| Logistic regression, current snapshot | 0.01049 | 0.01637 | 0.430 |
| Logistic regression, 3 seconds | 0.00914 | 0.01371 | 0.587 |
| **Random Forest, 3 seconds** | **0.00803** | **0.00857** | **0.783** |

- **Overload alerts.** Weighted precision was 80.03%, recall 76.67%, false-positive rate 0.50%, false-negative rate 23.33% and average precision 0.795. Weighted prevalence was 2.56%. F1 was 0.731 on seed 400 and 0.831 on seed 401. Two held-out workload families give pilot evidence only.
- **New overload is harder.** Alerts covered 54.48% of transitions into overload and 92.75% of continuing overload. When overload cleared, the model still alerted in 54.39% of those transitions. A risk threshold alone would be a poor release policy.
- **Genuine crowd.** In 170 held-out UE-seconds with attack packets in the attack-only case, the matching genuine crowd received exactly the same scores. Both alerted 117 times (68.82%). Using the same alerts as attack predictions across all scenarios gave 53.10% precision and 68.82% recall. Among busy windows without attack exposure, 32.07% triggered an alert. This is the cost of interpreting overload as intent.
- **Timing.** Across 195 active UE segments in attack and mixed runs, 159 had an alert during the segment, six had an opportunity but no alert, and 30 had no eligible decision. Median onset-to-alert time among hits was 0.553 s. These are correlated segments, including repeated layouts. An alert can coincide with an attack without identifying its cause.
- **Service.** Under PASS, 72.17% of genuine target UDP demand was served in alerted UE-seconds versus 89.85% elsewhere. This association cannot establish a benefit from limiting or blocking a UE. Exposure, radio conditions and demand differ between groups.

### Can the model use a clock shortcut?

No absolute time, seed, UE ID, port number, scenario, role, attack schedule or future measurement enters the predictor. Every arm of one seed stays in one partition. The history resets per run. The first two seconds have no forecast. Their service remains in the raw audit.

Clock-only prediction did worse than a constant training prevalence on the unseen pilot. Still, a separate time probe estimated elapsed seconds from traffic with mean absolute errors of 6.03 and 5.52 s, compared with 6.74 s from a constant. **Some timing information remains in the traffic.** Random start times and these checks cannot guarantee that a future RL policy will ignore all indirect cues.

A post-hoc diagnostic added 11 idle windows before each trace. All 43,200 validation and pilot-holdout forecasts agreed within 1e-12 once the real history filled. Within each run and second, we also compared devices that would and would not exceed their share under pressure. Both classes were present at 90 of 432 held-out decision times. The weighted mean within-second ranking AUC was 0.953 for the model, 0.955 for current UE rate and 0.500 for any clock-only score. The model produced better probability estimates than the fitted rate-only logistic baseline. This check found no device-ranking advantage over raw rate. Neither diagnostic changed the model or threshold.

## How the target works

A UE is one simulated device. At second 3, the observation covers seconds [0, 3) and the label covers [3, 4). Harek second yehi window ek step agadi sarchha. The label is 1 only when both conditions hold during the next second.

1. The target queue drops at least one packet, including TCP, or its time-weighted average occupancy reaches 25 of 50 packets.
2. The device's pre-limit target UDP payload rate exceeds its max-min share of the 8 Mbps UDP budget. Give small demands their full amount first and divide the rest equally. If total demand fits, nobody exceeds their share.

For example, with three active UEs requesting 1, 4 and 5 Mbps, the allocations are 1, 3.5 and 3.5 Mbps. Under pressure the second and third devices are positive. Without pressure all three are negative. The label measures simultaneous demand and congestion. It does not prove a particular UE caused that congestion.

The model receives current UE rate, share of total demand, smaller flow rate, active flow count, total rate, mean queue, queue drops and excess demand. It also receives a three-window rate mean and standard deviation, last rate change, excess and pressure window counts, last queue and total rate changes, and rate change following pressure. The last feature describes association with previous pressure. Packet sizes and interarrival gaps are offline diagnostics because the live control message has no packet timestamps.

```text
3 completed windows → 16 features per UE → predicted overload risk
                                  └─────→ raw features + existing limits + risk
```

An observation has 20 values including three existing cap values and risk. Caps stay zero in this pilot. The future controller must test the score under active enforcement, include a raw-features-only comparison, and measure genuine service preservation. No RL policy, reward, intent constraint enforcement or learned mitigation ran here.

## Pilot design

| Use | Seeds | Runs | UE-second rows | Raw positive labels |
|---|---|---:|---:|---:|
| Fit | 100–103 | 32 | 43,200 | 1,593 |
| Select | 200–201 | 16 | 21,600 | 722 |
| Unseen pilot evaluation | 400–401 | 16 | 21,600 | 690 |

The last pair is a separate pilot holdout under the simulator's development namespace. These seeds have now been examined. Final test seeds 300–309 remain unused. Do not treat the 86,400 rows as independent runs.

Each seed has 8 runs of 30 seconds plus 2 seconds of drain, with 50 UEs. Normal and busy run once each. Mixed and responsive flash each run in both layouts. Attack and matched genuine control use the same layout within their seed, alternating across seeds. Each seed supplies five equally weighted workload families. Normal and busy rows weigh 1. Mixed, flash, attack and control rows weigh 0.5 each to prevent repeated layouts and purpose twins receiving double weight. Counts are raw, while performance measures use these weights. The controller issues 29 batches per run. Decisions at seconds 3–29 produce 27 forecasts per UE. Only the last outcome needs the final second reconstructed from router ingress and queue events. No drain traffic supplies a label.

An independent check rebuilt all 86,400 current rates from the PASS packet ledger and confirmed all future labels using an alternative fair-share calculation. The audit matched all 8 attack/control pairs and 16 layout checks for mixed and flash. It verifies command order, absence of enforcement, true UDP headers, packet accounting, source hashes and matched traffic. Before any holdout scoring, selection compares two fixed candidates on validation Brier. The selected model stays fitted on the four training seeds. For the training observations, each seed's score comes from a separate fit excluding that whole seed. The held-out observations use the frozen four-seed model.

## Reproduce

Run from this repository on Linux with the sibling code checkout. Phase 4 reuses the Phase 3B image. The recorded environment used Python 3.14.4 and the pinned dependencies below. The first build and installation need internet access. Allow roughly 3 GB for one run set with analysis plus Docker storage.

```bash
(cd ../5G-enabled-IBN_code && python3 -m venv .venv && .venv/bin/python -m pip install -r requirements-phase4.txt)
./simulate build Phase3B
./simulate phase4 --pilot --jobs 4
```

Use fewer jobs to reduce concurrent memory use. Add `--simulate-only` to defer fitting. Replace the example directory with the printed experiment directory. Resume requires the original simulator and controller revisions and image. It skips completed runs and archives unfinished attempts separately. Offline analysis requires no Docker and keeps previous outputs.

```bash
./simulate phase4 --resume results/Phase4-XXXXXXXX --jobs 4
./simulate phase4 --analyze results/Phase4-XXXXXXXX --jobs 2
python3 -B -m phase4.verify_labels results/Phase4-XXXXXXXX/analysis
(cd ../5G-enabled-IBN_code && .venv/bin/python -B -m ibn.phase4_clock ../5G-enabled-IBN_simulation/results/Phase4-XXXXXXXX/analysis)
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && .venv/bin/python -B -m unittest discover)
```

Pilot simulation revision `7304224`, controller revision `b2a481d` and fitting revision `7787492` are recorded in the experiment. The reused image ID begins `sha256:7fa314a394d8`. Reanalysis using two and four workers reproduced all 24 hashed reports and model/data files byte for byte. These were repeated analyses of the same raw runs.

## Where to look

| File under the printed analysis directory | Meaning |
|---|---|
| `metrics.csv`, `by_case.csv` | Filter by `pilot_holdout`, `seed=all` and `selected=1` in metrics. Compare layouts and traffic types in by_case. |
| `attack_audit.csv`, `service.csv` | What a high score would flag among genuine users, and the service they received under PASS |
| `thresholds.csv`, `calibration.csv` | Alert thresholds 0.3–0.9 and predicted vs observed frequency in ten probability bins |
| `clock_check.csv`, `transitions.csv` | Indirect timing cues, onset, persistence and release errors |
| `episodes.csv`, `timing.csv` | Segment-level alerts and missed or unobservable cases |
| `controls.csv`, `counts.csv`, `behavior.csv`, `runs.csv` | Matching, sample counts, router packet characteristics by exposure and run summaries |
| `risk.json`, `provenance.json` | Portable numerical model, feature order, environment, revisions and checksums |
| `train/`, `validation/`, `pilot_holdout/` | Aligned observations, keys and outcomes. Only observation columns are intended as features. |
| `audit/` | Per-run verification including packet labels and queue, TCP and UDP outcomes |

The `phase4_clock` diagnostic reads a published analysis and prints its own CSV. The original experiment also saves this separately as `time_audit.csv`. Blank values indicate an undefined metric. Keys, episode position and outcomes must stay outside the model.
