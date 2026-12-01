# Adaptive GA-MCTS: diagnostic of the 295 s median planning time (BENCH_COMP 99)

Written 2026-12-02. This is a read-only diagnostic: nothing was retrained, no threshold was changed, no planner or verifier was run, and no existing result was modified.

**Sources:**
- R11 sealed online traces `~/r11/out/mixed_online/trace_*.jsonl` (Blackwell), filtered to the 99 roots and the GA-MCTS-ADAPT arm;
- budget-only GA-MCTS traces `~/r11/out/mixed/trace_*.jsonl`;
- sealed `CHECKPOINTS` / `selection` / `phys` (verified labels) under `kgt3/r11/reports/a3_mixed/{budget,online}`;
- the fixed-budget rerun `kgt3/r11/reports/mcts_rerun` (`EVAL_RESULTS.json` and `anytime_trajectories.tgz`);
- DEV calibration data: pilot (`~/r11/out/pilot`, `~/r11/out/ext`) and Stage 1 (`reports/stage1`);
- fresh held-out data `~/r11/out/fresh_all`;
- outcomes and strata from the R12 registry.

The script `diag.py` reproduces every number. Per-scene data is in `ADAPT_295S_PER_SCENE.csv`, aggregates in `ADAPT_295S_SUMMARY.json`.

**Run definitions.**
- **Adaptive run:** R11 A3 `GA-MCTS-ADAPT`. G-CAL τ = 0.8 is checked online at 1/2/5/10/20/30/60/120/180/300 s. Seed 0, R10-freeze models, H_max 12, horizon 300 s, exact DP for m ≤ 8, PW fix on.
- **"Budget-300":** the matched budget-only arm `GA-MCTS`. Its configuration is identical except that it has no stop rule.

**Why the number is 295 s.** `planners.plan` reserves 5 s for selection, so the search deadline is horizon − 5 s = 295 s. "Median 295 s" therefore means that **more than half of the scenes (50/99) ran into the hard search deadline.**

---

## 1. Termination reasons

| Stratum | Reliability stop (p ≥ 0.8) | Time budget (295 s) | Search space exhausted | Total |
|---|---|---|---|---|
| L4 (K4) | **39** (35 succ.) | 24 (13 succ.) | 5 (3 succ.) | 68 |
| L5 (K5) | **3** (1 succ.) | 26 (11 succ.) | 2 (2 succ.) | 31 |
| All | 42 (36 succ.) | 50 (24 succ.) | 7 (5 succ.) | 99 |

Planning wall by termination reason (s):

| Termination | Median | Mean | p90 | Range |
|---|---|---|---|---|
| Reliability stop | **2.76** | 18.4 | 60.3 | 1.0–121.8 |
| Time budget | 295.02 | 295.0 | 295.04 | 295.0–295.2 |
| Exhausted | 261.1 | 265.3 | 282.9 | 247.7–285.2 |

- **Median by stratum:** L4 60.3 s (mean 134 s); L5 **295.0 s** (mean 266 s). The 295 s median is mostly an L5 phenomenon, plus 24 L4 deadline runs.
- **Timing of the 42 reliability stops:** 25 stopped within 3.5 s. Stop lag (the stop checkpoint minus the first moment the incumbent had p ≥ τ) has median 1.0 s and maximum 57.6 s; the lag comes from the checkpoint grid.

## 2–3. Discovery of the final plan, last improvement and termination (per scene in the CSV)

- **Final assignment vs final order.** The final unordered assignment and its execution order (the chunked order the DP returned) are discovered at the same evaluation in every scene. Each assignment is evaluated exactly once, and the exact grouped DP returns its order immediately. So order discovery is never a separate bottleneck.
- **Last energy improvement.** The time the incumbent last changed equals the discovery time of the final plan, up to the floor.

