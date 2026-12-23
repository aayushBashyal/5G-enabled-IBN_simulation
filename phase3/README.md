# Phase 3 · Router le genuine service kati bachayo?

**Sajilo bhasa ma** — Phase 2B ma network busy huda hamile herna matra sakthyau. Aba Python le harek second router ko condition herchha. Congestion bhayo bhane thula UDP flows lai temporary limit dinchha. Router le limit lagaepachhi arko second ko condition ferinchha. Yesari decision ko asar feri controller samma pugchha.

Yo Phase 3 ma rule-based controller chha. Future detector le risk estimate garnechha, RL le action propose garnechha, ani intent constraints le kun action allowed chha bhanera check garnechha. Ahile classifier, confidence score, reward, trained RL policy wa complete IBN system chhaina.

For the follow-up with two sockets and a shared UE budget, see [Phase 3B](../phase3b/README.md).

## Pilot results

**Router le attack traffic ghataayo. Tara eutai socket bata genuine ra attack packet aauda genuine packets pani rokiye.** In the mixed case, the share of genuine demand served on actively attacking devices fell in all three seeds. The experiment verifies that the controller changed the network. It leaves genuine service protection as an open problem.

The main comparison covers 36 runs of 150 seconds plus a 2 s drain. Values below are equal-weight means across the three seed families. Each pair uses the same full attack seconds in the mixed scenario at the target.

| Metric during mixed overload | PASS | Adaptive |
|---|---:|---:|
| Attack payload reaching target | 6.835 Mbps | 4.181 Mbps |
| Legitimate UDP goodput | 2.426 Mbps | 2.414 Mbps |
| Genuine demand served for active attack sources | 56.68% | 34.56% |
| All genuine UDP demand served | 68.97% | 68.66% |
| Mean delay among delivered genuine packets | 69.46 ms | 57.65 ms |
| Sent genuine packets missing the 2 s deadline | 16.21% | 19.41% |

Attack throughput fell 38.8% relative to the PASS mean. The paired legitimate goodput change was −0.012 Mbps (SD 0.064, exploratory 95% interval −0.172 to +0.148 Mbps). A lower delay among survivors came with more deadline misses. The data do not establish an overall goodput improvement.

| Seed | Active-source genuine demand served, PASS → adaptive | Legitimate goodput, PASS → adaptive (Mbps) |
|---|---:|---:|
| 0 | 48.02% → 28.95% | 2.573 → 2.572 |
| 1 | 54.10% → 33.23% | 2.183 → 2.229 |
| 2 | 67.91% → 41.49% | 2.521 → 2.440 |

**Genuine users only.** Whole-run genuine target UDP demand served was unchanged for normal (99.76%) and busy (91.54%). It fell from 73.87% to 63.79% for the adaptive flash crowd and from 76.77% to 59.25% for the unresponsive genuine crowd. A high-rate rule cannot infer intent in the matched control. Both policies produced identical observations, decisions and physical outcomes for attack and control in all three seeds.

**Enforcement.** All 18 PASS traces matched the Phase 2B reference. The independent audit checked 5,364 command batches and 4,916 per-flow installations, including renewals. Of these, 4,880 actually dropped packets. There were 4,501 replacements, 392 releases and 23 expiries. In the mixed scenario, the first policed attack packet occurred a median 1.146 s after onset across 11 intervals. Both policies reached the recovery criterion in 7 of 11 intervals. Two intervals lacked two full follow-up windows. Intervals within a seed are correlated.

**Short checks.** Separate 60 s seed 7 checks covered four policies on busy, flash and mixed traffic. In busy traffic the static cap cut genuine demand served from 89.52% to 77.00%. Fair and adaptive produced the same service outcomes in these three checks. They provide no evidence of a benefit specific to the congestion trigger.

The original pilot used simulation commit `1461e1d`, controller `2fedc50` and analysis `bc585fd`. After interruption, 24 complete runs were retained and the remaining 12 ran with the same source hashes and image. Incomplete attempts were archived and excluded. The later launcher adds a resume command for new pilots. The recorded image reused the local Phase 1 dependency build and recompiled the project. The standard build below can produce a different image ID. Check the PASS reference when comparing builds.

## Try it

Keep `5G-enabled-IBN_simulation` and `5G-enabled-IBN_code` side by side, or set `IBN_CODE_DIR` to the code checkout. Use Linux, Docker, Git and Python 3.10+. Run from the simulation repo. Only the Python standard library is needed.

