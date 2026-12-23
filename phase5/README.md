# Phase 5 · Intent, enforcement and a constrained decision process

**Sajilo bhasa ma** — operator le kun service important ho bhanera request dinchha. Controller le congestion herera limit propose garchha. Safety check le allowed decision matra gateway ma pathauchha. Client ko response time bata service sachchai ramro bhayo ki bhayena napchhau.

**Result.** All [17 engineering checks](evidence/checks.csv) passed. The service target failed in every full ten-second window of both normal runs. A correctly installed policy does not establish a service guarantee.

## Intent comparison

The 12 principal mixed runs cross two development seeds, two flow layouts and three goals on the 10 Mbps reference. Values below are equal-run means over the four matched settings per intent. Estimates use whole-run demand with two seconds of drain. Only two seeds are independent.

| Goal | UDP budget | Timely replies | Timely genuine UDP | Ordinary delivery on active compromised UEs | Harmful demand delivered |
|---|---:|---:|---:|---:|---:|
| Latency | 70% | 84.88% | 72.38% | 51.14% | 52.13% |
| Balanced | 80% | 84.12% | 70.19% | 55.09% | 54.89% |
| Continuity | 90% | 82.46% | 70.68% | 56.49% | 58.59% |

Latency left more room for other traffic and delivered less harmful demand on average. Compromised-device ordinary service also fell. Continuity eased that cost but delivered more harmful traffic. The [eight paired differences](evidence/paired.csv) show reversals by seed and layout. No winner is established. The profiles change both the allocation budget and the hold rule. This comparison cannot isolate either component.

- Interactive probes use a separate destination, UDP/5001. They share the downstream queue. Their ratio counts responses received within 200 ms divided by requests generated. Timely genuine UDP measures payload received within 200 ms divided by original genuine target demand, including source omissions. The compromised cohort uses ordinary bytes sent during active intervals and eventual delivery. Purpose labels are evaluation-only.
- Normal replies on time were 90.67% and 86.17%. Neither run installed any restriction. The 95% within 200 ms over ten seconds requirement remains a **stress test**. A miss alone cannot prove a target impossible. The separate 20 Mbps example reached 95.9% overall and missed two of eleven full windows. Its workload and duration differ from the pilot.
- The other 12 runs comprise two normal controls, two matched purpose twins and eight engineering fixtures. Inspect [runs](evidence/runs.csv), [decisions](evidence/decisions.csv) and [source checksums](evidence/registry.json). All 72 retrospective pilot windows missed the synthetic target, including diagnostic windows across intent changes. Online assurance only counts complete observed cohorts for an active intent.

## How a request becomes a rule

1. The operator supplies [structured JSON](example.json). Only the simulated lab operator and protected edge UDP/5000 scope are supported. Fields cover version, lifetime in ns, priority, permitted modes, objective, deadline, measurement window and rollback. The local owner field is a fixture. A deployment needs authenticated ownership and a trusted session feed.
2. The compiler intersects allowed actions and applies the strictest compatible service target. Higher priority selects the soft goal. Equal-priority incompatible goals conflict. Excess minimum requests are infeasible. Even a feasible positive reservation is unsupported by this meter-only gateway. Bad inputs, unsupported deadlines and unmeasurable objectives cannot be admitted silently. The custom launcher rejects wholly conflicting schedules before simulation. A deliberate conflict fixture exercises runtime abstention.
3. At each completed second, a local queue drop or mean occupancy of at least 25 packets permits new limits. Existing controls can be recalculated while demand exceeds the goal budget. Small demands are served first when computing max-min shares. A second socket shares its session budget. The rate floor is 128 kbps, each meter supports at most 10 Mbps, and a cap gives no reservation. The deterministic controller prefers hierarchical sharing, then session sharing if allowed. When pressure clears and demand fits, latency permits one hold, balanced holds for a recent service miss, and continuity releases. A hold cannot repeat consecutively. No blanket block or score-based action is authorized.
4. The legal action mask is checked again when constructing the final command. A forbidden proposal maps to release. An expired binding, uncertain observation, outstanding command or infeasible floor causes abstention. No renewal occurs on abstention. Previously authorized rules remain until replacement or expiry. The gateway validates a complete vector, binding, version and validity before changing meters. Validity ends at the earliest of the 1.5 s TTL, binding expiry or authorization boundary. A changed goal resets history. The simulator applies a whole vector atomically. Distributed partial-install recovery is outside this profile.
5. The client instrument reports only aggregate counts once all requests in a one-second cohort have passed their deadline. At time t it closes [t−2,t−1). The report channel assumes trusted collection and a shared simulation clock. Missing telemetry clears history and invalidates affected windows. Lost replies with intact telemetry count as failures. The controller re-evaluates each second, with the recent service outcome affecting hold. Ten complete cohorts yield achieved or violated status. Reported violations need operator review when the edge has no useful action.

