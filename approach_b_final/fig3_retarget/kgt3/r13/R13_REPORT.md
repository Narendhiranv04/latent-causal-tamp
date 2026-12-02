# R13 inference and adaptive-search optimization: stage 1 (draft)

Written 2026-12-02. This is the directive's low-cost stage only:
- trace-based stopping replay (Phase A);
- small controlled profiling (Phase C);
- plan and cost for Phase B and panel (f).

**Nothing was adopted or frozen.** No benchmark run was launched, no verification job was submitted, and no threshold was refit. The cVAE and X/Y models were loaded only by the Phase C bench, which asserts their sha256 against the R10 freeze:

| Model | sha256 prefix |
|---|---|
| X | `d601b07d…` |
| cVAE | `4ea33f79…` |
| base | `d9f482ef…` |

The same shas were used in R11 A3 and R12.

**Files.** Everything lives in `approach_b_final/fig3_retarget/kgt3/r13/`:
- code: `extract.py`, `replay.py`, `bench.py`, `figs.py`, `summarize.py`;
- data: `phaseA_replay.json`, `phaseC_profile.json`, `R13_STAGE1_SUMMARY.json`, `comp99_unlabelled_incumbent_keys.json`, `phaseC_data/`;
- plots: `phaseA_pareto.png`, `phaseA_termination_length.png`, `phaseC_contention.png`.

## 0. Bottom line

1. **Stopping (Phase A).** On the existing DEV traces, no rule that changes the long-horizon behaviour is supported well enough to freeze.
   - **Horizon-aware thresholds (S2) are support-limited.** DEV contains 3 reliability stops of length 5 at τ = 0.7, none at 0.8, and 3 of length ≥ 6 at τ = 0.4.
   - **Convergence stopping (S3/S4) cuts DEV mean wall from 126 s (S0) and 104 s (S1) to 80–86 s, but it does not generalise.** In-sample it loses 1 of 124 roots. Leave-one-root-out (LORO) re-selection loses 4 of 124 (3.2 %) against the predeclared ≤ 1 % target.
   - **On comp99 (dev-exposed, descriptive only) the same rules cut mean wall from 233 s (S0) and 176 s (S1) to 86–108 s.** Success lies in [52–54, 65–68] vs 66 / 65. The interval comes from 11–16 returned incumbents that were never verified. 4 known losses vs S0 remain.
   - **Recommendation:** keep S1 for now. Carry **R\*** (§2) as the stage-2 candidate. Confirm it with experiments E1 + E2 before any freeze.
2. **Compute (Phase C).** The dominant latency cost is GPU sharing, not scene construction or repeated evaluations.
   - **Cost per readout across the logged configurations:**

     | Configuration | ms per readout |
     |---|---|
     | Isolated RTX 5090 | 0.24 |
     | Blackwell, 10 planners sharing the GPU | 2.95 |
     | Blackwell, 20 planners sharing the GPU | 4.47 |
     | One laptop CPU thread, no GPU | 0.66 |

   - **Aggregate Blackwell throughput is flat at 3.4–4.5 readouts/ms at 10 and 20 planners**, roughly one isolated GPU process. CPU lanes scale almost linearly: 1.5 → 5.4 readouts/ms from 1 to 4 lanes.
   - **A CPU-only planner reproduces the GPU plan exactly** on the capped gate root: same order, same partition, same counters, |ΔE| = 2.1e-9.
   - **Scene construction is cheap:** `views.rebase` is 1.6 % of wall and make_view + collate 6 %. The network forward is 83 %.
3. **Phase B (depth 5 vs 12) and panel (f) (GA vs MCTS under R10) have no compatible existing result.** Plans and costs are in §5. Both are best run on Blackwell at the panel (g) concurrency once panel (g) finishes, reusing the R12 ova B-ASSIGN H12 traces as the MCTS / H12 arm.

## 1. Phase A: trace-based replay of S0–S4

### Method

A stopping rule only truncates the search. The path before the stop is unchanged. So the plan that a rule returns at time t is exactly the trace incumbent at t: the argmin of `planners.ckey` over the candidates plus the floor, which is `trace.select_offline`. Its label is the sealed verified label of the exact `(root, ordered seq, chunk bounds)` key.

**Checks.** Rules are checked at every assignment-evaluation event. Dense grids come from the `eval` events: `extract.py`.

**Unknown labels.** A returned incumbent that was never verified is UNKNOWN. It counts as a failure for selection (pessimistic), and the optimistic bound is reported alongside.

**Data.**

| Set | Contents | Use |
|---|---|---|
| **DEV** | R11 STOP_DEV GA-MCTS traces: pilot (32 REPAIR roots, `~/r11/out/pilot_traces.tgz`, sha checked) and Stage 1 (92 REPAIR roots, `reports/stage1/traces.tgz`). 124 roots, 653 incumbents, 650 verified. Budget-only final: 86 successes. 44 runs hit the deadline; 37 return m ≥ 5. | Selection |
| **comp99** | The budget-only GA-MCTS path of the R11 A3 run: R10 models, H_max 12, floor on, 10 planners per GPU. 627 incumbents, 410 verified. | Frozen rules only, descriptive |

**Replay validation.**
- S1 replayed on the comp99 budget path gives 65/99 with 42 reliability stops, 7 of them failures. The online A3 run gave 65/99 with 42 stops, 6 of them failures. The one-stop difference is the documented same-seed path nondeterminism.
- S1d on DEV gives 69 accepted stops with 1 failure. The R11 freeze (LORO) reported 69 accepted with 2 failures.

### Stopping rules (mathematical form)

**Quantities at a check time t:**
- c_t: the incumbent; E_t: its energy; m_t: its length. m_t is the *predicted candidate length*; the reference K is never used.
- p_t = G-CAL(E_t, m_t) = σ(−1.377 − 1.449·log(E_t + 1e-3) − 0.594·m_t + 0.255·[m_t ≥ 6]). This is the frozen R11 model.
- N_t: evaluated assignments so far.
- L_t: evaluated assignments with |A| ≥ min(5, H_eff). This is the long-horizon exploration counter.
- t_imp, N_imp: the time and evaluation count of the last incumbent change.

**Families:**

| Family | Rule |
|---|---|
| **S0** | Fixed budget: return c at exhaustion or at the 295 s search deadline. S0@T is a hard cap at T. |
| **S1** | The current rule: stop at the first checkpoint t ∈ {1, 2, 5, 10, 20, 30, 60, 120, 180} s with p_t ≥ 0.8. **S1d** checks the same rule densely. |
| **S2** | Horizon-aware: stop when p_t ≥ τ_g(m_t), g ∈ {≤3, 4, 5, ≥6}. τ_≤3 is fixed at 0.8, preserving the short-horizon behaviour. τ_4, τ_5, τ_≥6 ∈ {.4, …, .9, ∞}. **S2-free** also frees τ_≤3; it is a sensitivity analysis only. |
| **S3** | S1d **or** the convergence stop C. |
| **S4** | S2 **or** the convergence stop C. |
| **C** | (t − t_imp ≥ P) ∧ (N_t − N_imp ≥ Q) ∧ t ≥ T_min ∧ N_t ≥ N_min ∧ L_t ≥ L_min ∧ p_t ≥ ρ. Grid: P ∈ {0, 15, 30, 60} s; Q ∈ {0, 256, 512, 1024, 2048} evaluations (P = Q = 0 excluded); T_min ∈ {0, 20}; N_min ∈ {0, 512}; L_min ∈ {0, 64, 256}; ρ ∈ {0, .3, .5}. |

