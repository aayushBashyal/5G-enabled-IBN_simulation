# Phase 4B · Should the network keep a limit or release it?

**Sajilo bhasa ma** — queue khali dekhera turuntai limit hatauda congestion feri aauna sakchha. Tara limit dherai ber rakhe compromised phone ko genuine traffic pani rokinchha. Hamile same situation bata duita simulation chalaera dubai effect napyau.

## The main result

Four development seeds, three queue transitions and two actions gave 24 runs. A pair qualifies only when there is already a limit, no pending install, three completed observations and the requested pressure transition. Seed 1 had no eligible rising transition. We kept that pair in the [ledger](evidence/pairs.csv) as absent.

| During the next second | Keep existing limits | Release limits | Eligible pairs |
|---|---:|---:|---:|
| Queue under pressure | 4/11 | 10/11 | 11 |
| Interactive replies within 200 ms | 92.00% | 84.73% | 11 |
| Timely genuine UDP payload / original genuine demand | 71.43% | 70.18% | 11 |
| Ordinary delivery on actively compromised devices | 42.66% | 63.07% | 9 |
| Attack bytes delivered per decision window | 415,291 | 634,959 | 11 |

These are equal-pair means. Only four workload families are independent. Two timing windows had no eligible ordinary traffic on an active compromised device. A missing denominator stays blank. [Seed-level results](evidence/effects.csv) give equal-seed differences too. On release, timely replies changed by −7.33 percentage points and compromised-device ordinary delivery by +20.32 points with equal seed weights.

**What changed after three seconds?** Both arms returned to the same adaptive rule after one decision. Timely replies averaged 91.64% with keep and 90.30% with release over three seconds. Their gap shrank. The ordinary delivery difference remained about 10.78 points in favour of release. These observations support measuring both costs in future policies. They do not establish the optimal action.

### What exactly was matched?

- A matched pair has the same workload, randomized source assignments, feedback rules, upload plan, socket bindings, network seed, delay schedule and configuration. We run the simulator twice. Identical command histories, active limits, pending counts, queue observations and every bucket's credit and last update are checked through the branch point. Simulator-internal random state is not checkpointed. Feedback and radio scheduling can diverge after the change.
- Each decision uses the last completed second. Pressure means at least one target queue drop or at least 25 packets on time average. Rising means clear → pressure, sustained means pressure → pressure and clearing means pressure → clear. Use the first eligible transition in each run. The selector sees no role, event schedule or remaining episode length.
- Keep renews the **actual current** session and child meter rates. Release clears them all for this protected UDP service. Neither action targets known attackers. Both are issued at the same simulated time, checked for installation before the next decision and compared over [t,t+1) and [t,t+3). This includes actuation delay. The arrival or delivery of traffic generated earlier may affect the queue. Payload outcomes follow packets generated inside the interval through the two-second drain.
- We separately record pre-limit demand, admitted traffic, receiver service, denials and missing evidence. Genuine delivery includes feedback-suppressed demand in its denominator. Ordinary delivery on compromised devices uses sent ordinary bytes during the exact simulated active intervals. The controller never sees these labels. The pressure outcome in three-second rows counts pressured seconds.
- The delivery bounds in [pairs.csv](evidence/pairs.csv) conservatively allow unresolved genuine bytes to be delivered later. The one-second delivery ranking survives this worst-case check for 8 of 11 pairs. Withhold a directional conclusion for the other three. All results are pilot observations.

## What the risk score learned

We reused the [54 Phase 3B runs](../phase3b/README.md) and the [64 Phase 4 PASS runs](../phase4/README.md). PASS means no new restriction. We reconstructed pre-meter rates from ingress records and checked post-meter queue input separately. A model that predicts congestion under PASS can look wrong after a successful intervention.

| Mixed, separate flows, active parent cap | Mean forecast | Observed next overload | Brier, lower is better |
|---|---:|---:|---:|
| Frozen PASS model, flow policy, 500 UE-seconds | 42.82% | 4.20% | 0.21270 |
| History refit on controlled runs, flow policy | 2.88% | 4.20% | 0.03201 |
| History plus numeric action context, flow policy | 2.16% | 4.20% | 0.03314 |
| Frozen PASS model, session policy, 501 UE-seconds | 43.62% | 1.20% | 0.22722 |

