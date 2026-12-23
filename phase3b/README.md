# Phase 3B · Can a compromised UE keep genuine service?

Eutai phone le genuine ra harmful traffic dubai pathauna sakchha. Duita traffic eutai UDP flow ma chhan bhane router le kaslai bachaaune bhanera packet ko purpose dekhna sakdaina. Chhuttai flow ma bhaye thulo flow lai limit garda sano flow lai kati faida hunchha? Phase 3B measures that difference.

## Pilot findings

**Separate flow le kehi genuine traffic bachayo, tara service guarantee bhayena.** In mixed traffic, ordinary delivery on actively attacking devices increased from 41.70% with a UE limit to 47.57% with a separate flow limit. PASS delivered 62.91%. In the same socket, the flow policy had exactly the same effect as the shared UE limit.

The 54-run pilot used three independent development seeds. The first two rows use exact attack intervals and sent ordinary bytes. The remaining rows use full attack seconds in the mixed case. Each column is an equal-weight mean across seeds. PASS and UE outcomes matched across layouts.

| Mixed target service | PASS | UE limit, either layout | Flow limit, same | Flow limit, separate |
|---|---:|---:|---:|---:|
| Ordinary delivery on active sources | 62.91% | 41.70% | 41.70% | 47.57% |
| Ordinary delivery on other devices | 92.43% | 97.01% | 97.01% | 96.81% |
| All genuine UDP demand served on active sources | 44.94% | 29.06% | 29.06% | 32.83% |
| All genuine UDP demand served across devices | 60.84% | 61.73% | 61.73% | 62.14% |
| Attack payload reaching target | 6.392 Mbps | 3.986 Mbps | 3.986 Mbps | 3.899 Mbps |
| Genuine UDP goodput | 2.799 Mbps | 2.847 Mbps | 2.847 Mbps | 2.860 Mbps |
| Genuine packets late or missing after 2 s | 18.18% | 20.25% | 20.25% | 19.99% |
| Mean delay of delivered genuine packets | 80.71 ms | 68.06 ms | 68.06 ms | 69.48 ms |

**How consistent was the gain?** Compared with the UE limit, the separate flow limit improved active-source ordinary delivery by 7.32, 4.85 and 5.45 percentage points in seeds 0, 1 and 2. Mean gain was 5.87 points (SD 1.29, exploratory 95% interval 2.67 to 9.08). Among 80 matched device–attack segments, 62 improved and 18 got worse. Each had some delivery, but the lowest segment delivered only about 21% under separate flow control. These segments are correlated. In the attack-only case, ordinary delivery averaged 68.24% with PASS, 46.60% with a UE limit and 48.90% with separate flow limits.

**What did the network gain?** In mixed traffic the separate flow limit reduced attack throughput by 39.0% relative to PASS. Most of that reduction already came from the UE limit. Relative to the UE limit, the additional change was −0.087 Mbps (exploratory interval −0.333 to +0.159). Genuine goodput changed by +0.013 Mbps (−0.033 to +0.059). These three seeds leave the direction of both network-wide effects uncertain. Compared with PASS, more genuine packets missed the deadline despite faster delivery among survivors.

**Genuine traffic can look identical.** All 18 attack/control pairs produced identical observable behaviour and decisions. The matched genuine crowd itself got 68.36% of its demand with PASS, 45.65% with a UE limit and 44.85% with separate flow limits. Across all genuine target UDP in that control the corresponding figures were 76.91%, 61.22% and 60.70%. A second flow can belong to a genuine user. The controller does not infer malicious intent.

**Short checks.** The extra 18 runs used seed 7 and 15 seconds each. Whole-run genuine demand served stayed at 99.72% for normal and 87.39% for busy traffic across all policies. In the responsive flash crowd it fell from 74.13% with PASS to 66.21% with a UE limit and 65.78% with the separate flow limit. These checks are outside the pilot averages.

**Audit.** All 45 comparisons passed, covering 18 layout checks, 9 single-socket checks and 18 matched genuine controls. The audit replayed 3,186 command batches and 7,138 rule installations including renewals. The independent ordinary-only recount matched all 36 attack and mixed runs. Of 4,973,803 sent target UDP packets across the pilot, 289,580 (5.82%) had no recorded router ingress. These are counted as undelivered. Their exact loss point is unknown.