**Executed safety checks.** Across 264 decision opportunities, 232 commands were acknowledged, 29 abstained and 3 were stale. Of 100 acknowledged commands installing nonzero meters, 85 had an observed packet denial. Two forbidden proposals became all-zero releases. A delayed command crossing the binding or intent deadline was rejected. The comparison reconstructs the exact received command, meter credits, packet denials, queue area and client counts. Source-port reuse and session validity follow [Phase 4B](../phase4b/README.md). The gateway is downstream of the UPF and cannot repair traffic already delayed on the uplink. The radio-only fixture installed no meter.

## CPOMDP for the learning stage

The constrained partially observable Markov decision process is defined by the simulator, observation channel, legal requests, transition law, utility, constraints and finite horizon. Phase 5 executes a deterministic baseline and exports transitions. No policy was trained.

| Element | Operational definition |
|---|---|
| Initial state and hidden state | A development seed initializes application clocks, radio channel, positions and the traffic schedule. Full state includes radio and TCP queues, demand, control events in flight, gateway credits, service cohorts and the governing intent. |
| Observation | Up to three completed summaries of normalized aggregate, median and peak pre-meter rates, active fraction, restriction fraction, total cap fraction, occupancy, drops, remaining TTL, pending count, latest mature service ratio, target and budget fraction. Missing observations reset history. A short history is an approximation. No claim of Markov sufficiency is made. |
| Action | One joint request among release, bounded hold, session sharing and nested flow sharing. The allocator maps the mode to a vector using current demand. Permission masks are mandatory. Service weighting is disabled because no trusted class binding was demonstrated. |
| Dynamics | Simu5G advances with the previous rules until the installation event. The request may be late or rejected. Sender feedback changes subsequent demand. The next observation comes from the next completed second. A UE row is never a separate environment step. |
| Utility | For complete adjacent observations, r = U − 0.10 Q − 0.05 E − 0.02 C. U is the newest available on-time reply fraction, Q is the mean queue fraction plus an indicator of any drop clipped to 1, E is the fraction of sessions restricted at the next observation, C indicates any change in the active rate vector. These are diagnostic weights pending validation. |
| Constraints | No unauthorized action, block, expired grant or mismatched binding. Record service shortfall max(0, target − U) separately. The stress constraint requires at least 95% on-time responses in each eligible rolling ten-second window. A high reward cannot erase a violation. |
| Objective and horizon | For a fixed finite pilot horizon, maximize the expected sum of observable utility over legal policies subject to the service constraint, with undiscounted pilot accounting (gamma = 1). If none tested meet it, report that outcome. Phase 6 must preregister training discount, sensitivity and censoring rules. |

The local analysis exports `transitions.jsonl` with 264 decision records, 207 eligible adjacent diagnostics. The final decision is time-truncated, not a terminal network event. Missing feedback, history resets, rejected requests and truncated records remain visible with null utility. The report at t+1 concerns requests sent **before** the decision at t. Treat it as delayed feedback in the trajectory. Do not attribute it to the newest command or discard failed requests in a future training loop. Only history and legal masks are policy inputs. Keep run, decision index, rule digest, responses and future fields out of inference. Test indirect timing leakage before fitting.

**Worked trace.** In `0-same-latency` the first second saw 297 drops. At 1.000 s the controller requested hierarchical sharing. Ten meters installed at 1.020 s. First matching traffic arrived at 1.021000854 s and first denial at 1.021003485 s. The next window had 15 drops. The newly reported service fraction was 0.96 for the preceding cohort. The example utility is 0.96 − 0.10 − 0.005 − 0.02 = 0.835. This sequence demonstrates execution. It cannot establish causal benefit from a single trajectory.

## Run and audit

Use the [build instructions](../phase4c/README.md#reproduce). Run in the simulation checkout with the sibling Python project installed.

```bash
./simulate phase5
./simulate phase5 --pilot --jobs 4
./simulate phase5 --intents phase5/example.json
./simulate phase5 --analyze results/phase5-XXXXXXXX
python3 -B -m phase4c.publish results/phase5-XXXXXXXX/analysis-XXXXXXXX /tmp/new-intent-report
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && .venv/bin/python -B -m unittest discover)
```

Replace example folders with printed paths. The 20-second custom example uses 20 Mbps, a balanced goal and higher-priority latency from seconds 6 to 18. This public schedule tests operator updates. It must not be reused as a fixed training clock. Current checks use two development seeds. Final seeds 300–309 remain untouched. The pilots establish controller behavior in simulation only. Unseen capacity transfer, live 5GC integration, recovery from partial installs, dependable real telemetry and independent performance comparisons remain open.