| Group | n | Final plan first found (median / p90 s) | Last E improvement (median s) | Termination (median s) | Idle after last improvement (median / mean s) |
|---|---|---|---|---|---|
| All | 99 | 30.0 / 225 | 29.9 | 295.0 | 46.7 / 102 |
| **Physically successful** | 65 | **19.6** / 202 | 19.6 | 60.3 | 6.4 / 78.9 |
| **Physically unsuccessful** | 34 | **103.3** / 253 | 103.3 | 295.0 | 153.5 / 146 |
| L4 successful | 51 | 10.5 / 139 | 10.5 | 20.4 | 1.6 / 60.4 |
| L4 unsuccessful | 17 | 37.4 / 173 | 37.4 | 295.0 | 121.7 / 147 |
| L5 successful | 14 | 128.4 / 228 | 128.4 | 295.0 | 166.7 / 146 |
| L5 unsuccessful | 17 | 115.6 / 241 | 115.6 | 295.0 | 158.9 / 146 |

**The 50 time-budget scenes:**
- The final incumbent was found before 60 s in 19 scenes, between 60 and 180 s in 18, and after 180 s in 13.
- After their last improvement they idled a median **189 s** (p90 290 s) with no change to the returned plan.
- Of the 24 that succeeded, 9 had found the final plan before 60 s, 9 between 60 and 180 s, and 6 after 180 s. All 6 late ones already held a different verified-successful incumbent at 180 s (see section 8).

**Termination by outcome:**
- successes: 36 reliability stops, 24 time-budget runs, 5 exhausted;
- failures: 6 reliability stops, 26 time-budget runs, 2 exhausted.

## 4. Best-so-far energy and calibrated reliability against time

Plots: `p4_energy_reliability_vs_time.png` (step trajectories per scene, L4 and L5 panels, coloured by physical outcome) and `p4_max_reliability_hist.png`.

**Highest calibrated reliability reached during search:**
- across all 99 scenes: median 0.79, mean 0.70, p10 0.40, p90 0.90, max 0.95;
- **53/99 scenes never reach 0.8**: 27/68 L4 and **26/31 L5**. Of these 53, **25 were physically successful** and 28 failed;
- the 50 time-budget runs: max p median 0.63 (p90 0.79). 24 of them succeeded.

**By returned length m (max p, median):** m=3 0.76, m=4 0.83, **m=5 0.70, m=6 0.48**.

The binding constraint is the length term of G-CAL. The model is

p = σ(−1.377 − 1.449·log(E + 1e-3) − 0.594·m + 0.255·[m ≥ 6]).

p ≥ 0.8 therefore needs the energy at or below these values:

| m | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|
| Max E for p ≥ 0.8 | 0.042 | 0.028 | 0.018 | 0.014 | 0.009 | 0.006 |

For m = 5 this means the product of chunk pX·Y must be at least 0.982. In the DEV fit data, **no** incumbent of length ≥ 5 ever reached p ≥ 0.8 (0/307). The rule was effectively selected as an m ≤ 4 stop rule, and with no futility stop (declared, R11_POLICY_OBJECTIVES) every other scene falls back to the full budget.

**Scenes that reached τ but did not stop.** Four scenes reached p ≥ 0.8 only between 225 and 273 s, which is after the last reachable checkpoint (180 s). The 300 s checkpoint can never fire because the search ends at 295 s. They ran to the deadline; all 4 succeeded.

## 5. Calibration of the logistic stop model (K4 / K5; multiplicative chunk energy)

Plot: `p5_calibration_reliability.png`. Items are distinct verified checkpoint incumbents, scored with the frozen G-CAL. Nothing was refit.

**Sample sets:**
- **DEV** = the 1,025 STOP_DEV fit items (in-sample; this reproduces the freeze n exactly);
- **MIXED comp99** = budget and online GA-MCTS paths on these 99 roots (dev-exposed, not used for fitting);
- **FRESH** = AUDIT + TEST GA-MCTS / ADAPT arms (held out).

**exp(−E)** is the naive multiplicative "product of chunk executabilities × Y".

