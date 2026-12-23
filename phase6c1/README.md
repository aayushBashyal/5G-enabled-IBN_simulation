# Phase 6C.1 · Can one change to the UDP budget help?

**Phase 5 nai rakhchhau.** 10 Mbps link ma Phase 5 le target UDP ko share 8 Mbps ko budget bata baadchha. Congestion huda ek choti 7, 7.5, 8, 8.5 ra 9 Mbps compare garyau. Harmful traffic bhayeka 16 group ma ek patak matra budget change garda genuine service kamtima 1 percentage point badhyo ra chaarai safety check pass bhaye. Naya seed ko result naheri choose garda dubai simple rules le 80% nai chhane.

## Findings

The 160 runs form **32 matched groups across eight development seeds**. All five real choices were available in 24 groups from seven seeds. Five groups never met the pressure test during the decision interval. Three showed pressure without five qualifying limits. Seed 45 had no qualifying decision in any condition. All groups remain in the [coverage record](evidence/coverage.csv).

| Three-second window | Groups | Alternatives vs 80% | Useful gains | Neutral | Losses | Groups with at least one useful gain |
|---|---:|---:|---:|---:|---:|---:|
| Harmful demand present | 16 | 64 | 1 | 6 | 57 | 1 |
| Genuine demand only | 8 | 32 | 5 | 7 | 20 | 3 |
| No qualifying decision | 8 | 32 planned | — | — | — | — |

* **A higher reward often hid harm.** Of 64 changes with harmful demand, 36 increased the 6B.4 service reward. Of those, 34 failed a safeguard or lost at least one point of timely genuine delivery. Removing both action costs in a secondary calculation on the same trajectories still left 33 losses among 35 higher scores. This checks the score, without retraining a policy. Simply removing the cost terms would leave substantial disagreement.
* **Inspecting all alternatives overstates what a controller knows.** Both the fixed-budget and two-bin load rules chose 80% in all 24 eligible held-out groups. Each occupied bin had four other training seeds, above the minimum of three. The observed zero difference reflects identical decisions. These data do not establish that all policies are equivalent.
* **The threshold matters.** With harmful demand, one group qualified at 0.5 and 1 point, and none at 2 points. In genuine-only windows the counts were four, three and one. All five genuine-only winning contrasts at 1 point came from the responsive crowd. They provide no attack-mitigation evidence.
* **Protection remains difficult.** Of the 64 harmful-demand alternatives, 12 improved the primary outcome by at least one point. Eleven of those failed at least one safeguard. Across all 64, harmful delivery rose 32 times, weakest-user service fell 30 times, ordinary service during compromise fell 24 times and pressure rose 13 times. Violations can overlap. None of five eligible same-flow groups with harmful demand produced a useful gain.
* **The service target remains unmet.** Phase 5 missed 312 of 320 rolling stress windows across the 32 reference runs. The whole audit reconciled 2,880 acknowledgements and 152,000 interactive probes. Of these, 130,955 arrived on time, 14,911 were late, 1,323 had a confirmed queue drop and 4,811 remained unresolved. These pooled counts are accounting checks.

![Paired changes in timely genuine delivery across all seeds, budgets and conditions](evidence/comparison.svg)

### One worked comparison

At second 9 of seed 43, separate flows at 10 Mbps, the previous window had 12.16 Mbps ingress and a mean queue of 34.45 packets. All arms had the same measured history. The 75% command arrived 50 ms later. Its next mean queue was 6.84 packets versus 7.03 at 80%. Both next windows had 36 drops. Phase 5 resumed at second 10 with different cap vectors. The [three-second results](evidence/windows.csv) show why a single aggregate metric can mislead.

| Metric | Phase 5 at 80% | One change to 75% | Difference in points |
|---|---:|---:|---:|
| Timely genuine delivery | 78.54% | 80.25% | +1.71 |
| Ordinary delivery on actively compromised UEs | 33.83% | 37.98% | +4.15 |
| Harmful delivery | 23.05% | 22.05% | −1.00 |
| Pressure fraction | 33.33% | 33.33% | 0.00 |
| Weakest tenth of UEs | 33.47% | 35.41% | +1.94 |

