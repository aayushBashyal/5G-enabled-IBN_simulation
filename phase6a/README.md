# Phase 6A · Can a policy learn from the live network?

**Sajilo bhasa ma** — Python le harek second network ko haalat herchha. Kun limit lagauna milchha bhanera safety check hunchha. Simu5G le tyo decision lagu garchha. Ani user ko reply, UDP ra file transfer kasto bhayo bhanera napchhau.

**24 development runs passed the replay checks.** The simulator supports live decisions. There was no RL training. Two issues remain before training at scale. A policy can infer some elapsed time, and a better observable score can coexist with worse genuine service.

[Run results](evidence/runs.csv) · [Four matched comparisons](evidence/paired.csv) · [Decision records](evidence/coverage.csv) · [Clock checks](evidence/clock.csv) · [Versions and hashes](evidence/registry.json)

## One decision, two outcomes

In seed 7 with the same flow, both controllers saw the same network at 4.000 s. The Phase 5 rule recalculated flow shares. The random policy held the previous limits. Both commands took effect at 4.005 s. Until then, the old rules denied 2,678 bytes in both runs.

| During [4, 5) | Recalculate flow shares | Hold |
|---|---:|---:|
| Mean queue in packets | 4.89 | 4.00 |
| Genuine UDP delivered within 200 ms out of 265,886 requested bytes | 235,918 | 228,665 |
| Equal-weight score, available at 6 s | 0.571 | 0.594 |

Holding earned more reward even though fewer genuine bytes arrived on time. The score also values replies, TCP progress and avoiding rule changes. An agent cannot see which bytes were genuine. This is one observed trade-off. Across all four pairs, the first different command changed next-second queue area or drops in three.

## What the 24 runs found

**Normal traffic can miss the target.** Each row pools 1,500 interactive requests across the same two 15 s development seeds, with 50 clients per second. The target is 95% within 200 ms in each full rolling ten-second window.

| Normal control | On time | Failed windows | Return path p95 per seed |
|---|---:|---:|---:|
| 10 Mbps with TCP uploads | 1,327 / 1,500 (88.47%) | 12 / 12 | 663, 937 ms |
| 20 Mbps with the same workload | 1,476 / 1,500 (98.40%) | 0 / 12 | 13, 14 ms |
| 10 Mbps with uploads deferred past the run | 1,488 / 1,500 (99.20%) | 0 / 12 | 8, 14 ms |

None installed limits. At 10 Mbps with uploads, 171 replies were late and two were missing. Only 20 of the late requests had already crossed 200 ms by server arrival. Return time is measured from server receipt to client reply, including server processing, among replies received. These checks implicate shared workload and the return path. They do not locate one specific queue or establish 20 Mbps as a universal requirement. Deferring TCP removes a service, so this is a diagnostic only. The separate constrained-radio case delivered 46.4% of replies on time with zero meters. An edge controller downstream of the UPF cannot undo upstream delay.

**How much practice is actually available?**

| Check across the 24 runs | Decisions |
|---|---:|
| All one-second decision opportunities | 482 |
| At least two permitted mode names | 255 |
| At least two different rate vectors | 210 |
| Complete policy view, including single choices | 388 |
| Complete view with a choice | 167 |
| Scored transitions, including single choices | 340 |
| Scored transitions with a choice | 152 |

Different rate vectors are an upper bound on different packet outcomes. Of 477 acknowledged commands, 173 installed nonzero limits and 158 denied at least one packet. Five simulated telemetry faults caused abstention. In the archived Phase 5 pilot, 163 of 264 decisions had multiple names but only 105 had different vectors. We now collapse exact duplicates before sampling.

**Rule versus random.** We paired each seed and layout on workload, application plans, authority, control delay and observation prefix through the first different command. The rule scored higher in three pairs. Changing weights did not reverse any pair's ranking. In all four pairs, random choice preserved more ordinary traffic from actively compromised devices and also delivered more harmful traffic. In seed 7 same-flow, the observable UDP delivery proxy rose 0.80 percentage points while timely genuine demand served fell 0.63 points on matched scored seconds. Only two seeds are independent. Random choice tests the environment, and cannot establish how well RL would work.