| Set | Length | n | Mean pred. p | Observed | Mean exp(−E) | Brier | ECE | Success when p ≥ 0.8 | Success when p < 0.8 | AUROC |
|---|---|---|---|---|---|---|---|---|---|---|
| DEV (in-sample) | all | 1025 | .332 | .332 | .584 | .080 | .022 | .944 (213) | .171 | .95 |
| | m=4 | 329 | .492 | .477 | .739 | .117 | .056 | .931 (102) | .273 | .92 |
| | m=5 | 168 | .179 | .196 | .588 | .106 | .061 | — (**0**) | .196 | .89 |
| | m≥6 | 139 | .086 | .086 | .619 | .062 | .016 | — (0) | .086 | .85 |
| MIXED comp99 | all | 455 | .505 | .442 | .851 | .169 | .071 | .848 (105) | .320 | .84 |
| | m≤3 | 147 | .309 | .204 | .710 | .135 | .111 | .833 (6) | .177 | .83 |
| | m=4 | 211 | .623 | .559 | .908 | .187 | .097 | .845 (84) | .370 | .81 |
| | m=5 | 85 | .579 | .600 | .945 | .177 | .037 | .867 (15) | **.543** | .79 |
| | m≥6 | 12 | .310 | .167 | .909 | .206 | .245 | — | .167 | .35 |
| FRESH (held-out) | all | 117 | .689 | .684 | .892 | .095 | .034 | .930 (71) | .304 | .92 |
| | m=4 | 34 | .766 | .765 | .960 | .143 | .034 | .864 (22) | .583 | .70 |
| | m=5 | 23 | .306 | .261 | .705 | .119 | .111 | 1.0 (2) | .190 | .87 |
| FRESH long 18 | all | 26 | .719 | .654 | .959 | .169 | .149 | .929 (14) | .333 | .81 |

**Returned plans of the adaptive run:**

| Returned length | n | Mean p | Observed | Successes with p ≥ 0.8 | Successes with p < 0.8 |
|---|---|---|---|---|---|
| m=4 | 55 | .78 | .73 | 35/39 | 5/16 |
| **m=5** | 30 | .59 | **.70** | 3/4 | **18/26** |
| m≥6 | 7 | .38 | .14 | 0/0 | 1/7 |
| m≤3 | 7 | .72 | .43 | 2/3 | 1/4 |

The 42 accepted stops succeeded 36 times (**14.3 % accepted-stop failure** on comp99), against 2.9 % in the LORO selection on DEV.

**Reading:**
- **The raw multiplicative energy is badly overconfident for long plans.** Mean exp(−E) is .85–.96 for m ≥ 4, while observed success is .17–.77. The logistic recalibration with the −0.594·m term is necessary.
- **On average, G-CAL is acceptably calibrated for m = 4 and m = 5**, on held-out FRESH data (m=4 .77 vs .77) and on comp99 (m=5 .58 vs .60). On comp99 it is moderately overconfident for m ≤ 3 and m = 4, by about 6–11 points.
- **Above τ it is somewhat overconfident on comp99:** .85 observed vs .87 predicted per item, and 86 % per accepted stop vs a design target of ≥ 95 %.
- **For K5 it is support-limited, not just miscalibrated.** DEV contains no m = 5 item with p ≥ 0.8. On comp99, m = 5 incumbents in the 0.6–0.8 band succeed about 73 % of the time (bin n = 30), yet the rule can never accept them.
- **For m ≥ 6 the evidence is too thin to calibrate:** 12 MIXED items and 8 FRESH items, with AUROC < 0.5.

## 6. Computational breakdown

Totals over the 99 adaptive runs, 17,381 s of wall time in all.

| Component (`mcts_ga.Search.tm`) | Seconds | Share of wall |
|---|---|---|
| **`eval_need`: hypothetical-scene construction (`views.rebase`) + neural chunk pX inference + cache bookkeeping, one batch per scene U** | **16,608** | **95.6 %** |
| `select`: UCT tree policy, *including* the `prior_y` Y-prior inference of child expansion (280 s) | 284 | 1.6 % |
| `eval_dp`: exact grouped subset DP over the cached costs | 203 | 1.2 % |
| `eval_short`: m ≤ 3 permutations | 130 | 0.75 % |
| K ≤ 3 floor (separate model instance) | 31 | 0.18 % |
| `prefetch` + `eval_y` | 4 | 0.03 % |

**Per-scene search effort:**
- median 62 MCTS iterations of 32 sets each (p10 6, p90 295);
- median 1,088 evaluated assignments;
- median 1.08 s per iteration (p90 4.8 s, max 8.4 s).

**Evaluated sets by size:** m4 31,105; m5 19,391; m6 3,854; m7 37.

