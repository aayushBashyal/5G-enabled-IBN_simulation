# 5G-enabled IBN ma RL le genuine service kati bachauchha?

**Research plan after Phase 4 · 23 December 2026 · Proposed, for discussion**

**Mukhya decision** — Phase 4B ma observability ra enforcement milau. Phase 5 ma intent, safety ra strong non-learning controller banau. Phase 6 ma matra RL lai live simulation bhitra decision lina deu. Phase 7 ma frozen comparison ra isolated 5G core check gara. Phase 8 ma evidence bata manuscript rebuild gara.

**Research question.** In a 5G uplink carrying a mixture of ordinary and harmful demand, can an intent-constrained policy reduce service disruption and attack payload reaching a protected data-network service, while limiting collateral damage to heavy genuine users and ordinary traffic from compromised devices?

**Easy meaning.** Eutai phone bata genuine ra harmful traffic aauchha. Operator le phone ko niyat dekhna sakdaina. Congestion kaha chha, service kati bigreko chha ra kun action allowed chha bhanne herera decision linchha. Policy ko success genuine service le dekhauchha. Aggregate traffic ghateko matra le pugdaina.

Scope is defensive experimentation inside isolated simulators and an authorized lab. The threat is service-impacting user-plane overload from connected UEs. The primary actuator controls an operator-managed data-network edge downstream of the UPF. Signalling storms, RF interference attacks, arbitrary Internet DDoS, production deployment and preventing all radio resource consumption are outside the claim. Original reviewer numbering below follows the [combined reports](review/Comments-Reviewers%20%282%29.docx). Reviewer 3 is excluded as requested.

## Ek minute ma plan