**Time shortcut.** A ridge regression with penalty 1 guessed elapsed seconds from the three frames and mask. It fitted on one seed and tested on the other, then reversed the split. Each test used 45 views at seconds 6–14 across normal, faster, deferred, responsive crowd and matched control runs. We omitted the identical purpose twin and unmatched fixtures. Mean absolute error fell from 2.22 s for the training median to 2.01 s for the full view on both folds. Removing TCP alone left about 2.03 and 2.01 s. Mask alone scored 2.30 and 2.27 s. These exploratory checks detect possible time cues, not whether a trained policy exploits them. Windows overlap. The two folds provide limited evidence.

## What crosses the policy boundary

The [Phase 5 constrained partially observable model](../phase5/README.md#cpomdp-for-the-learning-stage) still applies. Radio state, future demand and in-flight service are only partly observed. Three frames approximate memory. They do not prove a Markov state.

1. Simu5G advances to second t. The policy sees three complete frames of 20 bounded values and a four-bit action mask. Each frame covers load, peak and median session demand, active fraction, existing restrictions and caps, queue, drops, rule lifetime, intent budget and target, recent reply/UDP/TCP service, TCP presence, and the previous authorized mode with its validity bit. Identity is used for routing only. There is no seed, absolute time, role, scenario, future workload or Phase 4 risk score in the view.
2. The [Phase 5 gate](../phase5/README.md#how-a-request-becomes-a-rule) checks local pressure, bindings, pending commands, authorization and expiry. New allocation is session-first. A second flow earns no extra share. The choices in mask order are release, one bounded hold, session share and flow share inside each session. Duplicate vectors prefer release, session, flow, then hold. Rate parameters come from the allocator. The policy cannot block a UE or write a rate. The frozen rule retains its original mode names.
3. The simulator applies acknowledged changes and keeps prior rules until replacement or expiry. The policy receives its next view at t+1. The score for the service interval [t,t+1) matures at t+2. At t the newest service report covers [t−2,t−1). The score includes the interval before installation. The audit splits ingress payload and denied bytes at the ACK to expose this carryover. It cannot assign all service changes to one action.
4. In the adjacent Python checkout, `ibn.env6a.SimuEnv.reset(conn)` attaches a fresh simulation socket. `step(mode)` returns the next immutable view, a list of newly mature records and a horizon flag. `step(None)` uses the baseline or abstains. `ibn.live6a.rollout` calls a policy with the view alone. The rule handles warm-up until the seeded start at seconds 4–6 and three complete frames. Invalid reports clear history. An illegal policy request raises an error before transmission.
5. Per-run `commands.jsonl`, `ack.jsonl`, `feedback.jsonl` and `steps.jsonl` retain requests, authorized actions, installation times, service cohorts and transitions. A score requires valid views at t, t+1 and t+2 under the same version, an ACK before t+1 and matching active limits. Unusable records remain null. The final two decisions have no online score even though the final reports drain for audit. The final decision is time-truncated. No simulated terminal failure is inferred. A future learner must handle censoring explicitly. The audit files contain private evaluation fields and must never be fed directly to a policy.

## Reward and safety

For a valid step the primary utility is the mean of available service terms. Each term ranges from zero to one.

- **Interactive** uses replies within 200 ms divided by all due requests.
- **UDP** uses timely target payload divided by actually sent target payload within each sending session, averaged equally across sessions. It includes all traffic purposes. Unsent demand and idle sessions are absent. No sending sessions means no usable view.
- **TCP** uses bytes delivered in the second divided by total file size for each file open or opened during that second, then averages over eligible files. A stalled open upload receives zero. No open file means the term is omitted and weights renormalized. This occurred in 20 of 340 scored steps. Completion, file size and changing eligibility can affect the comparison.

Subtract 0.10 times queue pressure, 0.05 times the next restricted-session fraction and 0.02 for a changed active rate vector. Queue pressure is mean occupancy divided by 50 plus one for any drop, clipped to one. Sensitivity uses weights 3:1:1, 1:3:1 and 1:1:3 on the same observations without refitting. The 95% stress target remains a separate constraint. An attractive score cannot waive it.

The pilot assumes trusted, synchronized application reports via local IPC. Source counters and timely receipts are checked against the packet trace. TCP receiver deltas are checked against simulated file scalars. This is a simulation instrument. In deployment, trusted reporting, delay, tampering, unavailable endpoints and privacy would need validation. No production 5G core, authenticated reporting service or guaranteed bandwidth is claimed.

## Reproduce

Keep the two repositories side by side and follow the [Python setup](../phase4/README.md#reproduce). The pilot clock probe uses pinned NumPy. Run from the simulation repository.

```bash
./simulate build Phase6A
./simulate phase6a
./simulate phase6a --pilot --jobs 4
```

The first run is a separate 12 s smoke check. The pilot uses development seeds 0 and 7 only. Each seed has four mixed runs crossing same/separate layouts and rule/uniform choice (20 s for seed 0, 24 s for seed 7), three 15 s crowd or purpose controls, three 15 s normal controls, one 15 s radio or telemetry check and one 60 s speed check. Speed uses latency for seed 0 and continuity for seed 7. These two runs cannot isolate an intent effect. The control twin and its differently labelled partner produced identical packets, feedback, requests to the gateway and transitions for each seed. Final test seeds 300–309 remain untouched.

For a cached Phase 3B toolchain, the recorded build used `docker build --network none -f phase4b/Dockerfile.local -t 5g-enabled-ibn-simulation:phase6a .` instead of a full build. The launcher checks sources and records image and controller hashes. To split simulation and audit, append `--simulate-only` to the pilot command. Replace the paths below with the printed directories. Publishing requires a new destination.

```bash
./simulate phase6a --analyze results/phase6a-XXXXXXXX
python3 -B -m phase4c.publish results/phase6a-XXXXXXXX/analysis-XXXXXXXX results/phase6a-report
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && .venv/bin/python -B -m unittest discover)
```

For the optional archived Phase 5 count, run `.venv/bin/python -B -m ibn.menu6a /absolute/path/to/phase5-pilot` inside the code checkout with the original allocator. The simulation repository retains only compact evidence in versionable files. Reanalysis of this pilot produced byte-identical tables and provenance. A new simulation records fresh timing and resource measurements.

**Reading the tables.** In `paired.csv`, differences are uniform minus rule. Reward and matched deltas use the common scored seconds. Other service outcomes use the whole run. Genuine delivery uses original demand including source omissions. Compromised ordinary delivery counts eventual delivery while the sender was active in the labelled cohort. `coverage.csv` uses one row per decision, including baseline and abstention. Empty values indicate ineligible or unavailable measurements. In `runs.csv`, memory is controller peak RSS, socket bytes are application messages and raw bytes are local log sizes. The two 60 s runs took 103.6 and 107.4 wall seconds with up to four concurrent workers, recorded 39.3 and 37.8 MB and supplied 24 and 27 scored choices. These figures exclude model fitting.

## Before Phase 6B training

- Vary warm-up and workload timing independently of seed and episode length. Test shifted schedules on new development seeds and compare against a time-only policy. The observed timing signal survived removal of TCP.
- Audit missed genuine demand, the worst-served sessions and ordinary traffic from compromised users alongside reward. Cover cases with and without active TCP. Keep the hidden labels outside training.
- Retain both congested and service-feasible controls. Check that a policy can improve outcomes where the gateway has leverage. Predefine the training budget, split, discount, censored-step treatment and matched baseline comparisons before fitting.