Every family also stops at exhaustion or at 295 s.

The threshold on p is equivalent to an energy threshold: p ≥ τ ⇔ E ≤ ε_τ(m) = exp((logit τ + 1.377 + 0.594·m − 0.255·[m ≥ 6]) / 1.449) − 1e-3. At τ = 0.8, ε = .042 / .028 / .018 / .014 for m = 3 / 4 / 5 / 6.

**Selection rule (DEV only; written in `replay.py` before comp99 was evaluated with it):**
- **Feasibility:**
  - (C1) loss vs the same trace's budget-only final ≤ max(1, 1 % of roots), with unknown labels counted as failures;
  - (C2) failure rate among reliability stops ≤ 5 %.
- **Objective:** minimise DEV mean wall. Ties go to the lower median, then to fewer components.
- **Staging:** S2 is selected first. The C grid is then searched on top of S1d (giving S3) and on top of the selected S2 (giving S4).
- **LORO:** the whole selection is repeated per held-out root.

### Results

Figures: `phaseA_pareto.png` (Pareto plots) and `phaseA_termination_length.png` (termination reasons, returned length, success by length).

**DEV (selection data; no unknown labels among the returned plans):**

| Rule | Success | Loss / rescue | Reliability stops (fail) | Convergence stops (success) | Mean / median / p90 wall, s | Idle after last improvement (median) |
|---|---|---|---|---|---|---|
| S0 fixed 295 s | 86 | 0 / 0 | – | – | 126.1 / 23.6 / 295 | 19.0 |
| S0@120 | 86 | 0 / 0 | – | – | 60.8 / 23.6 / 120 | 16.8 |
| S0@60 | 83 | 3 / 0 | – | – | 33.0 / 23.6 / 60 | 15.3 |
| S1 (as deployed) | 88 | 0 / 2 | 38 (1) | – | 104.3 / 1.0 / 295 | 0.9 |
| S1d | 89 | 0 / 3 | 69 (1) | – | 103.9 / 0.4 / 295 | 0 |
| S2: τ = [.8, .8, .7, .4] | 89 | 0 / 3 | 75 (2) | – | 97.0 / 0.4 / 295 | 0 |
| S2-free: τ = [.6, .8, .7, .5] | 89 | 0 / 3 | 81 (4) | – | 91.3 / 0.1 / 295 | 0 |
| S3: S1d + C(P 15 s, N_min 512, ρ .5) | 88 | 1 / 3 | 69 (1) | 14 (9) | 83.6 / 0.4 / 295 | 0 |
| S4: S2 + C(same) | 88 | 1 / 3 | 74 (2) | 12 (7) | 79.6 / 0.4 / 295 | 0 |
| **R\*** (§2) | 88 | 1 / 3 | 69 (1) | 14 (9) | 85.7 / 0.4 / 295 | 0 |

**LORO (the generalisation estimate of the selection procedure):**

| Rule | Success | Loss | Reliability-stop fail rate | Mean wall |
|---|---|---|---|---|
| S2 | 89 | 0 | 5.2 % | 96.7 s |
| S2-free | 88 | 1 | 8.5 % | 90.1 s |
| S3 | 85 | **4** | 1.5 % | 80.9 s |
| S4 | 85 | **4** | 2.7 % | 77.1 s |

- The S2 thresholds are stable: 120 of 124 folds pick the same τ.
- The convergence stop overfits. Its out-of-sample loss is 3.2 %, against the 1 % target.

**Support behind the horizon-aware thresholds.** The table gives DEV reliability stops (failures) per length group, if only that group could stop:

| Group | τ = .4 | .5 | .6 | .7 | .8 |
|---|---|---|---|---|---|
| m ≤ 3 | 82 (6) | 78 (5) | 76 (4) | 68 (3) | 58 (1) |
| m = 4 | 42 (11) | 39 (10) | 37 (10) | 32 (5) | 26 (1) |
| m = 5 | 11 (4) | 9 (4) | 5 (2) | **3 (0)** | 0 |
| m ≥ 6 | **3 (1)** | 0 | 0 | 0 | 0 |

So τ_5 = 0.7 rests on 3 stops and τ_≥6 = 0.4 on 3 stops with 1 failure. The selected long thresholds pass the feasibility rule only because they almost never fire on DEV. That is not evidence that they are safe, so **S2 is not adopted**.

**comp99 (dev-exposed). Frozen rules, descriptive; nothing was selected on it:**

| Rule | Success [pessimistic, optimistic] | Unverified returns | Known loss vs S0 | Reliability stops (known fail) | Convergence stops (known success) | L5 success | Mean / median wall, s | Idle median, s |
|---|---|---|---|---|---|---|---|---|
| S0 fixed 295 s | 66 | 0 | – | – | – | 16 | 232.7 / 295 | 137.0 |
| S0@180 | 63 | 0 | 3 | – | – | 14 | 148.0 / 180 | 78.7 |
| S0@120 | 62 | 0 | 4 | – | – | 14 | 101.6 / 120 | 58.3 |
| S0@60 | 57 | 0 | 9 | – | – | 11 | 54.7 / 60 | 31.8 |
| S1 (as deployed) | 65 | 0 | 3 | 42 (7) | – | 15 | 176.0 / 295 | 64.1 |
| S1d | [52, 67] | 15 | 3 | 45 (5) | – | [12, 15] | 171.4 / 280 | 54.9 |
| S2 | [51, 70] | 19 | 3 | 59 (7) | – | [12, 18] | 139.9 / 71 | 0 |
| S3 | [53, 65] | 12 | 4 | 40 (5) | 42 (24) | [14, 15] | 89.2 / 49 | 15.9 |
| S4 | [52, 68] | 16 | 4 | 53 (6) | 30 (16) | [14, 18] | 85.9 / 41 | 0 |
| **R\*** | [54, 65] | 11 | 4 | 41 (5) | 40 (24) | [14, 15] | 108.1 / 95 | 49.1 |

**Reading:**
- **Most of the time saved is on L5 scenes that today run to the deadline.** S0 spends 287 s on L5; R\* spends 180 s and S4 136 s. On DEV, the returned-length mix and success by length are almost unchanged (`phaseA_termination_length.png`).
- **The success effect cannot be stated yet.** The unverified returns (11–19 per rule) span the gap between "−12" and "+4" scenes.
  - **E1** verifies the 217 unlabelled incumbents on the comp99 budget path (76 roots). That makes *every* truncation rule exactly labelled on comp99.
  - Per rule, only the returned subset is needed: 11 for R\*, 15 for S1d, 19 for S2, 12 for S3, 16 for S4. The full 217 removes all ambiguity for about 1.5 CPU-h.