| Aba k garne? | Sajilo example | Kasto evidence chahinchha? |
|---|---|---|
| [4B · Measurement](#phase4b) | Limit hatayo bhane congestion feri aauchha ki aaudaina? | Ustai history bata euta run ma limit rakhne, arko ma hataune |
| [5 · IBN](#phase5) | Operator le call smooth rakhna bhanchha, arko service lai pani minimum chahinchha | Capacity napugda conflict dekhaune. Pugda rule lagayera result napne |
| [6 · RL](#phase6) | Aile limit garda 3 second pachhi genuine service ramro hunchha ki jhan bigrinchha? | Same information paune strong rule lai RL le jitnu parchha |
| [7 · Fair evaluation](#phase7) | Naya users, mobility, load ra delayed commands ma kaam garchha? | Unseen runs, paired uncertainty ra isolated 5G core check |
| [8 · Revision](#phase8) | Reviewer le kun result kaha bata aayo bhanera sodhda dekhauna sakinchha? | Harek number ko run ID, code version ra calculation |

Starting point reviewed at simulation `dc8cea1` and Python `550a0ac`. Current pilots use 50 devices, two fixed cells, no active handover, a 10 Mbps target link and a simulated router actuator. They provide a useful controlled reference. The 8 Mbps UDP budget, 25-packet pressure level, one-second observation interval and 20 ms installation delay are experimental settings. None is a 5G requirement.

## 1 · Evidence that should change our design

| Evidence | Interpretation and decision |
|---|---|
| [Phase 3B](phase3b/README.md) mixed pilot, three matched seeds | Separate-flow policing reduced attack delivery from 6.392 to 3.899 Mbps. Ordinary delivery on active sources rose from 41.70% under UE policing to 47.57%, still below 62.91% under PASS. Other UEs went from 92.43% under PASS to 96.81%. Report both cohorts. |
| [Phase 3B](phase3b/README.md) matched genuine crowd | Crowd demand served fell from 68.36% under PASS to 44.85% under separate-flow policing. This is a primary harm test. The difference in mixed genuine goodput versus PASS was +0.061 Mbps, exploratory 95% interval −0.143 to +0.265. A general service benefit has yet to be demonstrated. |
| [Phase 4](phase4/README.md) two unseen pilot seeds | Overload F1 was 0.783. Treating alerts as attack decisions gave precision 53.10%. Identical attack and control traces both alerted in 117 of 170 matched active windows. A model that sees the same inputs must assign the same distribution of actions given the same history and intent. |
| Onset and release | Alerts covered 54.48% of new overload transitions and 92.75% of continuing ones. They persisted on 54.39% of transitions out of overload. Evaluate time to react and time to release separately. |
| Shortcut checks | Within the same run and second, risk ranked UEs at AUC 0.953 and current rate at 0.955. The clock probe retained some time information. Better probabilities can coexist with nearly identical rankings. Repeat the rate-only, snapshot and history ablation with identical model families under a frozen protocol. |

### New exploratory check using saved traces

I replayed the frozen Phase 4 forest on the Phase 3B mixed, separate-flow development runs. No new training or intervention. Each policy has 3 seeds × 56 decisions × 50 UEs. These repeated observations are correlated.

| Logged policy | Mean predicted probability | Observed next overload | Brier against observed outcome | Already capped UE-windows | Mean prediction / observed in that subset |
|---|---:|---:|---:|---:|---:|
| PASS | 4.85% | 5.95% | 0.01670 | 0 | — |
| UE | 4.38% | 1.87% | 0.02241 | 501 | 43.62% / 1.20% |
| Flow | 4.36% | 2.08% | 0.02151 | 500 | 42.82% / 4.20% |

**Limit lagepachhi queue safa huna sakchha.** A successful action can prevent the event that a PASS model predicts. Active caps also select unusual UEs. These numbers cannot tell us what would happen if a cap were removed now, and do not by themselves establish that the predictor is faulty. This is why Phase 4B comes first.

Recount recipe for the saved local runs. Load `results/Phase4-fzdogk5w/analysis/risk.json` with a new `ibn.risk.Observer` for each `results/Phase3B-kxigf5dh/separate/{pass,ue,flow}/{0,1,2}-mixed/commands.jsonl`. Feed each batch in order. At decisions 3–58 inclusive, compare each UE score with `Frame(...).outcome()` from the **following** recorded batch. The active subset uses a nonzero parent cap in the current observation before the new action. Average equally within each policy. This uses a recorded next command even for the final pair. It omits decision 59, whose following measurement is absent. The associated manifests identify the inputs. All 21 next-window overload observations in the 500 already-capped flow windows came from seed 2. Reproduce the check in a versioned analysis command in Phase 4B.

### A quantitative limit for identical traffic

Pair the attack workload and its genuine twin, changing only the **offline purpose label** on the extra packets. Keep intent, topology, observable history and controller randomness matched. Let D₀ and Dπ be the delivered **extra payload** under PASS and a tested policy. When D₀ is positive, the fractional reduction is 1 − Dπ/D₀. If delivered packet traces match across twins, the attack reduction is exactly the matched crowd's extra-payload reduction relative to its PASS baseline. For stochastic policies expect equality in distribution under identical conditions.

For example, a 40% reduction in one twin entails a 40% reduction in the other under this exact pairing. This is a conditional check, not a prediction for unrelated genuine users. It does not make ordinary service on the same device equal to the extra demand. Keep percentages of original demand served separate from reductions relative to PASS. Any claimed selective gain needs a real difference in observable behaviour or authorized context. Report the cost, coverage and trust assumptions of that additional signal.

## 2 · What other researchers already did

This is a targeted comparison of related work, standards and local evidence. It is not an exhaustive priority search. Some entries use the publisher abstract. A related method is motivation for a test, never evidence that our implementation inherits its guarantees.

| Prior work | What it addresses | Decision for this project |
|---|---|---|
| [Liu et al., CAMAD 2018](https://doi.org/10.1109/CAMAD.2018.8514971) and [Simpson et al., direct-control RL](https://mcfelix.me/docs/papers/tnsm-si-2020-rln-dc-ddos-paper.pdf) | Adaptive SDN mitigation and fine-grained control already exist. Simpson et al. study per-flow features and direct packet-control actions. | Compare network-side actions with identical permissions and telemetry. Report the device cost of flow-level control. A new DDQN combination alone is weak novelty. |
| [Khozam et al., NetSoft 2024](https://doi.org/10.1109/NetSoft60951.2024.10588889) and [QoSentry](https://link.springer.com/article/10.1007/s10922-025-09971-8) | QoS-preserving DRL with multiple traffic types and DDQN-based adaptation is prior art. | Add genuine crowd, shared-flow, distinct-flow and delayed-control trials. Compare tail service, recovery and censoring alongside aggregate QoS. |
| [5G-V2X mitigation, CNSM 2023](https://dl.ifip.org/db/conf/cnsm/cnsm2023/1570931750.pdf) and [the authors’ 5G slicing prototype](https://sdr-lab.u-pem.fr/DDoS_slice_attack.html) | They study isolation using restricted slice resources. This requires radio or slice control authority. | Compare the scope of enforcement. Our edge meter cannot move a UE into a slice or allocate PRBs. Include a radio-congestion case where downstream control should abstain. |
| [Javadpour et al., SIRL, TNSM 2023](https://oulurepo.oulu.fi/handle/10024/43263), suggested by R2 | Actor–critic learning selects how to place virtual networks with slice isolation and request acceptance in mind. This is a relevant 5G DDoS defence with authority over resource placement. | Treat isolation as an architectural alternative. Compare the protected resource, blast radius across services and required permissions. Never infer slice isolation from successful rate limiting. |
| [Javadpour et al., TRL-VNE, TNSE 2026](https://ieeexplore.ieee.org/abstract/document/11442735), suggested by R2 | A learned placement decision is followed by a greedy allocator. The authors also check feasibility with Mininet. The task is virtual network embedding. | Borrow the separation between learned choice and deterministic allocation. Test the allocator alone and verify rule installation in a lab. Request acceptance and genuine delivery have different denominators, so their scores cannot be ranked together. |
| [Hasan, Sheltami and Mahmoud, TNSM 2026](https://doi.org/10.1109/TNSM.2026.3701638) | A calibrated risk gate and graded decisions, with sensitivity analysis, already address a major reviewer concern. | Build an independent calibrated rule baseline. Their threat confidence differs from our overload probability. Test whether the gate changes executed actions and reduces harm. |
| [IW-IB-5GNET](https://www.mdpi.com/1424-8220/24/3/783) and [IBN conflict detection and resolution](https://www.sciencedirect.com/science/article/pii/S1389128622004911) | Multi-layer monitoring in an emulated 5G setting and explicit handling of conflicting policies. | Connect intent versions to cross-layer evidence, feasibility, decisions and measured fulfilment. Test infeasible requests and runtime drift. |
| [Groen et al., TRACTOR, ICC 2024](https://genesys-lab.org/tractor) | The authors captured phone application traffic and replayed it through an emulated radio stack with exported KPIs. | Use permitted uplink traces to check benign demand and real counter availability. Their slice labels are unsuitable as attack labels. Their KPI cadence is specific to their setup. |
| [Perdomo et al., Performative Prediction](https://proceedings.mlr.press/v119/perdomo20a.html) | Decisions based on a forecast can change the target distribution. | Separate residual overload under the executed policy from consequences of releasing a restriction. Use controlled simulator branches. |
| [Achiam et al., Constrained Policy Optimization](https://proceedings.mlr.press/v70/achiam17a.html) and [shielding under partial observability](https://ojs.aaai.org/index.php/AAAI/article/download/26723/26495) | Separate performance objectives from constraints and restrict unsafe choices under incomplete information. | Use a deterministic feasibility check plus measured service costs. We do not claim a formally verified shield or a CPO guarantee. |
| [Arp et al., USENIX Security 2022](https://www.usenix.org/conference/usenixsecurity22/presentation/arp) and [Agarwal et al., NeurIPS 2021](https://arxiv.org/abs/2108.13264) | Misleading ML evaluation, data leakage and uncertainty in small RL experiments. | Split by workload family, isolate tuning, use strong controls and show paired uncertainty and individual training runs. |

**Potential contribution to test.** An operator intent determines what can be changed, the controller chooses when to apply or release hierarchical limits under uncertain attribution, and an independent audit measures both service on mixed-use devices and mistakes on indistinguishable genuine crowds. Measure how much value comes from trusted service separation, the allocator, the intent constraints and RL separately. If a simple controller matches RL, publish that boundary and narrow the novelty claim.

## 3 · Architecture we can defend

```text
Operator / tenant → intent intake → scope, feasibility, conflicts → versioned policy
                                         ↓
Service counters + edge queues + authorized 5G context → estimator → controller
                                         ↓                         ↓ proposal
                           assurance ← audit ← verified rule ← safety check
                               ↓                    ↓
                 fulfilment / violation / rollback  edge meter + scheduler

UE → NR gNB → N3 → UPF → N6 → managed data-network edge → service bottleneck
                    ↑                      ↑
                 N4 / SMF             primary actuator
                      ↑
             PCF when applicable
```

This is a **reference deployment mapping**. The [Simu5G topology](simulations/networks/Phase1Network.ned) models a user-plane path with an INET router. The simulation's Python socket implements local research control. Its current router hook is not a PFCP endpoint. [Simu5G’s FAQ](https://simu5g.org/faq) describes the abstraction of signalling. Verify capabilities against our [pinned build](Dockerfile), since the live documentation can differ.

### Who can see and change what?

| Layer | Allowed inputs and actions | Evidence or fallback |
|---|---|---|
| 5G access | Measure per-cell uplink resource use, scheduler backlog, radio quality and retransmissions **only if exported**. Record collection cadence, scope, age and gaps. Treat RAN data as advisory. | Validate each counter and unit against simulator events and an authorized lab exporter. With missing data use unknown status. No assumption of direct scheduler control. |
| Core | Use a short-lived, pseudonymous session binding from an authorized operator integration. A controlled deployment may use a unique pre-NAT UE address/prefix scoped to DNN, routing domain, UPF and validity interval. | Test reassignment, handover, multiple sessions, shared addresses, late and stale mappings. When attribution is ambiguous, apply aggregate service protection only. Report the fraction with usable mappings. |
| Data-network edge | Meter by service, authenticated session where available, then observable IP five-tuple. Read pre-limit arrivals, post-limit admits, queue, bytes, drops and rule counters. | Enforce before the controlled bottleneck. If already downstream of congestion, report that limitation. Reconcile payload vs on-wire bytes, overhead and background traffic. |
| Service | Authorized server or application exports completion, latency and useful work over a known interval. Use authenticated service classes only if provisioned and independently verified. | If only queue counters exist, evaluate an edge-only variant. Do not call queue reduction proof of user success. Separate measurements from lost or stale reports. |
| Intent management | Accept scoped operator objectives, compile permissions, version policy, verify outcomes and report unmet targets. | If another controller owns a resource, request authorized action or abstain. Never override subscription or operator policy. |

**5G distinctions.** [3GPP TS 23.501, Rel-18](https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.11.00_60/ts_123501v181100p.pdf#page=54) defines N3, N4 and N6. A [QoS Flow](https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.11.00_60/ts_123501v181100p.pdf#page=177) is scoped to a PDU session. Two UDP sockets can share a QoS Flow. QFI is not a globally unique subscriber identity, 5QI is not a personal bandwidth guarantee, and a plain N6 packet cannot be assumed to carry a QFI. A network slice, a QoS Flow and an IP flow solve different problems. Do not assume slice isolation from an S-NSSAI alone.

**Optional native 5GC path.** If the test core exposes a supported policy integration, study an authorized request through policy control, with PCF/SMF decisions and SMF-controlled N4 packet detection and QoS enforcement rules at the UPF. Verify the actual installed filters, direction, counters and effect under [TS 23.503](https://www.etsi.org/deliver/etsi_ts/123500_123599/123503/18.11.00_60/ts_123503v181100p.pdf#page=19) and [TS 29.244](https://www.etsi.org/deliver/etsi_ts/129200_129299/129244/18.07.00_60/ts_129244v180700p.pdf#page=57). Do not presume arbitrary rate commands, per-second signalling, enforced GBR, direct RL-to-UPF write access or a working NWDAF interface. Keep this a separately reported extension.

**Hard limit.** Once uplink traffic reaches the edge it already used radio and upstream capacity. During a radio-only bottleneck, the controller should identify lack of local pressure, refrain from pointless restrictions and notify the operator. If radio telemetry is missing, it can say “no evidence of a local bottleneck” but cannot diagnose radio congestion. An improvement upstream after sender adaptation must be measured separately.

<a id="phase4b"></a>

## 4 · Phase 4B — Fix measurement and test risk under control

**Sajilo bhasa ma** — model le kaslai chinchha, k dekhchha ra limit lagayepachhi ke farak parchha bhanne verify garne.

### 4B.1 · Make the experiment match the deployment

1. Freeze Phase 1–4 references. Preserve raw manifests and the original replay path. Add a new version of the experiment contract in the simulation and Python repositories. Lock seed assignment, build, control settings, telemetry definitions, source hashes and workload family together.
2. Remove the fixed 50-device and two-socket assumptions from new code. Check [workload generation](phase2/workload.py), [port assignment](phase3b/layout.py), [router](src/LiveGate.h), [audit](src/PacketAudit.cc), Python protocol, risk features and metrics together. Bind dataplane rules by validated session and service. Test two users sharing the same source port. Verify that swapping numeric ports or UE order only permutes outputs. Unknown flows enter the session's shared meter when identity is known. Bound table size and expire stale entries.
3. Track bytes from application demand → transmitted → received at access/core boundary → UPF egress → edge ingress → policing → queue → service. Account separately for retransmissions, packet aggregation, fragments, drain and duplicate reports. Use layer-appropriate units. A MAC transmission is not an application packet. Keep unexplained residuals visible. The prior 5.82% of target packets without recorded ingress cannot be credited to edge mitigation. If residuals could change a ranking, report bounds and withhold the ranking.
4. Start with a one-second decision interval and three completed observations for compatibility. Measure wall-clock acquisition, Python inference, exchange, rule processing and observation latency separately. Replace the single fixed 20 ms assumption with measured distributions where possible. Inject late, duplicated, stale, reordered and missing telemetry in isolated tests. Carry freshness, effective action and pending command status. Simulated time must advance while delayed actions are pending. Do not assume an ACK proves packet effect.
5. Record the controlled interface's wire-rate budget and background/TCP demand. Benchmark a work-conserving scheduler with a bounded queue alongside the existing token-bucket policer. [RFC 8290](https://www.rfc-editor.org/rfc/rfc8290.html) motivates flow queueing as a reference. Verify an actual implementation before calling it FQ-CoDel. Otherwise identify the exact scheduler used. A rate cap limits excess. Reserving service requires scheduling, admission and enough capacity along the path.

**Feasibility example.** 100 × 128 kbps = 12.8 Mbps. An 8 Mbps budget cannot guarantee every active device that much. The current 128 kbps setting is a minimum allowed cap, not a reservation. A real minimum-service request goes through admission control. If it cannot fit with existing commitments and overhead, return infeasible or negotiate an authorized relaxed target. Never silently invent capacity.

**First service profile.** Keep the existing UDP demand model as the reference. Add a small, authorized interactive service with request IDs, a useful-response deadline and a finite workload. Example only for an engineering fixture, at least 95% of eligible requests should complete within 200 ms over a rolling 10 s. Attribute a request to its start window and wait for the deadline before finalizing it. Missed replies count as failures. A lost telemetry report makes the window unknown. Record original generated requests separately from requests that actually reached the server. In deployment, use a trusted client measurement or report the narrower server-visible metric. A server alone cannot count requests it never saw. Never identify a useful request by an evaluation-only tag.

### 4B.2 · Recheck the forecaster

- Reuse the 54 Phase 3B traces and the Phase 4 data before launching more runs. First reproduce the replay above. Stratify by layout, current action, transition onset, continued load, release and genuine-only crowd. Include no-observation periods, inactive devices and warm-up. Repeat the matched purpose check with identical observations, policies and random streams.
- Keep separate targets for (a) overload measured under the logged policy, (b) overload if the current limit is released next and (c) improvement in service caused by choosing one action over another. A matched PASS trajectory diverged earlier. It cannot answer (b) once the histories differ.
- For (b) and (c), select decision points using only available telemetry, stratified by current pressure and prior cap. Replay the identical action prefix and matched exogenous demand to the branch point. Verify observation and active-token state agreement. Compare keep versus release for the next window and a short follow-up with the same defined continuation. Match per-process random streams. Let feedback-sensitive traffic diverge naturally. If identical prefix replay is impossible, report a randomized simulator comparison with uncertainty. Never label both potential outcomes from a single observed trajectory.
- Compare prevalence, clock only, current status, rate threshold, rate-only forest, snapshot forest, history forest, and history minus absolute rate, minus rate-derived features, minus queue and minus flow count. Removing rate also requires removing share, excess, changes and other reconstructions in the strong ablation. Check time prediction, randomized observation start, different run lengths, empty starts, already congested starts and held-out timing families. Do not use global time, row index, remaining steps, UE identity, seed, scenario or simulator truth as predictive features.
- Compare a frozen PASS score, a retrained action-aware model and no score in the controller. Score calibration on disjoint groups using Brier, reliability plots, average precision and per-action errors. Measure a threshold sweep including 0.60 as historical sensitivity. A calibrated overload probability is neither attack confidence nor confidence that a restriction helps. Use cross-fitted supervised scores for any training trajectory that otherwise overlaps fitting data. Fit a single frozen estimator for evaluation.
- **Advance when** controls match, labels independently reconcile, histories are causal and the usable deployment features have been demonstrated. If the score adds no material service benefit or fails under control, omit it from the primary policy and report the negative result.

### 4B.3 · Make the traffic harder without multiplying every combination

| Family | Comparisons | What it tests |
|---|---|---|
| Ordinary and heavy genuine | Low load, overlapping high-demand users, responsive and unresponsive crowds, authentic finite TCP transfers, interactive requests with deadlines | False restriction and recovery without any malicious traffic |
| Mixed-use device | Same five-tuple, different five-tuples in one session, and a separately authorized service class if available | Whether benefits require trustworthy separation |
| Matched purpose twins | Same demand, same simulated packets and feedback behaviour, different evaluation labels | Any difference in action with identical causal input is a leakage or replay problem |
| Changing overload | Sustained, intermittent and distributed moderate-rate pressure, variable prevalence and active count. Match total offered demand across different source counts | Detect shortcuts based on rate, participant count or fixed timing |
| Transport extension | A second **bounded synthetic** transport or service-load model with a measured resource bottleneck, transport-specific counters and an authorized actuator. Include an identically heavy legitimate control. | A genuine TCP upload measures collateral impact only. If no second attack family is validated, restrict claims and title to UDP service overload. |
| 5G and placement | Fixed reference, changed cell load/radio quality, moving users including a supported handover case, edge-only vs access-only vs combined bottlenecks, changed target capacity | Whether radio variation is mistaken for malicious behaviour and where the actuator works |

For the first scale contrasts, use 25, 50 and 100 UEs if supported, then vary one vs two active cells and uneven cell loading. Keep the same edge and a matched offered load. Compare the same policy with and without **actually available** radio context. Measure false restriction during handover, per-cell tail service and control cost. A paired run with no local congestion checks abstention. Where a handover is unsupported, name the static-cell limitation.

Use [TRACTOR's application traces](https://genesys-lab.org/tractor) as candidates subject to license and direction checks. Hold out capture sessions or days, compare burst length, size and interarrival quantiles against the generated traffic, and retain distribution gaps. A recorded trace replay is open-loop. Use a live application model for claims about reactions to congestion. Do not import app labels as runtime features.

Vary user count at fixed total offered load and separately at fixed per-user demand. Vary capacity independently. At least one service should have measurable completions or deadlines. Validate rate, burst length, packet sizes, interarrival and feedback behaviour against a documented application profile or authorized measurement trace. Where no source exists, label the model synthetic and publish sensitivity ranges. Vary socket count and assignment on both benign and harmful workloads. No universal trick separates encrypted packets with identical visible histories.

<a id="phase5"></a>

## 5 · Phase 5 — Implement IBN before using RL

**Intent bhaneko desired outcome ho.** “Protect interactive service during congestion” is an objective. The operator should not have to choose an algorithm, port or rate limit. Model the fulfilment and assurance loop from [RFC 9315](https://www.rfc-editor.org/rfc/rfc9315.html) and the feasibility and conflict concepts in [3GPP TS 28.312](https://www.etsi.org/deliver/etsi_ts/128300_128399/128312/18.07.00_60/ts_128312v180700p.pdf#page=14) and its [conflict report](https://www.etsi.org/deliver/etsi_ts/128300_128399/128312/18.05.00_60/ts_128312v180500p.pdf#page=40). Claim an aligned research implementation, with explicit omissions.

### 5A · Intent contract and execution path

| Stage | Concrete implementation and test |
|---|---|
| Intake | Accept authorized structured requests with owner, scope, service, measurable objective, units, measurement interval, priority, validity, hard prohibitions, cost budget, permitted controls, version and rollback owner. Support a limited grammar for natural phrasing only if tested. Reject vague, unauthorized and contradictory requests. |
| Resolve | Validate trusted service classification and available telemetry. Check link capacity, actuator capabilities, overlapping ownership and pre-existing 5GC policies. Hard safety and authorization rules always apply. Use explicit precedence for soft preferences. Equal-priority incompatible hard requirements return a conflict report with affected goals. |
| Compile | Translate KPI targets into normalized objective terms, allowable modes, budget ranges, cap lifetimes, maximum changes and fallback. Keep the mapping inspectable. An unsupported measurement returns “unobservable”. It cannot count as success. |
| Decide | Pass the current objective, measured state and legal action set to either a deterministic controller or RL. Check proposed rules again immediately before installation. A stale or invalid proposal falls back to the last still-authorized safe state or a predefined expiring baseline. |
| Enforce | Send only the final authorized action. Include session-binding epoch, intent version, decision ID, target, parameters, validity and rule hash. Verify the actual installed target and parameters. Reject stale ACKs. A partial install triggers a recorded rollback or explicit degraded status. |
| Assure | Compare achieved service against the requested target over the stated horizon, detect drift, trigger an authorized correction or notify the owner, and record expiry or withdrawal. Report achieved, violated, infeasible and unknown separately. |

### 5B · Example tests to distinguish IBN from a lookup table

- **Same observation, different intent.** Use a reproducible congested prefix with a verified latency-sensitive class and bulk traffic. Compare a delay-priority objective, a continuity-priority objective and a balanced objective. The compiler should change costs or allowed actions for a real trade-off. Show the rule that changed and the resulting service. Identical optimal actions in a quiet network are valid.
- **Infeasible intent.** Two independently authorized requests require more than the link permits. No new conflicting rule should be installed. The owner gets the unmet target and feasible options.
- **Runtime drift.** Capacity changes or service telemetry expires while a goal is active. Verify re-evaluation and bounded fallback. Log time spent in violation and the recovery decision.
- **Historical gate bug.** Force a forbidden proposal in a simulator test. For an illustrative gate rejection, final action becomes a permitted softer action or PASS. The received command, installed rule and packet trace must all correspond to that final decision. Replay the old low-confidence BLOCK mismatch as a regression fixture. Keep hard BLOCK outside the main learned action space. A token-bucket drop is a packet outcome, distinct from a device-wide block.
- **Separate risk from action evidence.** Permission to tighten requires valid attribution, local pressure or an explicitly tested anticipatory policy, and credible benefit within the service-harm budget. At low evidence, retain a bounded neutral policy. Use different entry and release criteria, finite TTL, bounded step size and recheck timers. Tune on validation with an explicit disruption budget. Never treat 0.60 as a universal safety threshold.

**Pass condition.** No silent differences between final authorization and installation in completed actions, every incomplete action has a status, no swallowed failure, and at least one controlled trade-off shows the effect of changing the intent. Verify deterministic service-aware control first. Preserve the same permission checks for every later controller.

<a id="phase6"></a>

## 6 · Phase 6 — Sequential learning with real control consequences

**Agent le harek second euta feasible policy chhanne ho.** Use one decision for the controlled service rather than 50 independent unconstrained agents. An auditable allocator turns the selected mode into per-session and optional child-flow parameters. This keeps the action count fixed as users enter and leave.

### 6A · Model the environment

[The implemented Phase 6A pilot](phase6a/README.md) covers the live observation, mask, delayed outcome and execution checks. It also measures the proposed reward before fitting. The items below describe the wider research plan. Trusted class weighting, a learned representation, robustness to clock cues and policy training remain open.

- **Latent state** includes radio queues and channels, application demand, service backlog, a hidden workload regime, live rules, credits, in-flight commands and intent. Since the agent sees only a subset, formulate a constrained partially observable decision process. The Markov assumption applies to the underlying simulator state. A three-second observable history is a candidate approximation.
- **Observation** contains causal, pre-action measurements, distribution summaries across sessions, capacity-normalized rates, local queue pressure, post-limit utilization, recent outcomes available by the cutoff, age and missingness, active limits and remaining TTL, pending changes, authorized intent parameters and optional risk. Use permutation-invariant aggregation with an explicit mask for absent sessions. Keep identity as a routing key only. Test normalized statistics against a learned [set representation](https://arxiv.org/abs/1703.06114) only if it adds value.
- **Action menu** starts with PASS/release, bounded hold, per-session max-min, hierarchical per-flow sharing, and authorized service-weighted sharing. Hold cannot renew indefinitely. Unavailable modes are masked. A configurable budget band can be added after testing the fixed menu. The root meter or scheduler enforces aggregate capacity. A second flow earns no extra session credit. A session is not necessarily a user. Without an authorized parent binding across sessions, claim session fairness only and test the multi-session case. Service weights require verified classification. Within one indistinguishable flow the best achievable action may still harm genuine traffic.
- **Transition** at each decision uses recent completed windows, proposes a mode, validates it, advances simulated time, applies any acknowledged changes, measures service and observes the next state. Previously active rules govern packets until a change takes effect. Log observation, available mask, proposed and final modes, actual actuation interval, decision ID, reward components, costs, next observation and termination vs time truncation. Account for delayed service feedback and end-of-run drain.
- **Learning semantics** define the policy action as the permitted request. Treat late rejection, delay and failure as environment outcomes. Store the sampled request for learning and actual execution separately. In PPO, preserve the log probability of the sampled legal request. In DDQN, mask invalid next actions in the target calculation. Prevent reward being attributed to a rule that never became active. Keep absolute simulation time, packet truth, future counters and peer-run outcomes out of inference.
- **Worked trace.** At 3 s, the controller sees [0, 3) and requests hierarchical sharing. A prior rule stays active until a possible installation at 3.020 s. Split counters by actual effective interval. The observation at 4 s includes that transition. A late ACK after 4 s leaves a pending state. Delayed receiver feedback is credited only when available. Repeat the prefix with PASS and demonstrate a changed queue or next state before any learning claim.

### 6B · Reward, safety and service

The [completed Phase 6B pilot](phase6b/README.md) tested timing, capacity and lower-tail reward alignment, then trained Dueling Double DQN in three runs of 20 episodes. All six validation checkpoints failed at least one acceptance condition, so retain Phase 5. The [protocol](phase6b/protocol.md) and [validation table](phase6b/evidence/validation.csv) record the decision. Seeds 202–204 are now examined validation families. They cannot be treated as independent final tests. Target feasibility, stronger baselines, comparison across algorithms, timing robustness and convergence remain open.

Use separate hard action constraints, measured performance constraints and optimization objectives. The following objective is a proposed starting point subject to the service contract.

```text
maximize  E Σ γᵗ [U(t) − λq Q(t) − λc C(t)]
subject to authorized actions, capacity, expiry and valid attribution
           E[cost_k] ≤ budget_k for every declared service constraint
```

Here U is a bounded utility over authorized service groups, for example diminishing returns on completed service units up to an agreed target with a lower-tail session term. Q measures queue delay or overflow above the service budget. C measures change frequency and restriction exposure. Define exact units, denominators, clipping, aggregation horizon and the source of every signal **before** the learning pilot. Treat zero demand as ineligible and missing outcomes as unknown. Do not reward raw received byte volume, which can include harmful traffic.

Training uses only signals genuinely available to the chosen research profile in the primary controller. If valid service completions cannot be observed, use measurable queue and fair-access proxies and explicitly test their agreement with hidden genuine service. Predefine an optional simulation-only teacher with privileged rewards as a separate upper-reference experiment. Do not feed truth to a deployed model or silently use the teacher as the primary method. No online exploration on subscriber traffic.

**One illustrative calculation.** Suppose the authorized client reports 18 of 20 due requests completed on time in the latest fully observed cohort. A simple service utility is 0.90. A 0.95 target gives a shortfall of five percentage points. With a normalized queue penalty Q = 0.20, a changed rule C = 1 and illustrative weights 0.10 and 0.02, immediate reward is 0.90 − 0.10 × 0.20 − 0.02 × 1 = 0.86. The shortfall is still recorded. The final utility should include lower-tail service and the configured intent. This example validates arithmetic only. Do not infer a service agreement or a preferred weight from it.

Choose service limits from an actual service agreement or clearly identified synthetic application requirement. Choose penalties by sweeping a small preregistered grid on training and validation. Report the trade-off curve, sensitivity to weights and discount horizon, and policy behaviour when no candidate is feasible. A minimum cap is not a guarantee of deadline delivery. Delay among survivors must always appear with loss or deadline misses. Keep attack bytes, genuine bytes, hidden role and exact compromised-source membership as independent evaluation measures.

### 6B.3 · More choices under congestion

The [192-run pilot](phase6b3/README.md) increased distinct choices from 28.2% to 75.2% of scored training steps. Three fits used the same workload sequence. All three failed the [validation screen](phase6b3/evidence/validation.csv) on ordinary service during active compromise, so retain Phase 5. Changing replay order altered 41–48% of greedy decisions on fixed logs. A supplementary time probe showed variation by held-out seed group. The 95% interactive deadline target failed in every matched normal window as well.

Before final testing, isolate the service bottleneck in the normal references, compare fixed-log findings in matched live runs, and check which observable service measures protect mixed-use devices. Keep seeds 300–309 reserved. The current study provides no evidence of convergence or a guaranteed service level.

### 6B.4 · Service diagnosis and paired rewards

The [132-run study](phase6b4/README.md) traced probe deadlines, queue drops and unresolved paths separately. The 10 Mbps light controls missed 17 of 18 rolling windows, while matched 20 Mbps controls met all 18. Constraining the radio shifted more failures toward the uplink. These measurements distinguish where each deadline was crossed from the underlying cause.

On new validation seeds 205–207, the three observable fits increased harmful delivery and queue pressure and reduced service for the weakest tenth relative to Phase 5. One released on all 92 multi-choice decisions. The research-only oracle also failed the [five checks](phase6b4/evidence/validation.csv). Retain Phase 5 and reserve 300–309. The short fits had only four episodes with updated weights. Further comparisons should measure how frequently a model overrides the rule, how often it simply releases and whether it improves on matched rule outcomes. Verify useful feedback under less trusted reporting before making deployment claims.

### 6C.1 · One-decision budget study

The [development study](phase6c1/README.md) compared 70–90% budgets with the 80% balanced rule at the first eligible congested decision. All 160 reruns completed. The audit checked identical measured histories before installation, actual rule changes and [next observations](phase6c1/evidence/transitions.csv). Seven of eight seed families yielded qualifying decisions. Of 32 matched groups, 16 had harmful demand during follow-up, eight had genuine demand alone and eight had no eligible intervention.

Only one of the 64 harmful-demand alternatives satisfied the registered service and safety criteria. Both leave-one-seed-out selectors continued to use Phase 5. Of 36 higher service rewards in those contrasts, 34 coincided with a screening loss. Removing the two action costs on fixed trajectories did not resolve the disagreement. See [all contrasts](phase6c1/evidence/contrasts.csv), [held-out choices](phase6c1/evidence/selections.csv) and [seed-level estimates](phase6c1/evidence/effects.csv).

Retain Phase 5. Before another training study, identify an observable service signal that better tracks user protection and test whether a feasible adjustment reliably improves service on fresh development families. Keep the same-flow limitation, strict safeguards and responsive crowd visible. Reassess repeated corrections separately. This phase contains no RL fit and leaves algorithm comparisons, multiple-intent generalization, convergence, deployment and final seed evaluation open.

### 6C · Remaining comparators and ablations

| Question | Matched comparison |
|---|---|
| Is any mitigation useful? | PASS, a tuned static threshold, Phase 3B UE and hierarchical flow control, and a strong fair scheduler if supported |
| Is learned control needed? | Deterministic intent-aware allocator, calibrated forecast plus fixed authorized rules, RL with the same allowed modes and information |
| Do Double and Dueling help? | Factorial DQN, Double DQN, Dueling DQN and Dueling Double DQN. Keep input, transition count, training seeds, network scale and selection rule comparable. See [Double Q-learning](https://arxiv.org/abs/1509.06461) and [Dueling networks](https://proceedings.mlr.press/v48/wangf16.html). |
| Does the learning family matter? | [PPO](https://arxiv.org/abs/1707.06347) with the same discrete request space and environment-step budget. Report updates and compute separately. |
| Does each component matter? | Drop risk, temporal features, optional RAN context, dynamic intent conditioning and the additional evidence gate one at a time. Keep mandatory safety and authorization active. Compare a fixed intent to dynamically changed intents. |
| Is benefit caused by added information? | Identical permitted observations for all direct comparators. Separate authorized service metadata from a network-only arm. Add a one-step contextual controller to test whether sequential planning beats a myopic policy. |

**Checkpoint rule.** At fixed training-step intervals evaluate without exploration on validation families. Eliminate unauthorized policies and those outside the prespecified measured harm limits. Rank the remaining policies by mean validation primary service at the agreed attack-reduction target, then by lower churn and earlier step. Use comparable tuning budgets. If no policy qualifies, report infeasibility and keep the safe fallback. Save optimizer settings, training steps, discount, updates, target synchronization, exploration schedule, validation curve, seed and model hash for every fit. Keep the same selection rule across restarts.

Use development and validation for broad screening. Freeze the strongest eligible non-RL controller and the confirmatory algorithm comparison list before final testing. Do not label a screening comparison as final evidence. Publish learning curves with every restart and checkpoint, including unstable runs. Define convergence criteria in advance or state that convergence was not established.

<a id="phase7"></a>

## 7 · Phase 7 — Experiments, statistics and deployment checks

### 7A · Keep the budget manageable

This is a staged budget proposal, not a power calculation. Keep the existing seed registry. Seeds 0–2, 7 and 400–401 are development or already examined. Use 100–119 for training, 200–204 for validation and **reserve 300–309** for a single locked final evaluation. The previous risk model already used 100–103 and was selected with 200–201. Prefer 104–119 for controller training and 202–204 for controller selection. If refitting the forecaster, group all twins by seed and cross-fit on training only. Separate random streams for network, demand, placement, impairment and learner initialization. Record their exact derivation.

| Stage | Proposed bounded design | Decision |
|---|---|---|
| Reuse | Existing Phase 3B and Phase 4 runs, no new traffic generation | Reproduce earlier results and identify invalid observations |
| 4B intervention pilot | 4 development families (0, 1, 2, 7) × 3 predeclared branch conditions (rising, sustained, clearing pressure) × 2 actions = 24 short continuations or full prefix replays | Confirm matching, treatment timing and release behaviour. If a qualifying state is absent, record that absence. |
| 5 engineering | Four groups of six short checks for identity, telemetry, intent conflict and failed enforcement | Require zero silent authorization mismatches. Any failure is a regression test. |
| 6 learning smoke test | Five RL variants × 3 initializations × 20 episodes × 60 s = 300 episodes | Roughly 1,200 decision opportunities per fit before warm-up. This tests the pipeline, with no assumption of convergence. |
| 6 training expansion | Benchmark an environment-step budget, extend all retained algorithms by identical predeclared increments, assess on validation. Stop at the compute ceiling even if inconclusive. | Count one joint network action as one transition. Never inflate the sample count using 50 UEs. |
| 7 core test | 10 test families × 6 workloads × (5 fixed controllers + 2 learned policies × 3 restarts) = 660 runs of 60 s plus drain | Core example below. Final numbers depend on pilot power and compute. |
| 7 focused stress | Six matched stress contrasts × 3 controller conditions × 4 preassigned seed families = 72 runs. Use a fixed preselected learner or one ensemble specified in advance. | Exploratory placement, scale, transport and failure evidence. No full Cartesian product. |

**Core example.** Six workloads are ordinary, responsive flash, matched unresponsive crowd, its exact attack twin, mixed same flow and mixed separate flows. Alternate the paired layout by seed. The five fixed controllers are PASS, static, Phase 3B hierarchical, deterministic intent-aware and supervised risk-rule. The learned pair is the primary prespecified policy and its no-score ablation. If no score is retained, compare against a prespecified distinct ablation or omit redundant runs. If broad algorithm claims are central, add the competing algorithms on the same locked mixed and genuine-control subset with matched restarts. Four additional variants × 3 restarts × 3 cases × 10 seeds add 360 runs. Predeclare that subset or narrow the claims. The six stress contrasts can target a smaller population, larger population, capacity change, radio-only congestion, mobility with changed cell load and a distinct validated transport workload, each versus a matched reference. The 72-run count assumes reusable reference runs. Add missing references to the manifest.

**Compute reality.** The previous Phase 3B pilot recorded a median of about 99 s wall time per 60 s simulation at its concurrency. At that observed rate, 660 runs alone are roughly 18 worker-hours or 3 hours at ideal six-way concurrency, excluding retries, analysis and training. A previous 54-run pilot took about 3.6 GB including analysis. Linear scaling gives roughly 44 GB for 660 equally detailed runs. Benchmark the new stack before approving the matrix. Validate a compact training profile against full traces, keep per-window counters, action logs, seeds and hashes for every run and a preregistered detailed subset plus all failure cases. Audit storage before expansion. If a faster environment is needed, validate it separately and repeat the primary comparison in Simu5G.

### 7B · Predeclare what counts as success

1. **Primary service endpoint** per seed is timely genuine target service divided by original genuine demand during exact mixed attack intervals. Include adaptation omissions. Use application-specific deadlines chosen before testing. Keep UDP payload, TCP file completion and request success in separate units. Aggregate the two layouts with declared equal weights and publish each separately. A method that succeeds only with separate flows gets that narrower claim.
2. **Mandatory trade-offs** include attack payload reaching the service, ordinary delivery on currently compromised devices, matched genuine-crowd demand served, other-device delivery, worst-group and lower-tail service, and violation duration for each intent. Compare the proposed controller to PASS and the strongest validation-selected non-RL policy. Define minimum useful improvement and acceptable harm margins with the operator or an explicitly synthetic service contract **before** seeing final data.
3. **Decision rule.** Require evidence of attack reduction versus PASS, improvement on primary service versus the strong baseline at a comparable attack budget, and acceptable harm on the protected cohorts. Use paired intervals for all mandatory limits. Estimate absolute differences in percentage points. Fix the PASS-relative attack-reduction target on development, tune to that target on validation, then keep test settings fixed and report misses. An interval crossing a harm margin is inconclusive. Identical control traffic can make simultaneous attack reduction and strict crowd protection impossible. Show the attainable trade-off or infeasibility instead of moving a target after the test.
4. **Secondary metrics** include goodput, p50/p95/p99 delay, jitter, loss, queue sojourn and drops, TCP retransmission and censored completion, per-cell load and service, restriction frequency, rule churn, inference wall time, telemetry traffic, memory and fallback duration. Include latency through sensing → proposal → final authorization → issue → install/ACK → first matched packet → first changed packet → sustained recovery. Report no-opportunity, no matching packet, failure, supersession, expiration and right-censoring alongside conditional latency. A 20 ms configured delay cannot establish deployment latency.
5. **Independent unit.** Within each workload seed average matched repeated learner fits for a primary paired contrast. Report each restart too. Reused trained policies correlate across test seeds. Report intervals conditional on the fitted policies and a crossed resampling sensitivity over workload and learner seeds. Do not bootstrap individual packets as if independent. With three fits, quantify uncertainty cautiously. See [Agarwal et al.](https://arxiv.org/abs/2108.13264). Estimate paired variability on development runs before deciding whether ten families can resolve the desired margin. If insufficient, enlarge the untouched plan before opening it or label the test exploratory. Correct for multiple confirmatory comparisons, for example with Holm adjustment.
6. **Freeze.** Publish configuration, fixed model hashes, validation rule, inclusion and exclusion rules, analysis version and failure policy. Never tune on final seeds. Save failed attempts and report missing coverage. Keep clocks, deployment versions, logs and source hashes separate. Recompute tables and plots from the same run registry.

### 7C · What would make the result credible outside simulation?

Start capability checks **during 4B**, before committing to a feature or reward. Repeat with the frozen controllers in Phase 7. Use an isolated, authorized [Open5GS standalone core](https://open5gs.org/open5gs/docs/guide/01-quickstart/) with [UERANSIM](https://github.com/aligungr/UERANSIM), a managed data-network gateway and an instrumented test service. UERANSIM simulates the radio interface over UDP and lacks a complete physical layer. This lab checks integration and timing. A claim about over-the-air scheduling would need a separate radio experiment.

1. **Read-only discovery.** Pin versions. Establish test sessions. Confirm visible headers, address scope, expiry, pre-NAT placement and an authorized binding source. Map every proposed feature to a counter, owner, resolution, units, delivery delay and access policy. Record unavailable features. Re-run the policy using the common subset before forecasting transfer.
2. **Shadow decisions.** Use ordinary controlled uploads and interactive requests, with a bounded, configurable bottleneck. Compare simulator and lab arrival distributions, retransmissions, queueing and timing. Run the controller without enforcement. Check CPU, memory, message bytes, missed deadlines and safe handling of stale reports. Shadow operation alone cannot demonstrate policy benefit.
3. **Bounded enforcement.** Apply a preapproved temporary rule on the managed edge. Compare PASS, the strongest rule and a frozen policy on matched demand. Verify a rule was installed for the right session using counters and independent service logging. Test release, session turnover, loss of controller connectivity and partial installation. Use a monotonic clock on one host or report clock uncertainty for cross-host [one-way delay](https://datatracker.ietf.org/doc/html/rfc7679). Use RTT where synchronization cannot support the claim.
4. **Operational safety.** Authenticate both ends, authorize narrowly scoped changes, cap rule count and update rate, log versions, expire short-lived bindings and provide manual rollback. Use pseudonyms, minimal data retention and controlled access. Keep evaluation labels outside the decision process. Release synthetic ground truth in a separate audit file. Exclude sensitive identities and subscriber payload. No training or exploratory actions on a live network.
5. **Stop rule.** A stale binding that restricts the wrong user, a rule outliving its authority, or missing required counters blocks that deployment profile. If only aggregate control is supportable, test and name that variant. Report the fraction of decisions that could be implemented. A successful software-core check supports feasibility for that setup only. Keep simulation, emulation and any later physical-network results separate.

<a id="phase8"></a>

## 8 · Phase 8 — Close each reviewer concern with evidence

Begin reconstruction of the old paper in parallel with 4B. All entries below are **requirements for a future response**. A completed pilot can be cited within its scope. A planned experiment cannot be marked resolved. Numbering follows the combined reports. The [R1 attachment](review/Reviewer1-Attachment%20%282%29.pdf) has an introductory comment which shifts its numbering.

| Reviewer | What must appear in the response and manuscript | Phase |
|---|---|---|
| R1.1, R2.2, R4 sequential learning | State, observation history, action masks, transition timing, explicit reward and costs, discount, optimizer, replay or rollout protocol, and a worked trace showing different next states | 6A–B |
| R1.2, R2.12, R4 counts | One provenance ledger for rows, classes, splits, confusion matrices and plots. Explain or withdraw inconsistent results | 8A |
| R1.3, R2.4, R4 confidence mismatch | Rejected proposals reach neither the command nor the data plane. Demonstrate the historical failure fixture and packet-level evidence of the corrected path | 5A–B |
| R1.4, R2.3, R4 leakage | Freeze checkpoint selection on validation. Show exact checkpoint, metric, training history and independent final evaluation | 6C, 7B |
| R1.4, R2.15 | Report every attempted action, the five historic non-confirmations, stage-wise delays, missed opportunities and time to service recovery | 4B, 7B, 8A |
| R1.5, R2.14 | Document real control authority, upstream limitations and simulation assumptions. Demonstrate network-side policing while source demand continues and verify a lab rule if available | 3, 4B, 7C |
| R2.1, R4 novelty | Compare closest prior work by threat, observation point, authority, matched controls, intent, feedback, metrics and validation. Quantify incremental value or narrow the contribution | 2, 6C, 7B |
| R2.5, R2.8 | Matched DQN, Double, Dueling, combined, PPO, supervised and deterministic baselines. Ablate features, score, intent and evidence gate. Separate screening from independent comparisons | 6C, 7A |
| R2.6, R4 topology | Vary cell exposure, mobility, user counts, capacity and enforcement placement. Measure runtime and controller saturation as well as QoS | 4B, 7 |
| R2.7, R4 rate shortcut | Validate comparable high-rate genuine cases, low per-user distributed pressure, matched controls and a second overload family. State remaining transport limits explicitly | 4B.2–3 |
| R2.9, R4 legitimate UE blocked | Report timely genuine service, throughput, loss, delay, jitter, TCP impact and harm distribution by cohort. Include worst cases and duration of incorrect restriction | 7B, 8A |
| R2.10, R4 scores near 0.49–0.50 | Publish the predictive target, calibration, reliability by regime, threshold and utility sensitivity including 0.60, and executed changes. Remove unjustified hand weights | 4B.2, 5B |
| R2.11 | Independent workload families, repeated fits, paired uncertainty, missingness, multiplicity and power limits | 7A–B |
| R2.13, R4 unstable training | Recover the old series including episode 450. Report eligible counts and uncertainty. Plot all new learning curves and disclose unstable runs | 6C, 8A |
| R4 thin IBN | Show authorization, multiple simultaneous intents, real conflicts, feasible alternatives, drift, assurance and rollback. Test unseen combinations. Restrict any language-understanding claim to a validated interface | 5 |

### 8A · Correct the old record before comparing methods

- Obtain the exact submitted version, original configuration, split IDs, checkpoints, logs and figure sources. Figure numbering in the local copy appears different from the reports. Match by content and source hash. A smaller evaluation could be a different run or split. Do not infer which without evidence.
- Resolve 2,399 vs 479 rows and 900 vs 901 attacks. For example, 900 + 1,499 = 2,399. The quoted 901 + 1,499 would be 2,400. The local confusion counts 751 + 150 = 901 and 52 + 1,446 = 1,498 also sum to 2,399 with a different class mix. Trace the 479-row display with 180 attacks separately. Check the requested Figure 6 and Tables 3, 7, 8 and 10 against split and run IDs. Regenerate every derived number or withdraw it.
- Verify the reported final epsilon of 0.05 versus 0.02 from the saved schedule. Recount early zero scores and episode 450. A display of 0/0 has no defined rate. Distinguish zero eligible attacks, no detections among eligible attacks and missing evaluations. Retire the test-selected 83.35% as confirmatory evidence even if reproducible.
- Trace the reported low-confidence BLOCK despite RATE-LIMIT, including the legitimate `ue[2]` case. Reconcile the historical 39 attempts, 34 confirmed and five other outcomes against actual logs. Keep “requested”, “accepted”, “installed”, “zero traffic observed” and “effect verified” distinct. Silence alone cannot verify installation. If a source log is unavailable, explicitly mark it unresolved and remove the unsupported statistic.
- Define action names once. RATE-LIMIT denotes a meter, DROP a packet result and BLOCK a denial rule. Distinguish the historical action vocabulary from the new method. Show which old claims were withdrawn, which defects were corrected, and which evidence comes from a redesigned experiment.

### 8B · Submission and reproducibility

- Release both source revisions, environment lock files, simulator image digest, workload registry, model parameters, run manifests, failure register, analysis commands and compact data where permitted. Make public reproduction independent of local paths. A clean checkout must reproduce a small example and the released tables. Link the two repositories through a versioned contract.
- Correct the handoff DOI entries for Liu and Khozam using §2. Address both R2 suggestions explicitly. [IEEE 10064361](https://doi.org/10.1109/TNSM.2023.3254581) is closely related 5G DDoS work. [IEEE 11442735](https://doi.org/10.1109/TNSE.2026.3675357) is useful background for resource allocation. The editor allows discretion on relevance. Verify the full methodological details before making numerical comparisons.
- Match the data availability statement exactly across manuscript, editorial system and supplement. Include separate declarations for ethical approval, consent to participate and consent to publish. Use “Not applicable.” only when accurate. Reassess permissions if new human or subscriber traces enter the study.
- Prepare a point-by-point response with evidence, changed page and line references, remaining limits and reasoned disagreements. Supply the required highlighted or tracked manuscript. The [decision letter](review/reviewemail.txt) gave **18 December 2026**. As of 23 December this date has passed. Confirm submission or extension status with the original submitting author before promising a revision timeline. The private review files and local run directories are working references outside the public source tree.

## 9 · Recommended first milestone

**Pahilo kaam** — choose one protected service whose useful completions we can independently measure. Create a deployment capability table and a reproducible paired replay. This is smaller and more informative than starting a long RL training job.

| Order | Simulation repository | Python and RL repository | Deliverable |
|---|---|---|---|
| 1 | Freeze current pilots and interface version. Locate missing ingress records | Reproduce the capped-window audit and define every denominator | Recount and unresolved-loss bounds |
| 2 | Add session/flow bindings, bounded action delay and independent effect counters in a new profile | Validate binding age, command order, coverage and feature permissions | Two users sharing a port remain distinct. An expired binding cannot affect a new user |
| 3 | Replay matched prefixes with continued demand, including indistinguishable genuine traffic | Compare keep vs release and a deterministic controller. Evaluate harm and missing outcomes | Evidence that the intended action actually helps or a measured limit on benefit |
| 4 | Provide a mixed-service and changed-bottleneck fixture | Compile intent, detect infeasibility, verify enforcement and report drift | End-to-end non-RL reference that Phase 6 has to beat |

**Go/no-go.** Identity unavailable → aggregate-only controller. Service feedback unavailable → explicitly limited edge objective. No advantage from a risk score → omit it. No reliable benefit over fair scheduling → report the simpler controller and the boundary of RL value. A negative result with correct attribution and realistic scope is scientifically useful.