**Exact-DP readout requests.** The theoretical N_X(m) is 128 / 480 / 1,632 / 5,152 readouts per set for m = 4 / 5 / 6 / 7. Requests split by set size as follows: m=4 20 %, **m=5 47 %**, **m≥6 33 %**. Yet m ≥ 6 returned plans succeed 1/7.

**Cost per readout:**

| Run | Concurrent processes on one GPU | ms per unique readout | ms per scene batch | Readouts per batch |
|---|---|---|---|---|
| Adaptive run (from the logs) | 10 | **2.95** | **23.3** | 7.9 |
| Budget-300 (same configuration) | 10 | 3.14 | 24.0 | — |
| Fixed-budget rerun (R9, H5) | 4 | 1.58 | 10.5 | 6.7 |
| Isolated pilot DP profile (`dp.jsonl`, same R10 models, fresh cache) | — | 0.16–0.57 | 4.8–6.3 | — |

So a readout costs **about 4–5× more per scene batch in the A3 run than in isolation.** This is consistent with contention among 10 planners sharing one GPU and CPU; process CPU-s ≈ wall, i.e. busy-waiting.

**Are equivalent chunk evaluations repeated?** Not exactly-equivalent ones:
- `compose.Scores` caches px by (placed set U, ordered chunk) for the whole root;
- 11.03 M of 16.72 M requested readouts (**66 %**) were cache hits;
- a further 74,547 (0.45 %) were duplicate requests coalesced within the same batch;
- only 5.61 M unique readouts reached the network.

Real redundancy exists only at a coarser level:
- one network forward pass per scene U, with about 8 chunks per batch, so batches are small;
- no sharing across roots, runs or arms;
- the floor uses a separate model instance (23 k readouts per root, 0.2 % of time);
- (U, C) pairs that differ only in objects irrelevant to C are not treated as equivalent. Whether they could be is a modelling question, not a bug.

**Not in the logs:** the split of `eval_need` into scene construction vs GPU forward vs Python bookkeeping, and the GPU utilisation per process. The cheapest way to get it (not run): a `cProfile` + `torch.cuda.synchronize()`-bracketed timer around `views.rebase` and `fz.score` inside `Scores.need`, on 3 comp99 roots × 60 s, one process, Blackwell CPU 20–23, compared against 10 concurrent copies. That is about 15 GPU-min.

## 7. Adaptive (65/99) vs fixed-budget (66/99 @ 60 s, 69/99 @ 180 s): not the same configuration

The configurations below were established from `mixed_bw.sh` / `pilot.py` / `bw.sh` vs `rerun_bw.sh` / `mcts_rerun.py` / `anytime.py`, plus the model file sha256 sums on Blackwell.

| | Adaptive run (`GA-MCTS-ADAPT`, A3) | Fixed-budget rerun (`mcts_rerun`, Amendment 1) |
|---|---|---|
| X model | `~/r11/models` 3d_G1_hi_base_s2 **d601b07d…** (R10 freeze, sha-pinned) | `~/mcts_poc/models` 3d_G1_hi_base_s2 **de45d683…** (R9) |
| cVAE proposals | **4ea33f79…** | **7c750edb…** |
| Base / XY model | **d9f482ef…** | **2b30ece5…** |
| Config | `reports/r10/comp_configs/main.json` | `reports/final/r8c_config.json` (same spec names and fields) |
| Horizon cap H | H_max 12 → **H_eff 4–9** per root | **H = 5** (PL.CFG default) |
| DP | exact for m ≤ 8 (hcap) | exact (m ≤ 5) |
| Horizon / budgets | one 300 s run (295 s search); online stop | one 180 s trajectory (175 s search); 60 s = incumbent reconstructed at 59.5 s of that same trajectory |
| Seed / MCTS config | seed 0, c 0.2, PW | seeds 0, 1, 2; c 0.2, PW (s0 = 66 / 69, s1 64 / 69, s2 66 / 69) |
| PW dead-selection fix | on | on |
| K ≤ 3 floor | `r53.floor_fn`, R10 model, inside the timed region | `r53.floor_fn`, R9 model, inside the timed region |
| Verifier | R11_EXT_12 (≤ 12 relocations; 48/48 parity with old) | historical R8C/R6 contract (≤ 6 relocations; sufficient at H5), X + Y + replay |
| Host / concurrency | Blackwell, **10** planners on one GPU | Blackwell, **4** planners on one GPU |
| Code | `pilot.py` + `trace.Tracer` (online stop hook) + hcap | `mcts_poc/anytime.py` + pwfix |