```bash
./simulate build Phase3
./simulate phase3 --jobs 2
```

The default is a 30-second mixed run plus two seconds of drain, repeated with PASS and adaptive control using development seed 7. Each simulation starts its own Python process. No manual server setup is needed. `--simulate-only` skips the offline audit. Live control still runs.

### Reproduce the comparisons

```bash
# Three short development checks, four policies each
for scenario in busy flash mixed; do
  ./simulate phase3 --seed 7 --seconds 60 --scenario "$scenario" --policies pass static fair adaptive --jobs 2
done

# Main pilot, 3 seeds × 6 scenarios × 2 policies × 150 seconds plus drain
./simulate phase3 --pilot --jobs 4
```

The pilot uses seeds 0, 1 and 2. Normal, busy, attack, mixed, flash and control follow the [Phase 2B definitions](../phase2/README.md#phase-2b). All six conditions for one seed share a workload family. The quick checks use a separate development seed. The launcher leaves train, validation and test seeds unused.

Keep several GB free. Use fewer jobs to lower concurrent CPU and memory demand. For a pilot started with this launcher, `./simulate phase3 --resume results/Phase3-XXXXXXXX --jobs 3` preserves complete runs and archives incomplete attempts separately. Use the same code revisions, image and Python version. Only one launcher may run that pilot at a time.

Use the printed experiment folder in place of the example. To rerun verification without Docker, use the first command below. For a matched Phase 2B reference, use the second command. It additionally compares every PASS run to its corresponding original trace, including the UDP packet ledger, link states, TCP queue, observation values and keys, feedback and file outcomes.

```bash
./simulate phase3 --analyze results/Phase3-XXXXXXXX --jobs 2
./simulate phase3 --analyze results/Phase3-XXXXXXXX --reference results/Phase2B-XXXXXXXX --jobs 2
```

An analysis is published only after verification. Repeated analyses use a new folder. Keep the complete experiment and both Git revisions. Replaying a different live policy implementation would invalidate the command checks.

## What happens each second?

1. The router counts UDP **payload** bits per target flow before any restriction. It measures time-weighted occupancy and overflow drops at the 50-packet target queue, including TCP. Windows are half-open. The first decision comes at 1 s, the last at 149 s in a 150 s pilot. There is no assumed clean initial interval.
2. A local Unix socket passes the measurements and existing caps to Python. Simulation time pauses during computation. The policy uses no absolute clock, episode progress, scenario, seed, packet role or UE identity as a predictive feature. Fixed positions route responses to sockets. The protocol uses a batch number for ordering. Permutation tests check that changing flow order changes only the output order.
3. The policy proposes 50 caps. The guard forbids hard blocking and caps below 128 kbps. Zero releases the cap. This floor limits how restrictive a rule can be. It does not reserve capacity or guarantee delivery.
4. The router accepts a complete batch or rejects it. The installation event occurs **20 simulated ms** later. The ACK records installation at that time. This is a configured control delay. Wall-clock Python compute time and local message sizes are measured separately. Each rule lasts at most 1.5 s unless replaced. A broken connection leaves the expiry timer running and invalidates the run.
5. An [IPv4 forwarding hook](../src/LiveGate.h) meters the target UDP socket before the bottleneck queue. Each active flow has a token bucket holding up to 3,200 payload bytes. A packet needs enough credit for its full payload, otherwise it is dropped. Renewing a rule preserves credit. Releases restore unrestricted forwarding. The hook leaves TCP, background UDP and the reverse path alone. Their performance can still change because resources are shared.

All runs use the same 50 UEs and fixed port assignment as Phase 2B. The target IP, protocol, destination port and one unique UDP source port per UE identify a flow in this topology. The rule acts downstream of the radio and UPF. Packets already used those resources. A busy and a malicious packet in the same socket compete for the same credit. Ground truth is joined only after verifying the router decision.

### Four policies

| Policy | When does it limit traffic? |
|---|---|
| `pass` | Never. The observation and command exchange still run. |
| `static` | A flow above 1 Mbps in the last second gets a 1 Mbps cap. |
| `fair` | Whenever observed UDP demand exceeds 8 Mbps, share that budget by max-min allocation. |
| `adaptive` | Start fair allocation when the queue overflows or mean occupancy reaches 25 packets and total UDP demand exceeds 8 Mbps. Keep it while demand remains above budget, even if the queue clears. Release when demand fits. |

**Example** — 0.5, 4 ra 7 Mbps magne tin flows chhan, aru idle chhan. 8 Mbps bata sano flow ko 0.5 Mbps demand pugchha. Bacheko 7.5 Mbps thula dui flows le 3.75 Mbps each pauchhan. Sano flow ma cap lagdaina. Yo last second ko estimate ho. Arko second load badliye total traffic budget bhanda mathi jana sakchha.

Two Mbps of the nominal 10 Mbps link is headroom for TCP and overhead. This is a pilot assumption. Bursts, transport overhead, delayed observations and new arrivals preclude a strict aggregate guarantee. The 1 Mbps static cap, 25-packet trigger, token burst, minimum cap, delay and expiry are explicit engineering settings. No parameter has been optimized on the test split.

## Reading the results

Open the printed analysis folder. All paired deltas are policy minus PASS for the same seed, same scenario and same exogenous demand. Actual media sends may change with feedback. Genuine requested bytes include frames the source skipped.

| File | Question |
|---|---|
| `paired.csv` | Has genuine demand served improved? How many TCP files completed? What changed for a UE sending both kinds of traffic? |
| `period_pairs.csv` | During full attack seconds, how did genuine goodput, delay, jitter, deadline misses and active-source demand served change? Filter by service and period. |
| `runs.csv` | What did each policy actually do? Check legitimate bytes denied, attack bytes delivered, restriction duration, queue drops, controller decision wall time, peak RSS and IPC payload bytes. |
| `summary.csv` | Mean paired change by scenario, sample SD and exploratory two-sided 95% Student t interval for three seeds. A missing interval means too few seeds for this pilot calculation. |
| `episodes.csv` | When did the first attack packet get policed during each event? Did genuine service recover after it ended? |
| `controls.csv` | Did the genuine non-adaptive control and identical attack traffic produce the same observations, decisions and physical outcomes? |
| `provenance.json` | Which simulator, live policy, analysis revision, image and input hashes produced the output? |
| `adaptive/0-mixed/decisions.csv` | What did the controller observe, propose and send for each flow? What did the router acknowledge? |
| `adaptive/0-mixed/effects.csv` | Which rules matched, actually dropped traffic, were replaced, explicitly released or expired? Absent if no rule was installed. |

Each raw run contains `commands.jsonl`, `rules.csv` and `ingress.csv`. The audit replays decisions and token balances, then reconciles each admitted packet with the original queue, source and sink records. A packet is delivered by drain, dropped by the policer, dropped in the queue or unresolved. Two-second deadline misses can overlap these outcomes. The retained Phase 2B `observations.csv` sees **post-policing** queue arrivals. Use the pre-policing inputs from the controller contract for live decisions. Avoid feeding timing keys or audit labels to a learner.

**How to interpret the metrics**

- Whole-run goodput counts all genuine deliveries including the drain, divided by offered-load seconds. Period goodput counts arrivals strictly within selected seconds. Demand served follows send cohorts through the drain. Before and after periods use up to ten contiguous clear seconds per side, excluding ambiguous overlap.
- `active_source_genuine_delivery` measures actual genuine bytes sent while that UE was participating in an attack. `active_source_demand_served` includes skipped genuine frames in complete attack windows. Check both, as better network-wide delivery can hide harm to these users.
- `outside_attack_ue_s` sums capped time outside each UE's actual attack intervals, clipped to the offered-load horizon. A restriction can affect an idle flow. Use `genuine_policed_bytes` for direct harm, including harm while attacking. A rule installation alone is no proof of a packet drop.
- The first in-event attack drop is an enforcement outcome. It may occur under an existing rule. It says nothing about whether a detector identified the source. Recovery is a retrospective check for two consecutive complete post-event seconds each delivering at least 95% of requested genuine target UDP bytes by drain. Measure to the end of the second qualifying window. Follow-up stops at the next event or end of demand. Missing recovery stays censored. This pilot threshold is not a service guarantee.
- Three seeds are three independent families. Avoid treating flows, windows, files or duplicated controls as independent trials. Thresholds and scope support engineering checks, not deployment claims.

## Verification commands

```bash
python3 -m unittest discover
python3 -m phase3.check_router
cd ../5G-enabled-IBN_code
python3 -m unittest discover
```

The Docker fixtures run three 30-second cases. A scripted peer caps one known socket, renews the rule, then releases it, disconnects, or submits an invalid cap. They verify expiry, exclusion of failed runs, subsequent forwarding and absence of stale or unrelated restrictions. These fixtures are separate from research observations.