- **Premature-stop failures** (budget-only success, rule returns a non-success):
  - DEV: R\*, S3 and S4 have 1 each, `D3H_GVLAB4_a64ab8b1d4`, a convergence stop at m = 4.
  - comp99 R\*: 4 known plus 11 unknown, listed in `phaseA_replay.json`.
- **Timing is host- and concurrency-specific.**
  - DEV walls come from the R11 pilot and Stage-1 Blackwell runs. comp99 walls come from A3 at 10 planners per GPU.
  - The time-patience variants (P = 15 s, selected by about 1 s of mean wall over the evaluation-count variant) are therefore not portable. §3 shows per-readout cost varies 18× across logged configurations.

### What the existing traces cannot answer (directive: "identify exactly what additional evidence is required")

1. **Long-horizon calibration support.** DEV has 3 reliability stops of length 5 and 3 of length ≥ 6 at any usable τ. A length-conditioned threshold for m ≥ 5 needs about 30 or more accepted stops at the candidate τ. That is the R11 precision target: with 0 failures in 40 accepted stops, the one-sided 95 % bound is 7.2 %.
   - The cheapest source is the never-traced **VAL STOP_CAL_SELECT** bucket: 147 roots, the same generator and template family as Stage 1 (**E2**).
   - **VAL STOP_CAL_AUDIT** (107 roots, untouched for stopping) is the untouched confirmation cohort.
   - Both buckets are K_legacy ≤ 3 (short-reference) templates. Judging by Stage 1, about a third of their corrective roots run to the deadline (33/92), and few return m ≥ 5. Truly long support needs new L_ref 4/5 families, at 6.6 CPU-h per accepted root in R11 Stage 1 (**E2c**, optional).
2. **Convergence-stop generalisation.** The LORO loss of 4/124 needs a second dev cohort (E2) to settle whether Q = 256 / ρ = .5 should be tightened, for example to Q = 512 with L_min = 256.
3. **Exact comp99 descriptive labels** (E1).

## 2. Recommended configuration (stage-2 candidate; NOT adopted)

**R\* (an S3-form rule).** At every assignment evaluation, stop and return c_t if

  (R)  p_t ≥ 0.8 for every m (unchanged S1 threshold, but checked densely), i.e. E_t ≤ ε_0.8(m_t);

  **or** (C)  N_t − N_imp ≥ 256  ∧  N_t ≥ 512  ∧  L_t ≥ 64  ∧  p_t ≥ 0.5;

  **or** exhaustion, **or** t ≥ 295 s.

**Rationale:**
- The S2 lowering of τ for m ≥ 5 is not supported (§1), so all lengths keep τ = 0.8. The short-horizon behaviour is unchanged.
- Patience is counted in evaluations, not seconds, so the rule means the same thing on any host and at any concurrency.
- L_t ≥ 64 is the explicit long-horizon exploration guard. It costs +1 s of DEV mean wall and blocks convergence stops before 64 sets of the longest admissible size (min(5, H_eff)) have been evaluated.
- ρ = 0.5 stops a stagnant search only when the incumbent is at least moderately reliable. Low-reliability searches keep going to the deadline. That is the "reliability requirement" of the directive's S3.
- The rule uses public inputs and frozen model outputs only, so it makes zero motion-planning queries before commitment.

**Evidence:**
- DEV: 88/124 vs 86, mean wall 85.7 s vs 126.1 (S0) and 104.3 (S1).
- comp99 (descriptive): [54, 65] vs 66 / 65, mean wall 108 s vs 233 / 176.

**Do not adopt yet.** LORO loss is 3.2 %, the comp99 effect is unresolved, and long-horizon support is thin. The decision gate for adoption:
- after E1 and E2, R\* (re-selected on DEV + STOP_CAL_SELECT with the same predeclared rule) must lose ≤ 1 % on the combined DEV;
- it must also show no net loss on STOP_CAL_AUDIT.

## 3. Phase C: controlled profiling of X/Y chunk scoring

**Setup (`bench.py`):**
- Production GA-MCTS (`ova.run_one` B-ASSIGN, i.e. `mcts_ga` with hcap 8, pwfix, H_max 12) with a deterministic readout cap (`--xcap 3000`).
- 4 DEV gate roots, never comp99.
- Instrumented with timers on `views.rebase`, `XY.make_view`, `XY.collate` and `net.coeffs` (device-synchronised), plus `Scores.need`.
- `bench.py batch` replays the recorded `(U, chunks)` batches either per scene (production) or as K scenes per forward (cross-scene batching).

**Results** (`phaseC_profile.json`, `phaseC_contention.png`):

| Configuration | ms / unique readout | ms / scene batch | Readouts / scene | Aggregate readouts / ms |
|---|---|---|---|---|
| gvlab2 RTX 5090, 1 planner (R12 gate capped run, existing) | **0.24** | 2.27 | 9.4 | 4.15 |
| laptop CPU, 1 thread, 1 / 2 / 4 planners (R13) | **0.66** / 0.70 / 0.74 | 6.5 / 6.9 / 7.2 | 9.8 | 1.5 / 2.9 / 5.4 |
| Blackwell RTX PRO 5000, 10 planners (R11 A3, existing) | **2.95** | 23.3 | 7.9 | 3.4 |
| Blackwell, 20 planners (R12 ova B-ASSIGN comp99 s0, existing; GPU util ~98 %) | **4.47** | 35.0 | 7.8 | 4.5 |
| Blackwell, same capped work as the gvlab2 row, load not logged | 3.57 | 36.4 | 10.2 | – |

**Findings:**
- **Concurrency is the bottleneck.**
  - Aggregate GPU throughput is pinned at about 3.4–4.5 readouts/ms whether 1, 10 or 20 planners share the GPU (the 1-planner point is the 5090).
  - The batches are tiny, about 8 readouts per forward, so the GPU work is latency-bound and the planners serialise on it.
  - Each of 20 GPU-sharing planners scores about 7× slower than a single CPU thread. The same capped work took 0.9 s on the isolated 5090 vs 14.9 s on Blackwell under load.
- **Where the time goes (CPU, 1 thread, share of planner wall):**

  | Step | Share |
  |---|---|
  | `views.rebase` | 1.6 % |
  | `XY.make_view` | 3.6 % |
  | `XY.collate` | 2.8 % |
  | network forward (`net.coeffs`) | 82.6 % |

  Scene construction and transfer are not the cost. Repeated evaluations are already absent: the R12 diagnostic found 66 % cache hits and no exact repeats.
- **Equivalence.** The capped production planner on CPU and on the 5090 GPU produced:
  - the same returned order [[5,29],[4,23],[1,30],[2,27]] and the same partition;
  - the same 158 evaluations and identical counters (x_unique 2881, batches 310, cache hits 682);
  - |ΔE| = 2.1e-9.