In that same group, **90%** gave a larger +2.05 point primary improvement, yet harmful delivery rose 2.66 points and ordinary service during compromise fell 3.94 points. The 75% example was the only qualifying harmful-demand change after inspecting all options. The held-out rules did not identify it. Across all 96 realized alternatives the next mean queue differed from the reference, and 92 next Phase 5 command payloads differed. The installed decision lasted 920–1,050 ms before replacement.

**Interpretation.** A budget adjustment can change the next observation without reliably improving service. On these seeds the simple selectors found no reproducible advantage. Before scaling up RL, investigate observables that can separate service improvement from increased harmful delivery, then test any revised design on fresh development families. Keep the existing thresholds and report failures.

## What changed after 6B.4

The previous [service learner](../phase6b4/README.md) could improve its score by releasing restrictions. Here the controller has one narrow choice. It adjusts the balanced Phase 5 budget by −10, −5, 0, +5 or +10 percentage points of link capacity. The flow allocation rule, goal and authorization remain fixed. No learned agent is fitted. This is a prerequisite test for residual RL, where a learner could later propose such a correction.

| Question | Evidence |
|---|---|
| Was a choice available? | [All seed and condition groups](evidence/coverage.csv), including those without an intervention |
| Did a limit reach the network? | [Command and next-window records](evidence/transitions.csv) and [installation, match and first denial](evidence/windows.csv) |
| Did useful service improve? | [All planned differences](evidence/contrasts.csv), [threshold check](evidence/opportunities.csv) and [condition counts](evidence/conditions.csv) |
| Does reward track protection? | [Reward and cost differences](evidence/reward.csv) with [one-second components](evidence/seconds.csv) |
| Could a rule pick the change before seeing the outcome? | [Held-out choices](evidence/selections.csv), [guard results](evidence/counts.csv), [paired seed means](evidence/by_seed.csv) and [dispersion](evidence/effects.csv) |

## How a decision works

1. **Observe.** Fifty UEs use two simulated cells. The controller sees the previous second of edge measurements, current meters and delayed endpoint feedback. The decision needs three usable frames. Pressure means at least one drop or a mean queue of at least 25 of 50 packets. The first eligible tick from 4 through 14 is used. The clock only enforces warm-up and sufficient follow-up. No model receives an episode clock, workload name, seed, hidden label or future measurement.
2. **Authorize.** The lab operator permits one bounded change to target UDP/5000. A current binding, fresh authorized flow decision, no pending command, feasible floors and five distinct nonzero cap vectors are required. The rule gives a UE a share first and divides it across flows second. A second socket gives no extra parent budget. Zero means an unrestricted meter. The 128 kbps floor applies to a nonzero limit. It cannot guarantee delivery.
3. **Apply.** New rules take effect after the recorded 5, 20, 50 or 100 ms installation delay. The next decision resumes the balanced Phase 5 rule on the resulting network state. It can release if its own logic allows. The time until replacement depends on both installation delays. The budget is an input to a demand-based allocator, so measured throughput can differ from it.
4. **Measure.** For a change at second 6, count target traffic offered from 6 inclusive to 9 exclusive. Queue measurements come from decisions 7, 8 and 9. Count arrivals using the full receipt record, including the simulation drain. The 200 ms deadline for each packet starts at its own send time. Feedback-suppressed genuine demand remains in the denominator. Compare each of the four changes with the 80% rerun of that group.