The public rows of the 99 roots are byte-identical in both runs.

**Same-configuration comparison:**
- Budget-300 GA-MCTS reaches 66/99. The adaptive run reaches 65/99: 62 both, 3 adaptive-only, 4 budget-only, 30 neither.
- 6 of the 7 discordant scenes are reliability stops: 3 where stopping kept a success that budget-only later replaced with a lower-E failure, and 3 where stopping kept a failure that budget-only later repaired.
- The 7th (an L5 time-budget scene) is search-path nondeterminism: the same seed but a different number of evaluations within 295 s (for example 1,019 vs 1,005 evaluations on the first L5 root).
- On the *same* configuration's budget path, verified success is:

| Time | 1 s | 5 s | 10 s | 20 s | 30 s | **60 s** | 120 s | **180 s** | 295 s |
|---|---|---|---|---|---|---|---|---|---|
| Successes | 26 | 42 | 46 | 53 | 54 | **57** | 62 | **63** | 66 |

So with R10 models and H ≤ 12, **60 s gives 57 and 180 s gives 63, not 66 and 69.**

**Rerun vs adaptive, scene by scene:**
- vs rerun s0 @ 60 s: 53 both, 12 adaptive-only, 13 rerun-only;
- vs rerun s0 @ 180 s: 54 both, 11 adaptive-only, 15 rerun-only.

These large discordances (lists in the summary JSON) are what a different model and domain would produce, not a stop-rule effect.

**Explanation.** The 66 / 69 numbers come from a smaller search space (H = 5, exhausted on 48/99 roots within 175 s) and different (R9) checkpoints, with 2.5× fewer concurrent planners. In the adaptive configuration the domain admits 6- to 9-move sets, which are expensive to evaluate (section 6) and rarely right (1/7 m ≥ 6 returns succeed). That configuration is slower to reach the same success: 57 at 60 s.

**Not separable from the existing logs:** how much of the gap is due to the models vs to H. The cheapest test (not run) is the adaptive configuration with `--H 5` on the 99 roots, seed 0, or the R9 models at H 12. Each costs about 1.4 GPU-process-h at 4 lanes for 180 s.

## 8. Are early successes replaced by lower-energy failures?

Labels are the verified checkpoint incumbents (X, endpoint Y and replay), on the sealed same-path checkpoints.

**Adaptive path.**
- 71/99 scenes have at least one verified-successful incumbent at some checkpoint; 65 end successful.
- **6 scenes found a verified success and later replaced it with a lower-E plan that failed:**

| Scene | Verified success at | Then |
|---|---|---|
| r8bg-w0017-s002 | 1 s | F from 2 s onward |
| r8bw-w0035-s001 | 1 s | F from 2 s onward |
| r8bw-w0046-s000 | 1–30 s | F from 60 s |
| r8bw-w0003-s000 | 5–30 s | F from 60 s |
| r8bp-w0008-s007 | 20–30 s | F from 60 s |
| r8bw-w0002-s003 | 20–30 s | F from 60 s |

- 5 of these 6 are time-budget runs and 1 is exhausted.
- In total there are 10 S→F and 44 F→S transitions between consecutive checkpoints.

**Budget-300 path.**
- 74/99 scenes are ever successful; 66 end successful.
- 8 scenes were successful and then replaced by a failure.
- In total there are 13 S→F and 53 F→S transitions.

**Rescue vs harm of continuing beyond a cut-off (adaptive path, final vs the incumbent at t):**

| Cut-off t | 20 s | 30 s | 60 s | 120 s | 180 s |
|---|---|---|---|---|---|
| Scenes rescued after t | 14 | 13 | 8 | **2** | **0** |
| Scenes harmed after t | 4 | 4 | 0 | 0 | 0 |