- **Cross-scene batching (CPU)** helps a little: K = 4 scenes per forward is 1.44× faster than per scene (4.47 vs 6.45 ms/scene), and K = 64 gains nothing. On GPU, where the forward is launch-latency-bound, the gain should be larger, but it is **not measured yet**.
- **Not done this stage: GPU profiling.**
  - Blackwell is off-limits: panel (g) and DISCO are timing-sensitive.
  - gvlab2's Tctl sat at 86.0–86.6 °C throughout the session (polled every 2 min from 22:58 UTC; log in `/home/naren/kgt3_runs/r13/gvlab2_tctl_poll.log`), with only the 1-lane verification sweep running. The start gate (< 80 °C) never cleared.
  - So the GPU-side items of the directive are pending (**E5**): synchronisation and transfer overhead, cross-scene batching on GPU, shared encoder reuse, the order-invariant Y cache, and matched GPU concurrency 1/2/4/8/10/20 on one GPU.
  - Y readouts are already cached per endpoint set (`fz.y_global`, `_ek` sorted key), so Y is order-invariant by construction and needs no change.
- **Implication for the paper.** Every wall-clock budget (60 / 180 / 300 s) depends on host and concurrency: per-readout cost differs 18.6× between an isolated 5090 and 20 planners on Blackwell. Budgets must be compared at matched concurrency, as the directive requires.

**Candidate optimisations (implement only after E5 confirms on GPU):**
1. **CPU-lane planning.** A device switch only; no scoring code change. Measured equivalent to 2e-9.
   - Expected about 4–7× per-planner speed-up vs 10–20-way GPU sharing, at one core per planner. The A3 configuration already spent one busy core per planner.
   - Under fixed time budgets this changes the anytime search (more evaluations per second), so evaluation results are not identical to the old runs. It must be reported as a configuration change, and Phase D must re-run both arms.
2. **Cross-scene batching in `Scores.need`:** one `collate` + forward per `need()` call instead of one per scene U.
   - Behaviour-preserving up to float tolerance.
   - Equivalence must be checked on energies, DP results, orders and partitions, on readout-capped DEV roots.
3. **CUDA MPS** for GPU lanes. No code change.

## 4. Verification load

| Item | Jobs | CPU-h (median / p90-based) | Note |
|---|---|---|---|
| E1: all unlabelled comp99 budget-path incumbents | 217 (76 roots) | 1.5 / 2.5 | Makes every rule's comp99 replay exact. Keys in `comp99_unlabelled_incumbent_keys.json`. Must go through the R12 inbox (MAIN approval). |
| DEV unlabelled incumbents | 3 | < 0.1 | None is returned by any selected rule. |
| E2 STOP_CAL_SELECT incumbents | about 610 | 4.3 / 7.0 | |
| E2b STOP_CAL_AUDIT incumbents | about 450 | 3.2 / 5.2 | |
| E3 Phase B checkpoints | ≤ 2,000 before exact-key reuse | ≤ 14 | |
| E4 panel (f) GA checkpoints | about 450 per trajectory | 3.2 | |

The cost per job is 25.6 CPU-s mean (median 23.9, p90 41.6), from 1,822 A3 jobs under R11_EXT_12. At gvlab2's current single thermally gated lane, verification wall time is the bottleneck, about 1 h per 140 jobs.

## 5. Exact next-stage experiments and budget (awaiting approval)

| ID | What | Cohort / seeds | Host | Planning GPU-process-h (= CPU-h) | Verification CPU-h | Wall |
|---|---|---|---|---|---|---|
| **E1** | Verify 217 unlabelled comp99 incumbents | comp99 budget path, seed 0 | gvlab2 inbox | 0 | 1.5 (≤ 2.5) | 1.5–2.5 h at 1 lane |
| **E2** | Production GA-MCTS 300 s anytime traces, then verify every incumbent. Config as A3 budget-only: R10, H_max 12, floor on, pwfix, trace on. | VAL STOP_CAL_SELECT, 147 roots, seed 0 | Blackwell (after panel g) or another parity-checked host at a fixed, logged concurrency | 5.1 (≤ 12.3) | 4.3 (≤ 7) | about 1 h planning at 8 lanes, plus about 4 h verification |
| **E2b** | Same as E2, used only for the frozen-rule confirmation | VAL STOP_CAL_AUDIT, 107 roots, seed 0 | Same | 3.7 (≤ 8.9) | 3.2 | about 1 h + 3 h |
| E2c (optional) | New L_ref 4/5 families (R8B derivation), only if E2 leaves m ≥ 5 unsupported | 60 roots | gvlab CPU | — | generation about 400 CPU-h | days; separate approval |
| **E3** | Phase B depth: `ova.py --arms B-ASSIGN --H 5`. Adaptive stop off, no reference K, 300 s, same pools and verifier. H12 arm reused from R12 ova B-ASSIGN (same code, host and 20-lane concurrency). Only roots with H_eff > 5 differ (comp99 45, DEV 44); the rest are identical configurations. Logs per-size evaluated sets, nodes by depth, eval_need split by \|A\| (logging only) and first discovery of the final plan. | comp99 45 roots × seeds 0–2 (H5); DEV 44 roots × seeds 0–2 × {H5, H12} | Blackwell, 20 lanes, after panel (g) | 33 | ≤ 14 | about 1.7 h planning |
| **E4** | Panel (f): GA (`planners.ga` AUTO) under the *same* R10 configuration as the MCTS arm (R10 models, H_max 12 hcap, no floor, R11_EXT_12 verifier, checkpoints 1–300 s). GA is seed-free, so 1 trajectory, plus 2 optional timing replicates. MCTS arm = R12 ova B-ASSIGN seeds 0–2. No R9 result is mixed in. | comp99, 99 roots | Blackwell, 20 lanes, after panel (g) (matched to the MCTS arm) | 8.25 (24.75 with replicates) | 3.2 (≤ 9.6) | 25–75 min planning |
| **E5** | Phase C GPU profiling: `bench.py plan` at concurrency 1/2/4/8/10/20 on one GPU; `bench.py batch` K = 1–64 on GPU; CPU lanes on the same host. Then the prototype in §3 item 2, with equivalence tests. | 4–8 DEV gate roots, xcap 3000 | gvlab2 when Tctl < 80 °C, or Blackwell after panel (g) | about 1.5 | ≤ 1 | about 1.5 h |
| **Total** | | | | **about 52 (upper about 80)** | **about 22 (upper about 35)** | |

**Order of work:**
1. E1 and E5. They are cheap and decide whether R\* and the compute change are worth evaluating.
2. E2, then re-select on DEV + STOP_CAL_SELECT with the predeclared rule, then freeze and commit.
3. E2b as the confirmation.
4. E3 and E4 when Blackwell is free.

Phase D (TEST_SHORT 241 + BENCH_COMP 99, both acknowledged as exposed, plus STOP_CAL_AUDIT as the untouched cohort) is costed after the freeze.

## 6. Limitations