The pilot used simulation `b2f9c24`, live controller `cdd7f85` and analysis `b2a481d`. The local image reused the Phase 1 dependency build and recompiled the project. Its ID begins `sha256:7fa314a394d8`. The standard Docker build can yield a different image ID. Short regression runs also reproduced the prior Phase 2B flash and Phase 3 mixed packet, queue and TCP traces.

## What changed

Every one of the 50 devices has two bound target UDP sockets. Both use the same destination, service and transport protocol. The source ports are sampled without replacement for each seed. The first socket carries ordinary traffic throughout the run, even when that UE participates in an attack. An idle socket contributes no traffic.

| Workload | Same flow | Separate flows |
|---|---|---|
| Mixed | Ordinary, responsive busy traffic and attack share the first socket | Ordinary and responsive busy traffic stay together. Attack uses the second socket |
| Attack | Ordinary and attack share the first socket | Attack uses the second socket |
| Matched genuine control | Genuine crowd and ordinary share the first socket | Genuine crowd uses the second socket |
| Genuine flash crowd, short check | Responsive crowd and ordinary share the first socket | Responsive crowd uses the second socket |
| Genuine busy users, short check | Busy traffic uses the second socket | Same placement as the busy check on the left |
| Normal, short check | Ordinary only | Ordinary only |

The layout is an experimental condition. A controller cannot force two packet types into different sockets. The **control** replays the attack's participant choices, timing, sizes and rate as unresponsive genuine demand. Its labels differ offline. The **flash** senders can reduce the rate in response to receiver reports. A shared feedback timer per UE prevents a second socket from generating extra reports. Planned demand is matched. Actual responsive sends can change after enforcement.

### Three policies