The [Phase 5 constrained partially observable model](../phase5/README.md#cpomdp-for-the-learning-stage) still applies. An intervention changes meters, queueing and possibly later sender responses. The estimated effect includes those responses under the fallback rule. It says nothing directly about making repeated corrections over a full episode.

### What counts as useful

The primary gain is at least **one percentage point** in timely genuine bytes divided by original genuine demand. For example, 70% to 71% qualifies on the primary outcome. A decline in any applicable safeguard rejects that gain. The four safeguards are ordinary delivery on actively compromised UEs, harmful delivery, congestion frequency and the mean timely genuine fraction of the weakest tenth of active UEs. Higher is better for ordinary and weakest-user service. Lower is better for harmful delivery and congestion. A gain with unchanged harmful delivery is service protection, with no demonstrated reduction in harmful traffic.

We also check 0.5 and 2 points. The floor on each individual comparison is strict, with only floating-point tolerance. A tiny adverse difference can fail a guard. A failed guard is a screening result, not evidence of a statistically significant loss. Harmful demand absent means a separate service check with congestion and weakest-user safeguards. An unknown ratio stays blank. Whole-run stress checks use **95% of interactive UDP/5001 replies within 200 ms over rolling ten-second windows**, a different endpoint from timely UDP/5000 bytes.

### Fair comparison and uncertainty

The [local protocol](protocol.md) and source hashes were recorded before collection. This is an internal development study. Eight independent seed families each supply four conditions and five reruns. Each episode lasts 19 seconds plus 2 seconds for drain. The ordinary target load setting is 6 Mbps at 10 Mbps and 14 Mbps at 20 Mbps. The 20 Mbps condition changes demand too. The responsive crowd reuses the distributed demand stream of the mixed cases and omits their extra busy stream. [Input checks](evidence/families.csv) compare those shared components explicitly.

The runs restart from zero with identical inputs within each group. We check the realized history, command prefix, token balances and network events through the pre-installation period. This is paired simulation with common random inputs. Hidden simulator state is not cloned. The [run ledger](evidence/runs.csv) includes ACKs, TCP progress, probe outcomes, radio measurements and overhead. Per-cell radio samples and paths stay with the full replay. The edge controller has no radio scheduler authority or production 5G control-plane integration. Same-flow traffic can remain indistinguishable, and complete synthetic messages can include unwanted ones. Endpoint reports assume trustworthy instrumentation.

For the exploratory rule comparison, hold out **all four conditions of one seed together**. On the other seeds choose either one fixed budget or a budget per load bin using the preceding aggregate target ingress divided by link capacity, split at 1.2. A useful change scores +1. Any guard regression or a genuine loss of at least one point scores −1. Otherwise it scores zero. Average within seed first. Sparse bins with fewer than three training seeds revert to 80%. Ties prefer 80%, then a smaller change, then the lower budget. Offline labels score training outcomes and held-out comparisons only.

The seed is the independent unit. Report every planned group, including missed opportunities. Descriptive percentile ranges use 10,000 resamples of seed means with predictions fixed. Overlapping training folds, few seeds, multiple comparisons and hindsight search limit inference. The pilot cannot demonstrate deployment safety, convergence, algorithm superiority or service guarantees. Seeds 300–309 remain reserved.

## Reproduce

Use the sibling Python repository with the [pinned environment](../phase4/README.md#reproduce). The simulator uses the same instrumented source as Phase 6B.4. Build once if the image is missing. The runner checks the simulator files inside the image and records the image ID.

```bash
./simulate build Phase6B4
./simulate phase6c1 --jobs 2
./simulate phase6c1 --pilot --jobs 6
```

The first run after the build is a separate five-arm smoke test using seed 7. Each invocation prints its own directory. The pilot normally verifies all 160 runs after collection. To separate collection and analysis, append `--collect-only` to the pilot command. Resume only with the original image and registered source. Replace the sample paths below with the printed directories. Replaying a completed study requires no Docker access. The publisher expects a fresh destination.

```bash
./simulate phase6c1 --resume results/phase6c1-XXXXXXXX --jobs 6
./simulate phase6c1 --analyze results/phase6c1-XXXXXXXX --jobs 4
python3 -B -m phase6c1.publish results/phase6c1-XXXXXXXX/analysis-XXXXXXXX results/report6c1
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m unittest discover)
```

The [registry](evidence/registry.json) records the source, analysis, raw file inventory and report digests. Use the file hashes alongside both Git revisions because earlier phases also have local changes. Raw records stay under the ignored results directory. Wall time, memory and file metadata can vary on fresh simulations.