- **DEV is mostly short.** 80/124 roots exhaust the search space within budget, and the median budget-only wall is 23.6 s. Its m ≥ 5 support is minimal (§1).
- **comp99 differs from DEV.** It was outcome-exposed at the R12 diagnostic level. Its incumbents are 35 % unverified. It ran at 10 planners per GPU, while the DEV traces came from other R11 runs whose concurrency was not logged. Wall times are not comparable across these sets.
- **The selection objective (mean wall) is dominated by the deadline runs.** Feasibility uses pessimistic labels, so rules that return unverified incumbents are penalised on comp99 but not on DEV (DEV has 0 unverified returns).
- **Time-patience variants depend on the logged host speed.** Evaluation-count patience is used in R\* for that reason. Its grid (Q ≥ 256) is coarser than the observed evaluation batch (32 sets per MCTS iteration).
- **Check granularity.** The replay checks at evaluation events, while an online hook checks after each 32-set batch. This shifts stop times by less than one batch, a median of about 1 s on comp99.
- **The CPU microbenchmark ran on a shared laptop** (load about 12 on 32 threads). Absolute CPU numbers are indicative. The ratios (scaling, the batching gain, the share of wall in the forward pass) are the evidence.
- **GPU-side profiling is pending** (E5).
- **The directive file was initially an empty stub.** The work was started from the MAIN brief. Family names were aligned to the directive (S0 fixed, S1 current, S2 horizon-aware, S3 convergence, S4 combined) once its full text appeared.

---

# Stage 2 (approved 2026-12-02 ~05:20 IST): progress log

## Definitions used throughout

These three quantities are distinct:

| Term | Meaning | Where counted |
|---|---|---|
| **MCTS iteration (expansion)** | One select → expand → evaluate → backup cycle of `mcts_ga.Search`. It proposes a batch of up to 32 new assignments (sets). | `iterations`, `tree` events |
| **Assignment evaluation** | One set A of (object, cell) relocations is scored once. For \|A\| ≤ 3, p11 over all permutations. For \|A\| > 3, the exact grouped chunk DP over the cached chunk scores. Each A is evaluated at most once. | N_t, `n_evals`, `eval` events |
| **Chunk score (X readout)** | One neural pX(U, ordered chunk C) on the hypothetical scene after the placed set U. A single \|A\| = m DP may need up to N_X(m) = 128 / 480 / 1,632 / 5,152 readouts for m = 4 / 5 / 6 / 7, most of them cache hits. | `x_unique`, `Scores.n` |
| **Forward** | One network call (`net.coeffs`). Production: one per scene U. Batched: one per `need()` call, up to 4,096 chunk queries. | `fz.c["batches"]` |

**Every patience or "evaluation" count in R13 (Q, N_min, L_min) counts assignment evaluations.**

## E1: missing physical verifications (submitted)

- Submitted the 217 unlabelled comp99 budget-path incumbents (76 roots; R11_EXT_12 contract; exact R11P keys).
- Format: `jobs*.json` with path, order and bounds, built from the sealed A3 job rows and `PUBLIC_comp99.jsonl` ids. The id/cell mapping reproduces all 653 existing comp99 A3 jobs exactly.
- Location: Blackwell inbox `pred_extra/r13_e1/jobs_r13_e1.json` (sha256 c182818c…).
- The inventory sweeps dedupe by exact key.

## E5: batched neural scoring and equivalence

**Optimisation implemented: `bscore.py`.** It is opt-in. `Scores.need` scores every missing (U, C) readout of one `need()` call (one MCTS batch) through **one** `XY.collate` and forward, instead of one per scene. Up to 4,096 queries go in a forward, and collate keeps per-view global indices.

Unchanged:
- checkpoints, energy formula, DP and candidate selection;
- both caches (`fz._x`, `Scores.px`) and the per-scene readout counters.

Declared differences:
- `fz.c["batches"]` counts forwards;
- the cap and deadline ticks are checked per scene before the batched forward;
- float reductions over a larger padded batch differ slightly (bounds below).

**Equivalence, production GA-MCTS with a readout cap, original vs batched, alternating order:**

| Host | Roots | Same plan (seq + partition) | Same evaluated sets, same order | max \|Δpx\| | DP comparisons: different order or partition | max \|ΔF\| | max \|ΔE\| final |
|---|---|---|---|---|---|---|---|
| laptop CPU | 6 DEV gate roots (xcap 3000/6000) | 6/6 | 6/6 | 5.1e-7 | 0 / 224 | 1.2e-6 | 4.2e-9 |
| Blackwell GPU (live) | 2 DEV gate roots (xcap 3000) | 2/2 | 2/2 | 2.4e-6 | 0 / 25 | 1.7e-6 | 8.4e-8 |

Tolerance: chunk px within 2.5e-6 and DP F within 2e-6. No order, partition, selected plan or evaluated-set sequence changed.

**Speed:**
- **Laptop CPU:** need wall 0.78–1.75×. The CPU is compute-bound, so batching gives no gain.
- **Blackwell GPU, under the live panel (g) load** (10 GPU processes, 98 % util): `Scores.need` wall dropped **23.7×** (4.34 s → 0.18 s) and **10.8×** (2.72 → 0.25 s), with forwards cut 310 → 67 and 288 → 183. Whole capped plan 6.1× and 2.0× faster.
- The remaining wall is the unbatched non-need forwards: Y prior in expansion, short-set p11 and `y_global`. They are the next candidate, not implemented.
- 20 s smoke runs of the full pilot harness on Blackwell (2 CAL_SELECT roots) gave the same returned plans with 5.5× / 3.1× more assignment evaluations in the same time. One root exhausted the search in 5.3 s instead of running to the deadline.

**Blackwell GPU usage for E5** (brief, recorded in `e5/blackwell_e5_usage.log`): 00:01:56–00:02:39 UTC (equivalence), 00:04:39–00:05:35 (harness smoke), 00:07:06–00:07:52 (GA smoke). One process on CPU 18.

**Status:**
- gvlab2: matched-concurrency GPU profiling (1/2/4/8/10/20 batched vs unbatched planners on an idle GPU) is still blocked by its thermal gate, Tctl 86–87 °C with the 1-lane sweep.
- Blackwell: the same profiling is queued for after panel (g).
- Centralised cross-process batching (one inference server for N planners) is designed but not built. In-process batching already removes most launches; whether a server adds more depends on that matched-concurrency profile.

## E2 / E2b inputs and planning (queued, Blackwell prio 4, after panel g)

- **Inputs.** `e2_inputs.py` rebuilds public rows with `contracts.view3d` from the R11 `val_all` root files and the frozen R11 template bucket rule. All 119 sealed Stage-1 public rows were rebuilt byte-identically. The 38 VAL roots missing from the Blackwell `val_all` mirror (KGT3E / R44 / R51 variants) were relayed from gvlab2 `naren_workspace/fig3/kgt3/{rec3d,r4/d3d/recs,r5/d3d/recs}` to Blackwell `~/r11/eval_inputs/val_extra_r13/` (sha list `val_extra_r13.sha256`; file root_id checked). All 402 registry VAL roots are now found.
- **Roots (full planned buckets):**

  | Bucket | Roots | Experiment |
  |---|---|---|
  | STOP_CAL_SELECT | **147** | E2 |
  | STOP_CAL_AUDIT | **107** | E2b |

- **Planning config.** The unchanged R11 pilot.py harness (same as the DEV traces: R10 models, H_max 12, m_exact 8, pwfix, floor, 300 s) via `plan_r13.py` with `R13_BSCORE=1`.
- **Jobs.** 25 E2 + 19 E2b jobs of up to 6 roots each (the original 137 / 92 rows are unchanged; the 10 / 15 added roots are in jobs c023–c024 / c016–c018), logging host, CPU, queue concurrency, GPU memory/util and GPU process count per job (`runs/<cohort>_s0/lanes.txt`).
- **E2b order.** E2b traces are generated now, but its verification is submitted only after the rule is frozen and committed.

