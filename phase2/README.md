# Phase 2 · Overload le genuine users lai kati asar garchha?

**Phase 1 ma** 50 ota devices le dui server samma packet pathauna sakchhan ki sakdainan bhanera check garyau. **Phase 2 ma** tehi network busy huda ra attack thapinda genuine traffic kati deliver hunchha bhanera napyau. Yo pilot ma controller le kasailai block gareko chhaina.

[Phase 2B](#phase-2b) · [Run instructions](#run) · [UDP pilot results](#pilot-results) · [Technical reference](#technical-reference)

## Phase 2B

**Ustai dekhine traffic lai kasari chinne?** Maanau 10 jana users le ekai choti live video pathauna thale. Network slow bhaye kehi apps le quality ghatauchhan. Aru apps le puranai rate ma pathairahanchhan. Rate ghataune behaviour observe garna milchha. User ko niyat packet bata confirm garna garo chha. Hamile tehi limitation test garna yo experiment banayau.

### Ekchoti kasari chalaune?

Simulation repository root bata Docker, Git ra Python 3.10+ use garne. Phase 2 ra 2B le eutai image use garchhan. Analysis ko lagi [code repo](#two-repositories) pani chahinchha.

```bash
./simulate build Phase2
python3 -m unittest phase2.test_workload
./simulate phase2b --seed 7 --scenario flash --seconds 15
```

Full pilot ko lagi `./simulate phase2b --pilot --seconds 150 --jobs 4` chalaune. Jobs ghatauda computer ma ekai choti thorai runs chalchhan. Eutai seed ko chha ota runs herna `./simulate phase2b --seed 0 --scenario all` chalaune. Saved runs feri process garna `./simulate phase2b --analyze results/Phase2B-XXXXXXXX` ma printed folder ko naam rakhne.

### Chha ota scenarios

Harek run ma same seed ko ordinary UDP traffic ra 12 genuine TCP uploads hunchhan. Compromised UE ko genuine packets pani chhuttai track hunchhan.

| Run | Additional target UDP | Ke janchne? |
|---|---|---|
| `normal` | Additional load chhaina | TCP file upload ra ordinary UDP ko reference |
| `busy` | 2–3 genuine adaptive senders per event | Heavy use ko effect |
| `mixed` | Busy workload sanga distributed overload | Busy sanga compare garera same genuine demand kati pugyo |
| `flash` | 5 wa 10 genuine adaptive senders per event | Congestion feedback payepachhi rate kati ghatyo |
| `control` | Flash kai genuine demand, rate adjustment off | Unresponsive genuine users ko difficult case |
| `attack` | Matched distributed overload | Control sanga compare garda label le observation change garyo ki garena |

Flash, control ra attack ma additional traffic ko **sender, time, size ra planned packet sequence** same hunchha. Flash ma feedback payepachhi actual sends ghatna sakchhan. Control ra attack ko receiver reports dubai on hunchhan. Dubaile rate adjust gardainan. Program le dubai runs ko UDP events, shared link state, TCP queue events, observations ra file outcomes byte-for-byte milchha ki mildaina check garchha.

### Output kasari bujhne?

| File inside `analysis/` | Meaning |
|---|---|
| `applications.csv` | Pratyek run ko planned, sent, unsent UDP bytes, ordinary delivery, TCP file completion ra queue drops |
| `controls.csv` | Same physical behaviour, different purpose bhayeko check. Matched attack ra control runs chahinchha. |
| `matched_rates.csv` | Participating UE ra second matra compare garda traffic rate le kati chhuttauna sakyo? AUC 0.5 bhane chance-level ranking. |
| `paired.csv` | Normal vs attack ra busy vs mixed ma same genuine demand ko result. `legit_demand_served` ma sender le skip gareko genuine data pani denominator ma parchha. |
| `<run>/tcp_files.csv` | Per-file attempt, connection, completion, failed/censored status, RTT samples ra repeated TCP data sequence starts |
| `<run>/feedback.csv` | Genuine UDP application le payeko round-trip feedback ra tespachhiko percentage. Yo audit data ho. |

### 150-second pilot results

Seeds 0–2, 6 scenarios, 2 s drain. The 18 runs recorded 3,329,858 UDP sends and 216 TCP attempts. All connections opened. 190 files completed and 26 were unfinished at shutdown. These are repeated observations of 36 upload plans across three independent seed families.

| Seed | Flash vs attack rate AUC | Control vs attack rate AUC | Busy → mixed legitimate target UDP goodput during overload (Mbps) |
|---|---:|---:|---:|
| 0 | 0.717 | 0.500 | 4.014 → 2.573 |
| 1 | 0.731 | 0.500 | 2.721 → 2.183 |
| 2 | 0.689 | 0.500 | 3.365 → 2.521 |

Control ra attack ko observations tinai seeds ma mile. Rate le response ko farak kehi had samma dekhayo. Sender ko niyat chhuttauna sakena. Busy bata mixed ma paired mean change −0.941 Mbps thiyo. Exploratory 95% interval −2.081 to +0.199 Mbps ma zero pani parchha.

Feedback ko tradeoff herna control ra flash compare garne. Whole-run target ma ordinary UDP byte delivery 95.64% bata 98.23% pugyo. Sender le skip gareko media samet sabai genuine requested UDP bytes ko delivery 76.77% bata 73.87% ma jharyo. Yi tin seeds ka equal-weight averages hun.

<details>
<summary>Phase 2B measurement and modelling assumptions</summary>

- **TCP** uses INET TcpSessionApp with byte-count transfers and one dedicated TcpSinkApp per file on the same target link. Twelve distinct UEs are sampled independently of UDP roles. Sizes are 128–384 KiB. Starts are uniform between 0.5 s and two seconds before the offered-load horizon. Each plan repeats across conditions. A file completes when the sink receives its last byte. Completion time includes connection setup. A failure requires a TCP failure event. An unfinished file at shutdown is censored. Completed-only percentiles can favour conditions with many censored transfers. The 4 s count uses a common minimum follow-up. Mean incomplete time counts unfinished transfers up to the end of each file's observation horizon. Repeated data segment starts use INET's sndNxt data signal as a retransmission proxy. Re-segmented overlaps may be missed.
- **UDP** models an elastic live stream in which stale frames may be skipped. A target sink sends a 32 B timestamp echo per active source at most once per 200 ms over the simulated return path. Feedback arrives at the same socket. While the stream is active, measured RTT over 80 ms halves the frame budget (integer percent, floor 25%). Otherwise it rises by 10 percentage points up to 100%. A fractional counter selects frames. A one-second candidate gap resets the budget. Missing feedback holds the previous setting. Only elastic media frames are eligible. These values are explicit pilot hypotheses. The model approximates a source response and does not implement a complete media codec or a production congestion-control protocol.
- **Accounting** keeps sender omissions separate from losses. The workload digests describe planned demand. Analysis replays the recorded percentage changes and checks each omitted index before matching actual sends to sink and queue events. `flows.csv`, `ues.csv`, `services.csv` and `totals.csv` retain UDP payload accounting. The target queue occupancy, waits, overall drops and link utilization include TCP. Router rate and active flow features count UDP, with separate TCP queue arrivals and drops. TCP transfer metrics live in their own table. Feedback logs and source decisions stay outside the model input.
- **Scope** is UDP overload affecting both UDP delivery and TCP uploads. The flash and control pair isolates rate response, not verified malicious intent. The development shortcut audit excludes the duplicate control and includes the flash crowd. The separate matched-rate diagnostic compares only full-exposure UE-seconds with ten seconds of history. These cases provide three independent pilot families. A trained policy and enforcement would require further evaluation.

</details>

## Euta device ko example

UE bhaneko phone jasto network use garne device ho. Maanau UE 12 bata eutai second ma target server tira 10 genuine packets ra 100 attack packets gaye. Yo bujhauna banayeko example ho.

- Simulator le 110 otai packet ko kaam chhuttai record garchha. Yeslai **ground truth** bhanchhau.
- 10 genuine madhye 8 ota pugyo bhane genuine packet delivery 80% bhayo. Byte delivery nikalda chai packet ko size pani ganchhau.
- Router le traffic ko speed ra queue dekhchha. Kun packet genuine ho bhanne answer model lai didainau.
- Pachi pura UE block garda bachna sakne genuine traffic pani harauchha. Tyo nuksan napna ahile dekhi separate hisab rakheko ho.

## Chaar runs kina?

Euta seed bhaneko experiment feri banauna milne number ho. Same seed bhitra ordinary packets ko send time ra size sabai runs ma milchha.

| Run | Ke hunchha? | Kaha compare garne? |
|---|---|---|
| Normal | Sabai users ko regular traffic | Network ko starting reference |
| Busy | Kehi genuine users le dherai data pathauchhan | Normal sanga compare garda genuine load ko asar |
| Attack | Regular traffic sanga overload thapinchha | Normal sanga compare garda attack ko asar |
| Mixed | Busy run kai genuine traffic sanga attack pani hunchha | Busy sanga compare garda same demand ma attack ko asar |

**Busy ra Mixed** hamro main comparison ho. Normal ra Mixed matra compare garda genuine demand pani badlinchha. Kun change le kati asar garyo bhanna garo hunchha.

## RL le ghadi herera answer nasikos bhanera ke garyau?

1. Attack ko suru, duration, participating UEs ra intensity seed anusar badlinchha. Surumai attack huna sakchha. Normal ra Busy ma attack kahile pani hudaina.
2. Model ko lagi router le dekheko recent traffic, queue ra link ko data rakhyau. Time, UE number, port, seed ra labels chhuttai rakhyau. 10 seconds ko history pugepachhi matra observation dinchhau. Pahilo 9 seconds ko service pani evaluation ma ganchhau.
3. Eutai seed ko sabai runs eutai split ma rakhchhau. Pilot ma dui seeds bata rule sikera tesro ma check garyau. Palo palo tinai seeds lai bahira rakhyau.
4. Time matra, identity matra ra traffic rate matra use garera pani prediction check garyau. Future RL policy ko lagi yo test feri garnuparchha.

## Result files kasari padhne?

| File | Simple meaning |
|---|---|
| `totals.csv` | Kati packet pathayo, kati pugyo, kati router queue ma drop bhayo? |
| `paired.csv` | Same seed ra same seconds ma attack thapda ke badliyo? Target ko `mixed` ra `during` rows bata suru garne. |
| `summary.csv` | Tin seed ko average change. Negative goodput delta bhane genuine data kam pugyo. |
| `leakage.csv` | Time, identity wa rate bata kati sajilai guess garna sakiyo? `busy_fpr` le genuine busy cases kati galat flag bhaye dekhauchha. |
| `<run>/observations.csv` | Future controller lai dina milne measurements |
| `<run>/ground_truth.csv` | Prediction janchna use garne actual behaviour |

**Goodput** bhaneko harek second ma destination samma pugeko genuine payload ho. **Delay** bhaneko pugna lageko samay ho. **Jitter** le consecutive packets ko delay kati badliyo dekhauchha. **Queue** bhaneko link free huna parkheka packets ko line ho.

Window sakinda aaipugena bhane packet arko second ma aauna sakchha. Tesaile packet ID le delivery track garyau. 2 seconds bhitra napugnu, queue bata drop hunu ra simulation sakindasamma delivery confirm nahunu farak measurements hun. Yi counts overlap garna sakchhan.

## Pilot results

The 12 evaluation runs used 300 seconds plus drain, seeds 0–2 and four scenarios per seed. Replay checks covered 4,364,074 sends. The resulting 349,200 feature rows share three independent workload families.

| Seed | Full attack seconds | Busy target goodput (Mbps) | Mixed target legitimate goodput (Mbps) | Genuine byte delivery for active sources, busy → mixed | Clock-only AUC |
|---|---:|---:|---:|---:|---:|
| 0 | 143 | 4.130 | 2.798 | 99.9% → 52.7% | 0.529 |
| 1 | 124 | 2.894 | 2.358 | 87.7% → 60.2% | 0.500 |
| 2 | 126 | 3.698 | 2.820 | 99.8% → 66.9% | 0.636 |

The mean paired difference was −0.915 Mbps (SD 0.399, exploratory 95% interval −1.908 to +0.077). All seeds showed a decline. The interval includes zero. The reference delivery percentages use the same sender identities and time windows as the mixed case.

The rate rule flagged all 2,114 eligible busy legitimate UE-seconds across held-out families even though the overall false-positive rates were 1.22–1.33%. These counts describe decisions per second. No traffic was blocked.

The seed 2 clock score prompted an exploratory check. Freeze each learned time lookup and rotate the clock assigned to all held scenarios together over the 291 eligible seconds. The 290 nonzero offsets retain class counts and event ordering modulo wrap. Seed 2's 95th percentile shifted AUC was 0.670. The offsets are correlated controls on the same data. This check cannot rule out indirect timing shortcuts in a future sequential policy.

## Reviewer ko kun issue address bhayo?

| Concern | Phase 2 ma gareko kaam | Ajhai baaki |
|---|---|---|
| R1, R2, R4 · Dataset counts mildainan | Seed, schedule, source hash, packet ID ra sink totals verify garyau | Purano paper ko figure ra table ko discrepancy original records bata reconcile garne |
| R2 · Small topology, limited QoS evidence | 50 UE, 2 cells ma UDP QoS ra Phase 2B ma genuine TCP uploads measure garyau | Broader topology, other attack types ra mitigation pachhiko QoS |
| R2, R4 · Leakage ra variability | Whole-seed splits, matched comparisons, timing checks ra pilot interval | RL checkpoint validation, final held-out evaluation ra training variability |
| R4 · High rate lai attack manne shortcut | Busy genuine traffic ra rate-only baseline compare garyau | Better detector ra genuine-user restrictions ko actual evaluation |
| R1, R2, R4 · Policy ra actual action farak | Future comparison ko lagi uncontrolled reference banayau | Network-side rules, confidence gate, failed actions, latency ra recovery |
| R1, R2, R4 · RL ra IBN contribution | Causal measurements ra service outcomes tayar garyau | State transitions, reward, intent conflicts, model comparisons ra ablations |

Reviewer 3 ko blockchain ra physical 6G comments yo experiment ko scope bahira chhan.

## Run

Use Linux, Docker, Git and Python 3.10+ with the standard library. Run from the checkout root. The project Dockerfile pins OMNeT++, INET and Simu5G. The Phase 2 image has a separate tag. The launcher checks its simulation sources against the working tree, runs by image ID with Docker networking disabled and writes under `results/Phase2-*`.

```bash
./simulate build Phase2
python3 -m unittest phase2.test_workload
./simulate phase2 --seed 7 --scenario mixed --seconds 16
./simulate phase2 --seed 0 --scenario all --profile training
./simulate phase2 --pilot --jobs 4
```

The default is one mixed 300-second run, seed 0, evaluation profile and one worker. The pilot fixes seeds 0–2 and four scenarios. Worker count changes concurrency only. Each run adds a 2 s drain. Use at least 10 s of traffic for a complete observation history. Short runs exercise the pipeline and may contain few or zero complete attack windows. Allow several GB for the full evaluation pilot.

Use `--simulate-only` to defer extraction. Reprocess an experiment with `./simulate phase2 --analyze results/Phase2-XXXXXXXX`, substituting the directory printed by the launcher. The analysis is published after all checks pass. A repeat creates a new analysis directory. Inspect a failed run's `simulation.log` and rerun that seed with `--scenario all` for a fresh matched family.

## Two repositories

`5G-enabled-IBN_simulation` le traffic generate garchha, network chalauchha ra raw results save garchha. `5G-enabled-IBN_code` le saved data verify garera analysis tables banauchha. Duita folder side by side rakhe launcher le code repo aafai khojchha. Aru thau ma rakhe `IBN_CODE_DIR` set garne.

To transfer an experiment, keep the whole experiment folder together. New runs include `exchange.json`. To prepare older runs, use the matching workload generator in the simulation checkout. Replace `EXPERIMENT` with the actual folder name.

```bash
python3 -m phase2.export results/EXPERIMENT
cd ../5G-enabled-IBN_code
python3 -m unittest discover
python3 -m ibn ../5G-enabled-IBN_simulation/results/EXPERIMENT
```

The code repo can read an exported experiment without Docker or the simulation checkout. Schema v1 ties the manifest and schedule to their SHA-256 hashes. The analysis checks packet roles against the original workload digests. Keep the export, timestamps and ground truth outside model inputs.

## Technical reference


<details>
<summary>Workload generation, matched seeds and split assignments</summary>

## Experimental design

[Phase2Network](../simulations/networks/Phase2Network.ned) inherits the two-cell, 50-UE Phase 1 network. [phase2.ini](../simulations/phase2.ini) includes the original configuration. Both server links run at 10 Mbps with separate 50-packet queues. Each UE uses one socket per service. The new UDP app replays only simulated send times and payload lengths. Sequence numbers and source ports identify packets for auditing.

| Scenario | Ordinary traffic | Busy additions | Overload additions |
|---|---|---|---|
| normal | Both services | | |
| busy | Both services | Target | |
| attack | Both services | | Target |
| mixed | Both services | Target | Target |

- Ordinary traffic uses Phase 1's payload ranges, exponential interarrival means and randomized initial starts. Python generates the traces in advance. Phase 2 normal is the paired reference for Phase 2.
- Each role has 2–4 events on a randomly rotated circular timeline. An event occupies 28–62% of its randomly weighted segment. A wrap produces two clipped pieces with the same event number and participants. There is no guaranteed clean prefix, attack order or recovery interval. Busy timing is resampled until the two schedules overlap for at least 5% of the horizon. Both busy and mixed use that same accepted schedule.
- Overload events use 5 or 10 randomly chosen sources sharing an expected 9–12 Mbps of additional payload. Busy events use 2–3 randomly chosen UEs at 0.9–2.4 Mbps each. Both additions use 400–800 B packets and exponential intervals. These synthetic pilot ranges put expected aggregate demand across the target capacity and overlap individual rates. A UE may be in both groups. Timing and offered rates are assumptions for calibration.
- [workload.py](workload.py) derives separate pseudorandom streams from a stable hash of seed, purpose and relevant event or port. A role's packet digest must match across scenarios that include it. OMNeT++ uses the family seed for the network. Network event order can diverge under changed demand. Pairing guarantees the same exogenous application demand, with radio and queue effects measured as outcomes.
- Seeds 100–119 are reserved for training, 200–204 for validation and 300–309 for final testing. All other allowed seeds are development. One entire seed family belongs to one split. Reserve final seeds for the frozen protocol. Split counts are planning allocations. Algorithm initialization seeds belong to the later training design.

</details>


<details>
<summary>File dictionary and measurement definitions</summary>

## Data and accounting

Each run directory contains a manifest with run ID, seed, split, configuration, source hashes, Git HEAD, Python version, image ID and packet digests. Preserve the checkout including uncommitted source files when transferring an experiment. The effective configuration is also in the native scalar file. Keep the schedule, raw data and manifests together.

| Location | Contents |
|---|---|
| `traffic_schedule.json` | Realized intervals, source sets, proportions and expected load by event |
| `exchange.json` | Schema version, manifest and schedule hashes, and one role per planned UDP packet in each input file, including unsent frames |
| `analysis/provenance.json` | Simulation and analysis Git revisions and input manifest hashes |
| `input/`, `packets.csv`, `link.csv` | Replay inputs, per-packet simulator events and PPP state changes for reconciliation. Time unit is ns. A missing packet event is −1. |
| `analysis/<run>/observations.csv` | Causal router measurements for complete histories, with no metadata columns |
| `observation_keys.csv` | Corresponding UE, service and second in the same row order. Keep keys outside learned inputs. |
| `ground_truth.csv` | Exposure fractions plus legitimate and overload packet counts by UE, service and send second |
| `packet_truth.csv.gz` | Evaluation/debug packet role, sequence, sender and active-source status at send time. Training uses exported labels without writing this packet table. |
| `flows.csv`, `ues.csv`, `services.csv` | Retrospective one-second metrics including the drain. Service rows add time-weighted queue occupancy, utilization, queue delay and active flows. |
| `flow_totals.csv`, `verified.json` | Observed first-to-last send span and counts, plus reconciled service totals |
| `analysis/totals.csv` | Packet accounting across runs |
| `analysis/paired.csv`, `summary.csv` | Available matched contrasts and independent-seed statistics |
| `analysis/leakage.csv`, `time_distribution.csv` | Development-only shortcut checks when sufficient classes and families exist |
| `analysis/rate_distribution.csv` | Observed target rates in ordinary, busy, overload and simultaneous busy/overload UE-seconds, including silent windows |

The training profile limits native vectors to the recorder. Evaluation adds native queues and sinks. Debug enables extensive protocol vectors. All profiles retain the packet audit for reproducibility. Model-facing data uses aggregated windows.

Each second denotes the half-open interval [s, s + 1). Arrival goodput uses received legitimate payload bytes × 8 per second. Send-cohort delivery tracks each sequence across windows through the end of the drain. A deadline miss means no delivery within 2 s of sending, including eventual arrivals beyond 2 s. This is an accounting threshold. Confirmed router overflows and packets still unaccounted for at shutdown are separate counts. The latter may include upstream drops and in-flight packets.

Delay is one-way from app creation to sink receipt. Jitter is mean absolute change between consecutive delays in arrival order per flow, carrying the previous sample across seconds. Legitimate jitter uses only legitimate packets. Aggregation weights individual samples or pairs. Percentiles use nearest rank. Empty cells mean insufficient observations. Queue wait samples become available at dequeue. Utilization integrates actual PPP transmission state, including framing time.

The packet audit reconciles the exported inputs, source counts, Phase 1 recorder totals, native sink packets and bytes, queue pushes, pulls, overflows, mean occupancy and link utilization. Preserve all raw files for reanalysis.

</details>


<details>
<summary>Evaluation rules and statistical assumptions</summary>

## Evaluation rules

- Each full active second is compared to the same second in the matched reference. The comparison also reports up to 10 adjacent clear seconds before and after an event. It omits partial boundaries and ambiguous overlaps between the two flanks. Missing periods do not produce rows. Before/after windows can include residual congestion.
- `active_source_legit_delivery` is the byte delivery fraction by drain for genuine sends from UEs participating throughout that second. The reference uses the same UE set and times. It includes the background service on its own row. A missing denominator stays missing. The per-UE fifth percentile includes all 50 users, including zero-delivery users.
- `summary.csv` averages within-seed goodput differences with equal seed weights. For the three-family pilot it gives an exploratory two-sided 95% Student t interval with two degrees of freedom. The approximation assumes independent, approximately normal paired differences. Three points provide limited evidence for that assumption. Do not use per-window rows as independent repetitions.
- Observations become available at the end of each second after ten full seconds. They use router arrivals, interarrival gaps, completed queue observations, link state, and trailing 5 s and 10 s rates. Packet sizes and gaps have population standard deviations. The first nine windows remain available for evaluation. Future learning code must exclude keys, row numbers, schedules, role labels, episode clocks, cumulative counters, raw per-packet events and retrospective metrics.
- For each held-out development seed, the remaining families estimate attack frequencies per time decile and per UE with add-one smoothing. AUC near 0.5 suggests weak ranking by that specific shortcut. It cannot exclude all indirect timing information. A rate-only threshold maximizes sensitivity plus specificity on other families. Its busy false-positive rate uses fully busy, attack-free target UE-seconds. Full attack exposure is the positive class. Boundary windows are excluded. These are flow-level diagnostics. A positive flow can contain genuine packets.

The original Phase 2 pilot measures UDP impact before enforcement. Phase 2B adds genuine TCP uploads. Control, intent validation, RL training and post-mitigation effects require separate experiments.

</details>