- Every replacement harm happens before 60 s: the low-E but physically infeasible competitor is found early.
- After 120 s continuation changes the outcome of only 2 scenes, and after 180 s of none, while about 50 scenes keep running up to 295 s.
- Caveat: 11 online-path checkpoint points are unverified (QUEUED, not run) and are counted as not-success here. The budget path is fully verified, and its cut-off rescue/harm is similar: 120 s → +4/−0; 180 s → +3/−0.

## Verdict: what consumes the 300 s

1. **Primary cause: unnecessary continuation, structurally forced by the stop rule.** 57/99 runs never stop by reliability: 50 hit the 295 s deadline and 7 exhaust the space at about 260 s.
   - 53/99 never reach τ = 0.8, including 26/31 L5 scenes, because G-CAL's −0.594-per-move term makes τ unreachable for m ≥ 5 unless E ≤ 0.018. The rule was selected on DEV data containing no such item.
   - There is no futility or stagnation stop, so these runs default to the full budget.
   - The continuation buys little: the deadline runs idle a median 189 s after their last energy change, and on the same path continuation after 120 s rescues 2 scenes and after 180 s none.
   - A further 4 runs crossed τ only after 180 s, when no checkpoint was reachable before the 295 s deadline.
2. **Contributing cause: expensive energy evaluation.**
   - 95.6 % of all planning time is chunk-pX readouts on hypothetical scenes, at 2.95 ms per readout (23 ms per scene batch) under 10-way GPU sharing, versus about 0.2–0.6 ms isolated.
   - That leaves only a median 62 MCTS iterations per scene.
   - m ≥ 5 sets consume 80 % of DP readouts (m ≥ 6 alone 33 %, for 1/7 success).
   - The cost is real but explains *slowness to find* L5 plans (median 115–128 s), not the decision to keep running after finding them.
   - Exact duplicate chunk evaluations are not the problem: 66 % cache hits, zero repeats.
3. **Calibration: adequate on average, binding in the wrong place.**
   - On held-out FRESH data G-CAL is well calibrated for m ≤ 4 (ECE .03; 93 % success when p ≥ .8).
   - On comp99 it is mildly overconfident for m ≤ 4 (accepted-stop failure 14 % vs 2.9 % at selection; 3 of the 6 failed stops would have been repaired by continuing).
   - It is **underpowered rather than wrong for K5**: comp99 m=5 incumbents with predicted p 0.6–0.8 succeed about 73 %, and 18/26 returned m=5 plans with p < τ succeeded, yet the rule never accepts them.
   - The uncalibrated multiplicative energy, exp(−E) of about .9–.96, would be grossly overconfident for long plans.
4. **Insufficient search: minor.**
   - Only 7 scenes exhaust the space.
   - On the same configuration, success grows 57 → 63 → 66 from 60 s to 180 s to 295 s; most of that growth happens before 120 s.
   - The higher 66 @ 60 s / 69 @ 180 s figures come from a different configuration (R9 models, H = 5, 4-way concurrency), not from more search.

**Bottom line.** The 295 s median is the budget-only fallback of a stop rule that, by construction, can almost never fire for 5+ move solutions, and that has no stagnation stop. The expensive, contended chunk evaluation makes the long-horizon search slow, but most of the 300 s is spent after the returned plan is already in hand.

## Limitations of the evidence

- comp99 (MIXED) is dev-exposed. The calibration comparison uses the frozen model only; nothing is fit on held-out or comp99 data.
- The online-path checkpoints have 11 unverified points.
- FRESH long-horizon calibration rests on 26 items, of which m=5 n=9 and m≥6 n=0 long.
- Per-operation profiling is limited to the logged `tm` buckets. Scene construction vs GPU inference within `eval_need`, GPU utilisation, and per-process contention were not instrumented; the cheapest measurement is given in section 6.
- The ms-per-readout contrast with the isolated profile and the rerun confounds concurrency with readouts per batch and models.
- The model-vs-H contributions to the 66 / 69 vs 57 / 63 gap cannot be separated without the extra run described in section 7 (not run).
- Same-path counterfactual cut-offs use sealed checkpoint incumbents. A real hard cap would also spend the 5 s selection reserve, so results could differ slightly where the incumbent changes near the cut.
- Timing nondeterminism (same seed, different evaluation counts) alters at least 1 scene between otherwise identical runs.