## E3 / E4 (queued, Blackwell prio 4, after E2)

- **E3.** R12 ova driver, B-ASSIGN (= production GA-MCTS, no floor, unbatched, as R12 ova), seed 0, 300 s, adaptive stopping off. Only roots with H_eff > 5 are run, since the rest are configuration-identical:

  | Cohort | Depth 5 | Depth 12 |
  |---|---|---|
  | comp99 | 45 roots | reused: R12 ova comp99_s0 |
  | DEV (pilot + Stage-1) | 44 roots | 44 roots |

- **E4 (panel f).** `ova_ga.py` runs the original `planners.ga` through the identical ova driver: same NOOP gate, H12 hcap, m_exact 8, no floor, tracer, seal and export. Seed-free, 300 s, all 99 comp99 roots. It pairs with R12 ova B-ASSIGN seeds 0–2.

## Host move (MAIN, 2026-12-02 ~05:50 IST): E2, E2b and E3-DEV run on laptop CPU lanes

- **Withdrawn from Blackwell (none had started):** all E2, E2b and E3-DEV jobs, moved to `~/r13/jobs/moved_to_laptop/`. E3-comp99 H5 and E4 stay on Blackwell, at matched concurrency with R12 ova.
- **Laptop setup:**
  - 8 single-thread CPU lanes, pinned to cores 20–27.
  - `lap_runner/lane.sh`: flock job counter, resumable, memory guard (waits while MemAvailable < 2.5 GB).
  - 74 jobs in `jobs.txt`, run in this order:

    | Experiment | Jobs | Notes |
    |---|---|---|
    | E2 | 25 | |
    | E3-DEV | 30 | H5 / H12 pairs of 3 roots, adjacent so both arms run under the same conditions |
    | E2b | 19 | verification held until the freeze |

  - Every job logs host, lane core, the number of concurrent R13 CPU lanes, load average and MemAvailable (`runs/<run>/lanes.txt`).
  - Peak memory is about 0.7 GB per lane (planner + floor model), so 8 lanes stay within the 8 GB limit.
- **Code:** unchanged frozen planner files (sha-identical to Blackwell `~/r11/code` and to `~/r12/ova/code`). The device mapping lives in `cpushim.py`, used through `plan_r13.py` / `ova_r13.py` with `R13_DEV=cpu`. The models are the sha-asserted R10 freeze.
- **CPU-vs-GPU parity of the E2 harness** (`lap_runner/parity_cpu_vs_gpu`): pilot.py with xcap 3000 on 2 CAL_SELECT roots, laptop CPU vs Blackwell GPU. Plans, partitions, evaluation counts (160 / 145) and trace lengths are identical; |ΔE| ≤ 4.9e-9. The parity also holds with batched scoring off (laptop) vs on (GPU).
- **Timing:**
  - E2 / E2b / E3-DEV walls are laptop-CPU walls at 8 concurrent lanes. They are reported per host and are not compared with the Blackwell GPU walls.
  - Stop-rule selection uses assignment-evaluation counts, so it does not depend on the host. Only the 300 s truncation does.

## Progress 2026-12-02 ~08:50 IST

- **Laptop CPU lanes.** All 74 jobs finished: E2 147/147 roots, E2b 107/107, E3-DEV H5 44/44 and H12 44/44. No planner errors.
- **Sealed** with `pilot.py seal` (E2 / E2b) and `ova.py seal` (E3-DEV). SEAL hashes are in `e2/` and `e3/`.
- **E2 verification submitted:** `pred_extra/r13_e2/jobs_r13_e2.json`, 385 jobs over 105 corrective roots.
  - It covers **every** distinct incumbent on the CAL_SELECT traces: the 232 checkpoint-grid jobs from `pilot.py jobs`, plus 153 between-checkpoint incumbents.
  - That labels any truncation rule exactly, as for the Stage-1 DEV traces.
  - The R11P keys and job rows are identical to the `pilot.py jobs` rows for all 232 shared keys.
  - 19 jobs point to roots that exist only on Blackwell (`~/r11/eval_inputs/val_extra_r13`).
- **E3-DEV verification submitted:** `pred_extra/r13_e3/jobs_r13_e3dev.json`, 37 jobs.
  - The 923 checkpoint incumbents of both arms were deduplicated by exact key against the existing DEV ledgers and across arms.
  - E3-DEV ran on laptop CPU lanes, 8 concurrent, 3-root H5 / H12 pairs.
- **E1:** 90 of 217 labels are in the ledgers so far. The comp99 replay is rerun once all are in.
- **Still held:** E2b verification, until the rule is frozen on DEV + CAL_SELECT. Selection waits on the E2 labels.

## E2: stopping-rule selection on DEV + STOP_CAL_SELECT, and the freeze (2026-12-02 ~11:00 IST)

**Labels at selection.** E2 has 356/385 verified incumbents. E1 has 190/217 and E3-DEV 29/37 (they are not used here). The snapshot is `e2/labels_snapshot_e1e2e3_1047IST.json`. Per the pre-stated rule, unresolved incumbents count as non-success. An optimistic re-selection (unresolved = success) gives the **identical** frozen rule.

**Combined selection set:** 229 corrective roots (DEV 124 + CAL_SELECT 105). Full output: `e2/E2_SELECTION.json`.

**Key finding: G-CAL reliability stopping does not transfer to CAL_SELECT.**
- On CAL_SELECT, the current rule S1 (τ = 0.8) has 7 known failures (10 pessimistic) among 36 reliability stops and loses 2–4 roots against budget-only.
- Per length group, at τ = .8: m ≤ 3 has 7/64 known failures and m = 4 has 6/28.
- On the combined set, S1, S1d, the predeclared S2 (τ_≤3 fixed at .8) and S3 (S1d + convergence) are all **infeasible** under C1/C2.
- The candidate set was therefore widened (declared deviation; selection rule unchanged): S2f (all τ_g free), S4f = S2f + evaluation-count convergence, and C-only (convergence without any reliability stop).

| Rule (combined 229) | Success [pessimistic, optimistic] | Loss / rescue | Stops: reliability / convergence | Mean / median / p90 wall, s |
|---|---|---|---|---|
| S0 budget-only 295 s | [156, 162] | – | 0 / 0 | 103.3 / 14.2 / 295 |
| S0@120 | [155, 161] | 2 / 1 | – | 49.6 |
| S1 as deployed | [156, 164] | 4 / 4 | 74 (11 fail) / 0 | 83.3 / 2.0 / 295 |
| S2f: τ = [∞, ∞, .7, .5] | [157, 163] | 0 / 1 | 4 / 0 | 100.7 |
| S4f: S2f + C(Q 256, L_min 256) | [155, 160] | 2 / 1 | 3 / 75 | 60.5 / 14.0 / 190 |
| **C-only: C(Q 256, L_min 256, ρ 0)** | **[155, 160]** | **2 / 1** | **0 / 78** | **61.3 / 14.2 / 190** |