1. **PASS** records telemetry and acknowledges commands with no limits.
2. **UE limit** gives each UE one shared target UDP allowance. It uses the [Phase 3 congestion rule](../phase3/README.md#what-happens-each-second). Every second it measures demand before policing. If the queue drops packets or averages at least 25 of 50 packets, the controller divides an 8 Mbps target UDP budget across UEs. Smaller demands are satisfied first. Limits persist while excess demand continues.
3. **Flow limit** keeps that same UE budget and divides it among the UE's active target flows by the same rule. A packet must pass both applicable limits. A rejected packet spends no credit. TCP and background UDP are outside the limiter.

Suppose a UE gets 1 Mbps. Its two flows requested 0.1 and 2 Mbps last second. The larger flow gets a 0.9 Mbps cap. Both flows still share the 1 Mbps device cap. The smaller flow gets room to send, **without a delivery guarantee**. Bursts, earlier packets, wireless loss and queue drops still matter. With just one active socket the policies should make identical decisions.

Each meter allows a 3,200-byte burst. A cap cannot go below 128 kbps. The shared UE meter remains binding even if a child cap is raised to this floor. Rules install after 20 simulated ms, expire after 1.5 s unless renewed and preserve credit on renewal. These are pilot settings on a 10 Mbps target link. Deployment delay and the optimal budget remain open questions.

## Reproduce the pilot

Use Linux, Git, Docker and Python 3.10+ with both checkouts side by side. See the [quick start](../README.md#quick-start) for setup. Run from the simulator repository.

```bash
./simulate build Phase3B
./simulate phase3b --jobs 2
./simulate phase3b --pilot --jobs 4
```

The second command runs six short mixed simulations with development seed 7. The pilot uses 3 development seeds (0, 1, 2) × 3 workloads (mixed, attack, control) × 2 layouts × 3 policies = **54 runs**. Each has 60 seconds of demand and a 2-second drain. Randomized event placement and participants come from the original [Phase 2 workload](../phase2/README.md). No train, validation or test seed is used. For the three additional checks, run the following.

```bash
for scenario in normal busy flash; do
  ./simulate phase3b --seed 7 --scenario "$scenario" --seconds 15 --jobs 2
done
```

Allow about 4 GB for one pilot and its analysis, with extra space for the Docker build. Use fewer jobs to lower RAM use. Live Python control is required even with `--simulate-only`. Replace the path below with the printed experiment folder. Resume requires the same revisions and image. It skips complete runs and archives unfinished attempts outside the experiment. Analysis alone needs no Docker. Repeat analyses create a separate folder.

```bash
./simulate phase3b --resume results/Phase3B-XXXXXXXX --jobs 4
./simulate phase3b --analyze results/Phase3B-XXXXXXXX --jobs 4
python3 -B -m phase3b.verify_ordinary results/Phase3B-XXXXXXXX/analysis
python3 -B -m unittest discover
(cd ../5G-enabled-IBN_code && python3 -B -m unittest discover)
```

## Reading the evidence

Start with `analysis/overview.csv`. Filter to `mixed` and compare `ue` with `flow` inside each layout. Fractions range from 0 to 1. Blank values have no eligible denominator or window. Averages give each seed equal weight.

| Question | Where to look |
|---|---|
| How much ordinary service survived on actively attacking UEs? | `active_ordinary_delivery` counts delivered bytes divided by ordinary bytes sent by participating UEs during their exact active intervals. It excludes heavy media and attack bytes. |
| What happened to other UEs? | `other_ordinary_delivery` counts ordinary bytes sent during attack intervals by UEs outside the active source set. Membership can change across intervals. |
| Did the UE keep all its genuine services? | `during_active_source_demand_served` counts genuine target UDP delivery over ordinary and busy demand, including media frames suppressed by feedback. It uses complete attack seconds only. |
| Was the network better off? | Compare `during_attack_mbps`, `during_legit_goodput_mbps`, `during_legit_demand_served` and `during_loss_2s`. The last is the fraction of sent genuine packets late or missing after 2 s. Throughputs use receive time. Demand ratios credit delivery by the end of the drain to send time. |
| What did the genuine crowd lose? | In `control`, `busy_demand_served` isolates the matched genuine crowd. `udp_genuine_demand_served` includes all genuine target UDP over the full run. |
| Was any device left with nothing? | Per-run `active_ordinary.csv` lists each participating UE and clipped attack segment, including zero-demand rows. `runs.csv` counts eligible segments with zero ordinary delivery. A small denominator can make an individual ratio unstable. |

`runs.csv` contains run totals and controller overhead. `periods.csv` includes target and background service during complete windows. `episodes.csv` contains episode timings when attacks exist. `paired.csv` records within-seed differences. `summary.csv` reports their mean and standard deviation. The flow-by-layout interaction is (flow − UE) in separate flows minus (flow − UE) in the same flow. The exploratory 95% t intervals use three seed differences and two degrees of freedom. Repeated policies, segments, windows and matched controls do not add independent samples.

### Verification and model boundary

The optional `verify_ordinary` check rebuilds the ordinary-only schedule with all extra traffic switched off. It finds those sends by logical port, timestamp and length in each raw mixed and attack ledger, then recounts deliveries without reading packet labels, controller logs or socket assignments. Missing or ambiguous matches fail the check.

- `controls.csv` checks identical packet outcomes, queues, feedback and TCP for PASS and UE across layouts. In same-flow pilot runs UE and flow decisions must also match. Every attack/control pair must produce identical network traces, policy observations and decisions. A mismatch stops publication.
- The router uses the observed UDP header and a known port-to-UE mapping in this controlled topology. This assumes reliable UE attribution. The gate is downstream of the radio and UPF, so it cannot recover resources already consumed there.
- Per-run `wire_observations.csv` holds pre-limit flow and UE demand, active caps, mean queue and queue drops. The controller uses neither clock position nor labels. Socket order is by numeric port and the allocation rule is symmetric. Treat each pair as unordered in future learning. Row order, `wire_keys.csv`, command numbers, device or port IDs, schedule, labels and future outcomes must stay outside model features. Randomized timing reduces shortcuts. It cannot rule out every indirect time correlation.
- `decisions.csv` and `effects.csv` distinguish proposed limits, acknowledgements, actual matches and drops. An empty rule history produces no effects file. An independent replay checks the parent and child credit for every ingress packet before joining its label. Child rejection takes precedence if both meters reject. Overlapping rule durations count once per UE.
- `socket_outcomes.csv` records wire-port outcomes by send second. Packets without an ingress observation use their planned socket for accounting. Unresolved packets count as undelivered and stay separate from verified policing and queue drops. `flows.csv` retains the earlier logical UE/service grouping.
- Keep the full raw folder, `plan.json`, manifests and `analysis/provenance.json`. They record source and input hashes, image, versions and assignments. No detector, RL policy, intent classifier or hard block is involved.