[Replay table](evidence/risk.csv) · [Feature comparisons](evidence/ablation.csv) · [Clock checks](evidence/clock.csv) · [Calibration by policy](evidence/calibration.csv) · [Threshold sensitivity](evidence/thresholds.csv)

The calibration and threshold files pool the two layouts and all three scenarios from the 54-run archive. They count UE-seconds, including both members of purpose twins. The identical twins provide a leakage check and carry duplicate observations. Do not treat these rows as independent samples or compare their pooled prevalence directly with the narrower table above. Bins are fixed ten-percentage-point intervals. The final bin includes 1.0. The threshold files count next-second overload events under the recorded policy. Changing the threshold offline does not simulate changing the policy.

![Calibration across both layouts for 2,699 UE-seconds with active limits](evidence/reliability.svg)

In the pooled flow-policy comparison, the frozen model averaged **54.75%** risk for 1,408 forecasts in the 50–60% bin. Only 12 of these observations had overload in the next second. Raising the alert threshold from 0.50 to 0.60 reduced false alarms from 1,587 to 191 and missed 22 of 33 overload events, up from 10. Many high-score bins for the refitted models contain only a handful of observations. Their probability quality at high risk is still uncertain.

Refits leave out one complete seed family at a time, including every policy, layout and purpose twin. Refit exposure is different from PASS training. Compare the two refits to isolate the value of the extra six cap fields. These describe active and requested caps available at decision time. There was no consistent extra gain from those fields. All 21 positive capped flow observations in the mixed separate subset came from seed 2. A forecast under observed actions cannot tell us what would have happened after a different action.

**Rate shortcut.** The PASS pilot Brier score was 0.01529 with rate alone, 0.01196 with a snapshot and 0.00857 with three seconds of history. Removing the current rate alone yielded 0.00858. Removing rates, shares, excess and their derivatives together yielded 0.01665. The remaining flow-count and queue features can still correlate with load. This result gives no evidence of identifying malicious intent.