**LORO (fold-wise re-selection):**

| Family | LORO loss (limit 2) | Reliability-stop failure | Gate |
|---|---|---|---|
| C-only | 2 | – | **PASS** |
| S4f | 3 | 25 % (1 of 4) | FAIL |
| S2f | 0 | 20 % (1 of 5 stops) | FAIL |

**Frozen rule: R13-CONV** (`R13_STOP_FREEZE.json`, committed before any E2b label exists). Stop at the first assignment evaluation where

  N_t − N_imp ≥ 256  ∧  L_t ≥ 256  (L_t = assignments evaluated with |A| ≥ min(5, H_eff); this guard is vacuous for H_eff < 4).

Otherwise stop at exhaustion or the 295 s deadline. No reliability (G-CAL) stop. Return the incumbent.

**Why C-only rather than S4f.** The predeclared min-wall objective picks S4f, at 0.7 s lower mean wall. But S4f fails its LORO gate, and its reliability component rests on 4 stops, all of length ≥ 5. Under the stage-1 support principle, thresholds that barely fire on development data are not evidence, so S4f's reliability part is not adopted. C-only is the identical rule minus that part.

**Effect on the combined set:**
- Mean wall −41 % vs budget-only (61.3 vs 103.3 s), and p90 190 vs 295 s.
- Success −1 net: 2 premature convergence stops at m = 4, 1 rescue.
- On CAL_SELECT alone: 71 vs 70 successes, 50.9 vs 76.3 s.
- On DEV alone: 84 vs 86 successes, 70.0 vs 126.1 s.

**What the frozen rule means for the current S1 rule:** S1 is not supported on the new development data. Its accepted-stop failure rate is 15 % pessimistic (11 % known).

**Next:** E2b (STOP_CAL_AUDIT, 107 roots) verification is released. Confirmation reports R13-CONV vs S0 and S1 on E2b with no further tuning.

## E3-comp99 / E4 sealed; E5 matched-concurrency profile (2026-12-02 ~12:30 IST)

**E3-comp99 (H5, 45 roots) and E4 (GA, 99 roots):**
- Both ran on the Blackwell prio-4 queue, sealed with `ova.py seal` (hashes in `e4/seals_e3comp99_e4.txt`).
- Verification jobs were deduplicated by exact key against all ledgers and the A3 labels:

  | Run | Checkpoint incumbents | New jobs | Inbox |
  |---|---|---|---|
  | E3-comp99 | 495 | 66 | `pred_extra/r13_e3/jobs_r13_e3_comp99_H5_s0.json` |
  | E4 | 1,062 | 225 | `pred_extra/r13_e4/jobs_r13_e4_comp99_GA.json` |

- **Caveat for panel (f) timing.** The E4 jobs ran while the queue's GPU concurrency changed. GPU process counts at job start/end ranged from 0 to 21 (`runs/e4_comp99_GA/lanes.txt`). The R12 ova B-ASSIGN arm ran at about 20.
- So E4 *success-vs-budget* is comparable, because the incumbents are exact truncations. *Wall-clock* comparisons need the per-job concurrency recorded, or a paired rerun of both arms in the same jobs. Recommendation: pair GA and B-ASSIGN per root on the same lane, with 300 s each, about 16.5 lane-h.

**E5 matched-concurrency GPU profile** (`e5/blackwell_gpu_conc_profile.jsonl`):
- Setup: Blackwell RTX PRO 5000 with the GPU otherwise idle; N planners on CPUs 20–23 (one thread each); 4 DEV gate roots with xcap 3000; 2 repetitions per configuration.
- **Every run, across both modes and all concurrency levels, returned the identical plan for each root.**

| Scoring | N planners | ms per X readout | ms per scene | X forwards per root | Plan wall per root | Aggregate readouts/ms |
|---|---|---|---|---|---|---|
| per-scene (production) | 1 | 0.426 | 4.19 | 311 | 1.35 s | 2.3 |
| per-scene | 2 | 0.620 | 6.09 | 311 | 1.95 s | 3.2 |
| per-scene | 4 | 0.995 | 9.78 | 311 | 3.15 s | 4.0 |
| **batched (bscore)** | 1 | **0.072** | 0.80 | 111 | 0.42 s | 13.9 |
| **batched** | 2 | **0.082** | 0.91 | 111 | 0.54 s | 24.5 |
| **batched** | 4 | **0.101** | 1.12 | 111 | 0.80 s | **39.8** |

**Reading:**
- Per-scene scoring saturates the GPU near 4 readouts/ms, which matches the 3.4–4.5 measured in the logged 10- and 20-planner runs.
- Batched scoring is 5.9× faster per readout for one planner and 9.9× faster at 4 planners. Its aggregate throughput still grows almost linearly with planners: 39.8 readouts/ms at N = 4 against 13.9 at N = 1.
- **Decision: adopt in-process batching (bscore).** Its equivalence is established on 8 roots plus the 112 profile runs.
- **Decision: do not build a shared cross-process inference server now.**
  - With batching, the GPU is far from saturated at 4 planners.
  - A server adds IPC latency and a new failure mode for a gain that only appears once the GPU saturates.
  - The N = 8/10/20 points need ≥ 8–20 free CPUs on Blackwell. They are the deciding measurement: a server is warranted only if batched aggregate throughput flattens there. About 10 minutes once the CPUs are available.
- The remaining planner time is in non-X forwards (Y prior at expansion, short-set p11, `y_global`; about 110 calls per root). Batching those would touch MCTS expansion logic, so they are left for a later step.

**Labels** (snapshot about 12:20 IST):

| Job set | Verified | Total |
|---|---|---|
| E1 | 190 | 217 |
| E2 | 356 | 385 |
| E2b | 0 | 376 |
| E3-DEV | 30 | 37 |
| E3-comp99 | 0 | 66 |
| E4 | 0 | 225 |

## Panel (f), Option 1 (user decision ~12:50 IST): paired GA vs MCTS with batched scoring (running)

**Setup.**
- `pairf.py` runs GA and MCTS (ova B-ASSIGN = production GA-MCTS) **for the same root in the same process on the same lane**. Arm order alternates by root hash.
- Both arms share everything that matters: batched X scoring (bscore, adopted), the frozen R10 models (sha-asserted), the same cVAE pools, H_max 12 (hcap, exact DP ≤ 8), no floor, NOOP gate, a 300 s budget, the tracer, and the R11_EXT_12 verifier.
- No change was made to the expansion calls, and there is no shared server.
- Compute: Blackwell RTX PRO 5000 with **4 fixed lanes** (CPUs 20–23, one thread each). Concurrency is held at 4 GPU planner processes; no other GPU process was running at launch.
- Roots are balanced over the lanes by their R12 B-ASSIGN wall (`e4/pairf_lanes.txt`). Launched 07:26 UTC (12:56 IST), output in `~/r13/runs/pairf_comp99/`, process group 2637320.

