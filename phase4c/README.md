# Phase 4C · How much does link capacity matter?

**Sajilo bhasa ma** — 10 Mbps hamro router bata server samma ko link ho. Link thulo banauda puranai demand lai faida bhayo. Demand pani sangai badhauda dherai packet router samma nai time ma pugena. Router le pahilai radio ma kharcha bhaisakeko resource firta lyauna sakdaina.

## Results

The [24 runs](evidence/runs.csv) use two development seeds (0 and 7), each with the same 12 configurations. Each run lasts 12 seconds plus a two-second drain. The following equal-seed means describe this synthetic pilot. The repeated blocks and users are dependent observations.

| Server link | Same demand, timely UDP | Scaled demand, timely UDP | Scaled demand, timely probe replies | Scaled demand, UDP reaching edge / link capacity |
|---|---:|---:|---:|---:|
| 10 Mbps | 76.16% | 76.16% | 84.17% | 75.93% |
| 20 Mbps | 86.63% | 66.64% | 80.50% | 71.92% |
| 100 Mbps | 86.36% | 25.05% | 41.50% | 31.80% |

These rows use PASS. The same-demand comparison reuses the 10 Mbps scaled arm as its anchor. Even without any malicious demand, the 100 Mbps scaled arm generated roughly 81.6 Mbps UDP. The equivalent of 31.8 Mbps reached the edge by the end of the drain, dividing received payload by the 12-second generation interval. Of 408,031 sent packets across two runs, 248,895 were absent at gNB egress. These residuals include possible buffering and censoring. They do not identify a specific radio loss mechanism.

## What changed and why it matters

1. **Fixed ceiling.** With identical offered demand, switching from the historical 8 Mbps ceiling to a budget of 80% of the link changed timely UDP from 49.05% to 62.37% at 20 Mbps and from 10.36% to 25.05% at 100 Mbps. At 20 Mbps timely replies fell from 82.67% to 80.83%. At 100 Mbps the relative allocator installed no effective restriction. Its UDP performance matched PASS. The 80% setting is a pilot preference. No minimum throughput is reserved.
2. **Queue trade-off.** At 10 Mbps, reducing a 50-packet queue to 25 under PASS cut the mean of the two p95 waits from 24.75 to 12.19 ms. Mean shared queue drops rose from 2,529 to 2,828.5. The p95 is among dequeued target UDP packets. With a fixed packet count, link speed and packet size change the queue's delay. Keep 50 for the controller comparison. The 25-packet test uses PASS only. Its pressure counter retains the historical 25-packet mean trigger or any drop.
3. **Radio sensitivity.** At 10 Mbps, moving from 50 to 18 configured bands with the same traffic cut prompt probe replies from 84.17% to 74.00%. Fewer edge drops can coexist with worse service upstream. Never interpret an unseen packet as a successful mitigation.
4. **Prediction and safety.** The historical forecast was fitted for a specific two-flow profile and budget. It is disabled here and in Phase 5. Refit and validate on unseen load and capacity families before reuse. The legacy per-meter range is 128 kbps to 10 Mbps, separate from the aggregate allocation budget. Phase 5 declines unsupported rates. Large link capacity does not remove that actuator constraint.

## Reproduce

Use the [pinned Python setup](../phase4/README.md#reproduce) and sibling code checkout. Build the current image once for both stages. The offline command requires the existing Phase 3B toolchain image.

```bash
./simulate build Phase5
# Offline alternative
docker build --network none -f phase4b/Dockerfile.local -t 5g-enabled-ibn-simulation:phase5 .

./simulate phase4c --jobs 2
./simulate phase4c --pilot --jobs 3
./simulate phase4c --analyze results/phase4c-XXXXXXXX
python3 -B -m phase4c.publish results/phase4c-XXXXXXXX/analysis-XXXXXXXX /tmp/new-capacity-report
```

Use the actual printed paths and an unused output directory. Each analysis creates its own folder. The [registry](evidence/registry.json) records the original image and checksums. The pilot used the Phase 4B image before the opt-in v5 client reporting code was added. The current image reproduced all four seed-7 10 Mbps run summaries and their 24 block rows exactly. The old tag requires the matching source snapshot. For new runs use the Phase 5 image.

## Workload and denominators

- [Generator](__main__.py) uses 50 clients, 16 selected by seed with five times the expected share. All calibration demand is legitimate. Each UE draws 400–800 B payloads and exponential gaps. The same random streams are reused when changing capacity. Session and socket identities remain outside model observations.
- Each profile has one seeded shuffle of six two-second blocks at **20, 40, 70, 90, 120 and 150%** of reference capacity. These are expected application UDP payload rates. TCP, probes, framing, queue carry-over and background radio usage remain separate. The short blocks are transients. They do not estimate steady-state capacity. The synthetic skew, timing and percentages do not represent a measured operator distribution.
- [Block measurements](evidence/blocks.csv) group demand, path bytes and 200 ms delivery by send time. Arrival at a later stage may happen during drain. Wire usage, queue pressure and drops use interface event time. Wire usage includes all measured IP traffic plus seven bytes per PPP frame. TCP completions include the drain. Each rolling service check covers ten seconds of request starts. Missing replies count as missed.
- `scaled` and `fixed` use PASS. `relative` and `legacy` use the same adaptive controller with different budgets. `shallow` and `radio` change only queue capacity or configured bands relative to the 10 Mbps PASS anchor. The historical telemetry audit reconstructs meter and queue state. The generator check rejects a block differing by over 15% relative from its expected demand. Raw data and measured host timings stay under ignored results directories.

Next, [Phase 5](../phase5/README.md) keeps the 10 Mbps reference for comparable mixed service trials. Capacity scaling and generalization remain separate questions.
