# Phase 6C.1 decision study

This development protocol is hashed into the design before simulation. It tests whether a residual budget choice is worth learning. It does not train, select or deploy an RL agent.

## Population and intervention

Use all eight new development seeds 40–47. For each seed run mixed same-flow and separate-flow at 10 Mbps, a responsive genuine flash crowd with separate flows at 10 Mbps, and mixed separate-flow at 20 Mbps. Target ordinary UDP levels are 6 and 14 Mbps respectively. The last condition jointly changes capacity and demand. The crowd reuses the distributed event schedule without the additional mixed busy stream. Neither comparison isolates a single factor. Keep 300–309 sealed. The seed 7 smoke quintet is outside this analysis.

Each 19 s episode uses the first exogenous Phase 6B.4 slice meeting its on/off coverage rule, plus 2 s drain. Restart from zero for each budget with paired randomness, file plans, offered demand, binding, topology and delay trace. Check realized history before divergence. Paired reruns do not clone simulator state. Response to a changed action can change subsequent input and radio scheduling.

Use the balanced Phase 5 intent. The lab operator additionally authorizes exactly one flow budget at 70, 75, 80, 85 or 90 percent of the link for target UDP. The 80% arm must reproduce Phase 5. At the first decision t from 4 through 14 with three usable causal frames, valid local pressure, an authorized Phase 5 flow limit and five distinct feasible nonempty cap vectors, issue the assigned vector. Keep the version, command delays, expiry, parent and child meters and floor checks. Resume Phase 5 on the very next decision. Never force release or wait for a hidden label. Measure from decision time including actuation latency. Keep all unmatched opportunities and no-trigger groups in the coverage denominator. Do not substitute seeds.

## Endpoints and comparisons

Follow offered target UDP cohorts in [t, t+3) with their full receipt records. The primary endpoint is genuine bytes arriving within 200 ms divided by offered genuine bytes, including suppressed demand. Compare each alternative to the paired 80% arm in percentage points. A useful improvement requires at least 1 point with no deterioration in any of four safeguards. Repeat at 0.5 and 2 points. Numerical tolerance is 1e-12 on fractions.

* Ordinary bytes delivered divided by those sent from UEs during their active compromise must not fall.
* Delivered harmful bytes divided by offered harmful bytes must not rise.
* The fraction of the three post-decision edge windows with a drop or at least half-full mean queue must not rise.
* The mean of the lowest ceil(10%) of active UEs' timely genuine fractions must not fall.

No harmful demand means a separate genuine-service comparison with the two applicable safeguards only. Missing required data cannot establish a win. Never treat missing denominators as zero. Separately measure actual command installation, complete-message reward alignment and the unchanged 95% within 200 ms rolling reply stress test. A useful contrast need not reduce harmful delivery. Report strict harmful reductions separately.

## Exploratory checks

Report coverage, all contrasts, and hindsight opportunities separately from prospective choice. Compare no change, a fixed budget learned on other seeds and a two-bin rule using only preceding measured aggregate parent ingress divided by capacity, split at 1.2. Hold out all conditions from one seed together. Score each eligible training comparison +1 for a useful gain, -1 for any applicable guard regression or at least 1 point genuine loss, otherwise zero. Use 80% for missing information or fewer than three distinct training seeds in a bin. Maximize mean score with ties toward 80%, then the smaller adjustment, then lower budget. Evaluate each choice once on the held-out group. Never use condition, time, future measurements or labels to route a decision.

Average paired differences across eligible conditions within each seed then equally across seeds. Show seed support and descriptive 2.5th and 97.5th percentiles of 10,000 seed resamples with replacement (seed 6101). These intervals summarize pilot dispersion conditional on the observed predictions. They do not refit selectors, correct for searching budgets or prove generalization. No independence claim for windows, packets, training folds or conditions within seed. Keep Phase 5 regardless of the exploratory result.