**Recorded per root and per method:**
- assignment (energy) evaluations, split into grouped-DP calls and short-set evaluations;
- unique assignments;
- chunk scores (Scores.n: x_unique / requested / cache hits / scenes);
- network forwards, plus X/Y unique counts from the model wrapper;
- wall time;
- GPU process count at start and end, 1-minute load at start, lane CPU and concurrency label.

**Diagnostics only.** The earlier E4 (unbatched, variable queue concurrency) and the R12 ova timings are kept separately as diagnostics and are never mixed with these results.

## Stage-2 results (2026-12-02 ~15:15 IST; `STAGE2_ANALYSIS.json`, `stage2_analysis.py`)

**Labels.** Every ledger row (R11P index keys, R12P / R11B name keys) is normalised to (root, ordered names and cells, bounds): 11,675 labels, with 13 conflicting duplicates (first row kept). Unverified plans are shown as [pessimistic, optimistic] intervals.

**Panel (f) sealed and queued.** The paired run (198 runs) is sealed (`e4/seals_pairf.txt`). Its verification has 15 new jobs in `pred_extra/r13_e4f/`. The other 2,163 checkpoint plans were already labelled or pending in other R13 sets.

### (A) E2b confirmation: frozen R13-CONV on STOP_CAL_AUDIT (83 corrective roots, 349/376 incumbents labelled, no tuning)

| Rule | Success [pessimistic, optimistic] | Loss / rescue vs S0 | Stops | Mean / median / p90 wall, s |
|---|---|---|---|---|
| S0 budget-only | [52, 57] | – | – | 72.6 / 6.6 / 295 |
| S0@120 | [52, 56] | 0 / 0 | – | 34.8 |
| S1 τ .8 (current) | **[55, 60]** | 0 / **3** | 24 reliability (4 fail) | 64.8 / 2.0 / 295 |
| S1d | [55, 60] | 0 / 3 | 56 reliability (7 fail) | 64.4 |
| **R13-CONV (frozen)** | [52, 57] | **0 / 0** | 17 convergence | **58.5** / 6.6 / 293 |

- R13-CONV is **non-inferior to budget-only** (0 losses) and saves 19 % of mean wall.
- On this cohort, however, the current S1 rule is **better on success**: +3 rescues and no losses, at 6 s more mean wall.

### (B) Exact comp99 replay (A3 budget path, 617/627 incumbents labelled; dev-exposed, descriptive; unbatched scoring at 10 planners per GPU)

| Rule | Success | Loss / rescue | L5 success | Mean wall (L5), s |
|---|---|---|---|---|
| S0 budget-only | 66 | – | 16 | 232.7 (287) |
| S0@120 / @60 | 62 / 57 | 4 / 9 losses | 14 / 11 | 101.6 / 54.7 |
| S1 (current) | 65 | 3 / 2 | 15 | 176.0 (267) |
| S1d | [63, 64] | 6 / 3 | [14, 15] | 171.4 |
| **R13-CONV** | 63 | 3 / 0 | 14 | 179.8 (222) |

- At 10-way unbatched scoring, 256 assignment evaluations take minutes. On comp99, R13-CONV is therefore not faster than S1 on average and loses 3 scenes against S0.

### (C) E3, depth 5 vs 12 (seed 0, adaptive stopping off, unbatched, only roots with H_eff > 5)

| Cohort | Depth | Success at 10 / 30 / 60 / 120 / 180 / final | Paired final (H5-only / H12-only) | Returned lengths | Median time final plan found |
|---|---|---|---|---|---|
| DEV 44 (laptop CPU pair, matched) | H5 | 6 / 8 / 10 / 11 / 10 / 11 (+1 unknown) | 1 / **4** | m ≤ 5 | 75.6 s |
| DEV 44 | H12 | 6 / 9 / 11 / 12 / 12 / **14** | | 20 of 44 with m ≥ 6 | 70.7 s |
| comp99 45 | H5 (Blackwell queue) | 7 / 12 / 14 / 15 / 15 / 17 | 1 / 1 | m ≤ 5 | 74.5 s |
| comp99 45 | H12 (R12 ova, ~20 GPU processes) | 8 / 13 / 14 / 15 / 16 / 17 | | 5 with m = 6 | 66.1 s |

- Depth 5 does **not** improve success. On DEV, depth 12 is ahead by 3 (4 vs 1 discordant; sign-test p ≈ 0.375); on comp99 they tie.
- The comp99 latency is not matched (different GPU loads), so only success is comparable there.
- **Recommendation:** keep H_max 12. Progressive depth expansion is not justified. Seeds 1–2 are not warranted under the approval's "meaningful difference" condition.

### (D) Panel (f), Option 1: GA vs MCTS paired per root, batched scoring, Blackwell, 4 fixed lanes, 300 s

| Method | Verified success at 10 / 30 / 60 / 120 / 180 / final | Exhausted | Mean / median wall, s | Assignment evals (sum; median) | Unique assignments | Chunk scores (sum) | Forwards (sum) | Evals/s | Chunk scores/s |
|---|---|---|---|---|---|---|---|---|---|
| GA | 59 / 68 / 68 / 68 / 68 / **68** [68, 69] | 54 | 27.6 / 15.9 | 45,781; 378 | 45,781 | 19.97 M | 52,111 | 16.8 | 7,307 |
| MCTS | **63** / 66 / 68 / 67 / 67 / **67** [67, 71] | 77 | 100.3 / 18.8 | 95,548; 731 | 95,548 | 43.96 M | 196,639 | 9.6 | 4,428 |

**Reading:**
- **Paired outcome:** 67 roots succeed under both, 1 under GA only, 0 under MCTS only, and 4 still have unverified plans.
- **Early budgets favour MCTS:** 63 vs 59 at 10 s. From 30 s on, the two are equal within the unknowns.
- **MCTS keeps searching** to 300 s on its non-exhausted roots. GA's BOUNDED mode ends early, so its mean wall is lower.
- **Search efficiency vs throughput:** MCTS evaluates 2.1× more assignments, with every evaluated assignment distinct, for the same final success. Its evaluation throughput is lower (9.6 vs 16.8 per s) because it makes more forwards per evaluation (non-batched expansion calls).
- **Concurrency:** 4 GPU processes at the start of 79–82 % of runs. The rest ran at 1–3 during each lane's tail. Recorded per run.

### What this means (provisional, pending the remaining labels: E1 14, E2b 27, E3 7, panel f 15 + 4)

- **Batched scoring:** adopt. It is behaviour-preserving to 2.5e-6, gives 5.9–9.9× per readout and about 10× aggregate at 4 planners, and the paired rerun made comp99 planning several times faster.
- **Stopping: R13-CONV is not shown to be better than the current S1.**
  - It is confirmed non-inferior to budget-only on the untouched CAL_AUDIT cohort (0 losses, −19 % wall).
  - Against S1 it has fewer successes on CAL_AUDIT (52 vs 55) and on comp99 (63 vs 65).
  - S1 fails the predeclared accepted-stop failure criterion (failures are mostly on roots where budget-only also fails), yet its net success is equal or higher on every cohort.
  - Per the directive ("do not adopt unless evidence supports it"), **the stopping change is not adopted**. The decision between S1 and S0 (budget-only) is put to the user, together with the batched-scoring wall times.