**Clock shortcut.** Clock-only Brier was 0.02519 versus 0.02492 for a constant prior. The same frozen forecasts were recovered after history filled for 18 seeded delayed starts across six 15-second runs. The earlier [clock probe](../phase4/README.md#can-the-model-use-a-clock-shortcut) still found some indirect timing information. Replay checks do not certify freedom from all future shortcuts. No final test seeds were opened.

### Does using the forecast actually help?

A separate 12-run experiment used development seed 7 outside the action model's three fitting seeds. It compared the same allocator alone, with the frozen score and with the action-aware score. After warm-up, a score below 0.5 vetoes a proposed cap. The action-aware model here receives a candidate release request. This is a heuristic, without causal calibration for an unobserved action. The first two windows use the ordinary adaptive allocator. The threshold sweep in the replay output is diagnostic and includes 0.60.

| Mixed, 20 seconds | Timely genuine demand | Compromised ordinary delivery | Attack demand delivered |
|---|---:|---:|---:|
| Adaptive rule alone | 70.86% | 59.32% | 53.89% |
| Frozen score gate | 72.88% | 65.52% | 57.31% |
| Action-aware gate | 71.06% | 65.55% | 60.97% |

Both gates let more attack traffic through. The [full rows](evidence/runs.csv) include the genuine crowd and responsive flash checks. **Keep the no-score controller as a mandatory baseline.** A high overload score alone cannot authorize a block. Future comparison needs a matched harm or attack-reduction budget and more independent families.

## What was implemented

| Weakness | Implementation and observed limit |
|---|---|
| Two UEs can share a port | [Gate4B](../src/Gate4B.h) scopes IPv4 sessions to one managed pre-NAT domain and the target UDP service. Source address and port identify a child inside a valid session. All users deliberately reuse the same port set. Swapping numeric ports preserved actions and delivery. The 1, 2 and 3 socket cases and 25, 50 and 100 devices ran. Legacy 16-feature scoring is restricted to its trained two-socket, 8 Mbps profile. |
| A new flow or old session could escape control | A bounded lookup keeps unknown children under the parent meter. In the dedicated identity run, 4,990,426 bytes from unregistered children were policed. Active meters expired at 5.05 s in a separate test. The 5.10 s delayed command was rejected. Once the binding expires the gateway abstains from device-specific control. There is no address reassignment or multiple-session identity provider in this simulator. |
| An ACK may hide a failed or obsolete rule | Observation, exchange, inference and install wall times are separate from simulated actuation. Synthetic 5, 20, 50 and 100 ms delays are sampled by seed. Commands can remain pending across decisions. Two late or superseded commands were rejected in the fault test. Four receiver-side missing, stale, duplicate or reordered observation fixtures caused abstention and history reset. These are controlled fault injections, not a network transport benchmark. |
| Loss before the gateway | [PacketAudit](../src/PacketAudit.cc) joins application send, gNB uplink queue departure, UPF external departure, router ingress, policing, queue and receiver using offline keys. The historical missing 5.82% cannot be localized retroactively. In the new intervention collection 64,803 of 1,233,201 sent target UDP packets were absent at gNB egress. Across those 24 runs another 613 payload bytes were unresolved between gNB and UPF, zero between UPF and edge, and 5,678 after queue admission excluding known drops. A missing gNB event does not distinguish radio loss, buffering and incomplete drain. |
| Payload rate differs from line usage | The trace separates UDP payload, IP size, encapsulated gNB bytes and target PPP departures. Interface accounting adds the pinned INET PPP framing of seven bytes to each dequeued IP packet. Throughput includes UDP, probe traffic and remaining IP traffic separately. TCP file completions, repeated sequence starts and incomplete files remain separate from UDP accounting. Application packets never stand in for MAC attempts. Fragmented target UDP is outside the profile and fails explicitly. |
| A cap cannot reserve service | [SourceRoundRobin](../src/Service4B.cc) is a work-conserving packet scheduler with shared 50-packet tail drop and per-source FIFO order. It rotates across queued source addresses, including TCP. This is packet fairness and does not guarantee equal bytes. The existing 128 kbps lower cap bound and 8 Mbps reference UDP budget are policy settings. No bandwidth reservation or aggregate guarantee is made. |
| A delivered packet may arrive too late | Every device sends one staggered 128 B probe per second over a separate UDP destination and waits for a simulated reverse-path response. The protected UDP meter only targets port 5000. Probes use 5001 and share the queue, so they measure collateral service. A separate client log counts missing and late replies. The 95% within 200 ms over ten seconds fixture failed all six full windows in the normal check. All 750 requests eventually returned, 86 late. Keep this target visibly unmet. |
| Heavy genuine and harmful demand can look identical | All [12 control checks](evidence/controls.csv) passed, including UDP purpose twins, socket swaps, matched aggregate UDP demand and bounded TCP purpose twins. Identical observations imply identical decisions. Numeric ports, packet names, identity keys, workload purpose, absolute time and future counters are excluded from predictor features. |

### 5G scope and application realism

The real enforcement point in the simulation is the router's IPv4 forward hook after the UPF. It protects the downstream service link. It cannot reclaim resources already used on the uplink. The session map is provisioned from simulated network assignments for one epoch. There is no assumption that an N6 packet carries an operator session ID or QFI. No PFCP or RAN scheduling authority, deployed data feed, physical network or standards conformance has been demonstrated.

- **Radio and mobility.** The two-cell [handover fixture](../simulations/networks/Phase4BHandover.ned) uses Simu5G's peer links and serving-cell vectors. Four serving-cell changes occurred during mixed demand and four during the matched ordinary mobility check. Two further mixed changes were in drain. [Handover rows](evidence/handovers.csv) report ordinary packets and restriction time within ±0.5 s. No ordinary packet in those event windows was denied by a meter. Small coverage limits the conclusion.
- **Placement.** The access-stress run used six configured bands with a 100 Mbps edge. No target queue pressure or policing occurred, yet only 379/750 probe replies arrived within 200 ms. The [radio diagnostic](evidence/radio.csv) uses measured gNB uplink block allocation from completed MAC windows, checked against native means. Of 30 cell-seconds, 21 crossed 70% allocation, one crossed 80% and none crossed 90%. Threshold choice matters. The advisory is offline. It adds evidence of high allocation when the edge sees no pressure. It does not change enforcement or diagnose every radio failure.
- **Scale.** The matched-demand checks preserve aggregate UDP generation times, sizes and purposes. Per-device probes still scale with population, TCP endpoints change, and actual sends can diverge with feedback. Other arms retain the per-device ordinary UDP process. One-cell, uneven association, changed edge rates, mobility, distributed, intermittent and sustained demand are individual sensitivity checks. The six-band plus 6 Mbps case showed no local pressure, so a separate 18-band plus 6 Mbps case was measured as well.
- **Application reference.** Four clients in two extra runs send a periodic uplink stream following the viewer-pose parameters from [3GPP TR 26.926 §5.9.2](https://www.etsi.org/deliver/etsi_tr/126900_126999/126926/18.02.00_60/tr_126926v180200p.pdf#page=35). Each 100-byte IP packet has 60 B of modeled content, 12 B of application framing, 8 B UDP and 20 B IPv4. The audit verifies 10 ms spacing and 6,000 packets per run. Only 7/6,000 normal and 20/6,000 mixed packets arrived within 10 ms. This setup cannot back a low-latency XR guarantee. This reference component does not validate all synthetic traffic or implement an XR stack.
- **TCP scope.** Twelve finite 500,000 B uploads per run are paired under two offline purpose assignments and two queue disciplines. Requested and redundant workloads yield identical behavior within each discipline. FIFO completed 0/12 and round robin completed 5/12 by the end of the drain. The exercise validates a second transport load and the cost of scheduling. It cannot establish a general TCP attack defence. The main claim remains bounded UDP overload mitigation.

### What the controller can actually use

| Signal or action | Owner, units and timing in this experiment | Condition for a deployment claim |
|---|---|---|
| Session and flow identity | The simulator provisions the gateway with a unique source IPv4 address, service and bounded port list for one epoch. The controller receives slots and a validity flag. | Obtain authorized, scoped, time-limited session bindings before NAT. Verify expiry and reassignment. Disable individual control when the binding is ambiguous. |
| Existing load and queue | Each second the gateway closes counters for pre-meter UDP payload bits per second, queue packet-nanoseconds and drops on the shared service link. | Verify equivalent counters at the managed bottleneck and record delivery age. A server cannot reconstruct every offered packet. |
| Current limits and pending updates | Gateway returns active rates in bits per second, remaining lifetime in ns and pending count. A local socket carries commands and acknowledgements. | Measure real report and installation delays. Validate authorized changes, effective counters, expiry and rollback. An acknowledgement alone gives no evidence of protection. |
| Useful replies | Client and server log request IDs and simulated times. Offline scoring waits for the reply deadline. | Trusted client reports are needed to include requests that never arrive. Missing client telemetry prevents verification of the objective. |
| Radio context | The simulator records gNB block allocation and serving-cell events. These are offline diagnostics. | Establish a permitted radio data source, update cadence and delay before using it in a policy. Edge control has no uplink scheduling authority. |
| Purpose, path and harm | Only the evaluator joins packet identities, demand, attack intervals and compromised-device service. | Exclude all such labels from decisions. An indistinguishable packet in a shared flow has no proven application-level separation. |

The [cell table](evidence/cells.csv) groups packets by the gNB that forwarded them. Delay is from application send to receive. Its 95th percentile uses the nearest rank among **delivered genuine target UDP packets**. Read it together with the received, timely and gNB counts. Packets missing before gNB egress have no observed cell in this table. For example, with radio stress alone, the two cells had 5,660 ms and 1,017 ms tail delays even though the local service queue showed no pressure.

The [control cost table](evidence/costs.csv) separates host runtime, peak controller memory, socket message bytes, command outcomes and host timing. Each per-run 95th percentile uses nearest rank. Exchange includes Python processing. Installation timing covers acknowledged commands only. A successful clear can have zero active meters. A meter can be installed without seeing or denying any packets. The timings reflect local host load and concurrent simulation jobs. They do not measure a deployed control link.

## Reproduce

Keep both repositories side by side. Use the [pinned Phase 4 environment](../phase4/README.md#reproduce) in the Python checkout. Build a separate image in the simulation checkout. The standard build uses the root Dockerfile. For an existing pinned Phase 3B image, the offline build below reuses its toolchain. Use one build method and keep the tag stable for the entire run.

```bash
./simulate build Phase4B
# Offline option if the Phase 3B toolchain is already installed
docker build --network none -f phase4b/Dockerfile.local -t 5g-enabled-ibn-simulation:phase4b .
```

The following commands use isolated Docker networking. Each experiment gets a new directory and prints an analysis path. Defaults use development seeds 0, 1, 2 and 7 only. The 81 rows consist of 24 interventions, 28 engineering checks, 12 score comparisons, 6 radio, 8 extension and 3 identity checks. They reuse demand and include negative controls. They are not 81 independent repetitions.

```bash
./simulate phase4b                         # one 12 s smoke test
./simulate phase4b --pilot --jobs 4        # 24 runs, 30 s each
./simulate phase4b --checks --jobs 4       # 28 runs, 15 s each
./simulate phase4b --identity --jobs 3     # 3 runs, 12 s each
./simulate phase4b --radio --jobs 3        # 6 runs, 15 s each
./simulate phase4b --extensions --jobs 4   # 8 runs, 15 s each
```

For the score comparison, point P3 and P4 to complete original pilots with their verified analysis folders. If absent, first follow the [Phase 3B](../phase3b/README.md#reproduce-the-pilot) and [Phase 4](../phase4/README.md#reproduce) instructions. Frozen historical artifacts use the original image and source hashes. The later Phase 4B image has its own identity.

```bash
P3=results/Phase3B-XXXXXXXX
P4=results/Phase4-XXXXXXXX
./simulate phase4b --replay "$P3" "$P4"
REPLAY=results/Replay4B-XXXXXXXX
./simulate phase4b --scores --models "$P4" "$REPLAY" --jobs 4
./simulate phase4b --analyze results/Phase4B-pilot-XXXXXXXX --jobs 4
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && .venv/bin/python -B -m unittest discover)
```

Replace placeholder folders with the paths printed by the corresponding command. Use `--simulate-only` to defer analysis. Analysis checks the plan and input hashes, reconstructs token balances and queue occupancy, verifies proposal outcomes, and refuses missing, failed or inconsistent runs. Every analysis writes a new folder. Repeated runs are separate attempts.

**Reading the data.** Start with [runs.csv](evidence/runs.csv), [effects.csv](evidence/effects.csv) and [registry.json](evidence/registry.json). Raw runs stay in the ignored results directory. Each has a manifest, input hashes, independent purpose labels, control records, effective rules, packet and service traces. Analysis separates application send cohorts from ingress and queue event time. A blank ratio means no eligible denominator. The separate Python checkout provides `python -m ibn.report4b REPLAY NEW_OUTPUT PILOT_ANALYSIS CHECKS_ANALYSIS SCORES_ANALYSIS RADIO_ANALYSIS EXTENSIONS_ANALYSIS IDENTITY_ANALYSIS` to rebuild the compact tables from the six verified folders. Supply absolute paths when working from the other checkout.

**Verification record.** The study used the offline build. The identity fixture was added on a later image. The final smoke test reproduced the original smoke packet, token, receiver and boundary files byte for byte. The five-second Phase 1 reference returned 2,060 target and 270 background packets. Six historical Phase 3B normal runs matched their saved packet, ingress, link, rule and TCP queue logs. Incomplete development attempts during an image rebuild and a score-contract correction were excluded as whole batches and preserved separately. The earlier observation-only, intervention and identity profiles are distinguished by hashes. No final evaluation seeds 300–309 were used.

## Decision for Phase 5

Carry forward separate objectives for interactive deadlines, compromised-device ordinary traffic, unrelated genuine traffic and restriction exposure. Require an explicit infeasible or unknown state. Keep risk optional and report the no-score allocator alongside any learned controller. Deployment still needs an authorized session feed, calibrated delay measurements, trustworthy service telemetry and a separate software-core validation. This study has no RL training or automatic production action.
