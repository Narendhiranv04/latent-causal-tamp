# R11 baseline audit: implementation correctness, horizon limits, fairness

Branch `naren/r11-baseline-audit` (from `naren/r11-adaptive-termination`). Directive: `BASELINE_AUDIT_DIRECTIVE.md` and extension
`BASELINE_AUDIT_EXT_AB.md` (2026-11-29). All originals are preserved; new artefacts are on gvlab2 under `naren_workspace/r11/bl_audit/`
and in `baseline_audit/` here. Frozen protocol for every corrected run: `baseline_audit/BASELINE_RERUN_PROTOCOL.md`, committed before
any corrected outcome existed.

## 0. Summary

1. **Defect D1, confirmed (the smoking gun).** The R11 "common 12-relocation cap" for E-M4M, MO-SeGMan and MS-MCTS never took effect.
   - `R11_KMAX=12` reached the planners' own contract (`analytical-baselines/baselines/analytical/contract.py:9`).
   - Every physical step, however, goes through the DISCO stage-2 `RepairEnv.transition` (`phys.py:203` -> `disco_grid/env.py:737`), which
     calls `disco_grid/data.py:214`: `if len(seq) > 3: violations.append("length_gt_3")`. Any 4th relocation therefore returned
     `PHYSICALLY_FAILED / INELIGIBLE`.
   - Evidence on the 99 BENCH_COMP runs:
     - `fail_INELIGIBLE` appeared in 56/99 E-M4M runs (4,360 rejected transitions), 53/99 MS-MCTS runs (780) and 7/99 MO-SeGMan runs (44);
     - `illegal_rejected` = 0 everywhere, so the planners' own contract accepted length 4+;
     - the R10 cap-3 runs show 0 INELIGIBLE.
   - `R11_FINAL_REPORT.md` §1 therefore misreports the analytical arms as "cap 12".
2. **Fix:** an adapter-local wrapper (`baseline_audit/fixed/envs.py`, `_lift_disco_length_cap`) that drops only `length_gt_3` when
   `len(seq) <= K_MAX`.
   - The dev witness test passes: the original layer rejects K4/K5 witnesses at step 4; the fixed layer executes them, returns terminal
     z = 1 and emits length-4/5 predictions.
   - The user-approved rerun under a frozen protocol is reported in §5.
3. **The K<=3 limits of DISCO-Grid and NOR-Grid are restrictions introduced by OUR adaptations**, not properties of the original methods.
   - DISCO (Saha et al.) is a long-horizon multi-object rearrangement method.
   - Ren & Qureshi retrieve objects iteratively until the target is retrievable.
   - Our code hard-wires depth 3 (file:line in §2).
   - Experiment A lifts these restrictions at inference (H = 12, no retraining; §6). Experiment B retrains on independent K4/K5 data (§8).
4. **REAP** is natively variable-length. Its fresh-cohort run existed, but its predictions were never converted. A copy bug in
   `run_fresh_bl2.sh` (fresh2 `chunk_00.csv` overwrites fresh `chunk_00.csv` in `fresh_all/`) would also have dropped wave-1 results.
   Both are fixed in the audit namespace.
5. **Even with the cap lifted, the analytical planners are budget-bound.**
   - One executed relocation (carried-state physics + motion planning) costs ~10-15 CPU-s, and a terminal check (connector + Y) costs more.
   - So 300 CPU-s buys only ~20-30 transitions. On the dev K4/K5 roots the corrected planners do reach depth 4 but still time out or exhaust.

## 1. Fidelity per method

| Method | Planning mechanism | Action generation | Search | Objective | Termination | Status |
|---|---|---|---|---|---|---|
| E-M4M (Saxena & Likhachev 2023) | Alg. 1 retained: gamma_OoI -> NGR -> MAPF-style ExpandState, negative cache, priority f(v) | CBS replaced by an optimal goal assignment over legal originally-empty cells; push -> executed pick-and-place | best-first over physical-state vertices (transposition fix) | phi1, phi2 kept; phi3 dropped (kinematic, masses not public) | Done(v) = terminal X/Y check; budget 300 CPU-s | **adapted** (documented in `ADAPTATIONS.md`) |
| MO-SeGMan (Tuncer et al. 2025) | single target task; critical-object rule kept | RRT re-plan per subset replaced by homotopy blocker sets; relocation points = legal cells, EDT >= 75th pct | SGFS, `max_iter = K_MAX + 1` (`mosegman.py:257`), stuck limit 2 | scene score + visit bonus as reference | terminal check; SGFS stuck limit; budget | **adapted**. ATSP over goal objects is **omitted** (single goal) |
| MS-MCTS (Ren & Qureshi 2023) | one stage (only T has a goal); Alg. 1/2 retained | discrete buffer cells instead of Gaussian offsets (m=2, 4 tries) | UCB1-Tuned MCTS, rollout `range(K_MAX + 1)` (`msmcts.py:152`) | -displacement | verified rollout returned; budget | **adapted** |
| DISCO-Grid (Saha et al., CoRL 2026; github.com/kallol-saha/DISCO) | P0 pretrain -> PW-MCTS (k=2, alpha=.3, C=1.5) -> policy + value distillation, kept | continuous flow-matching actors replaced by a categorical object x destination policy | training-only MCTS; simulation-free open-loop deployment | DISCO value targets kept | explicit STOP added; **depth 3 hard-wired (our adaptation)** | **adapted**; K<=3 = our restriction |
| NOR-Grid (Ren & Qureshi, ICRA 2024) | OSNet (which object) + RPNet (where), kept | region cost maps over grid cells | greedy rollout | homotopy-count supervision on collision-ignorant reference paths (witnessed paths NOT_RUN, documented) | STOP adapter added; **rollout depth 3 hard-wired (our adaptation)** | **adapted**; K<=3 = our restriction |
| REAP (teammate SHELF66 adaptation, `learned_reap`, rss-ebm-infeasibility yadu/REAP) | REAP GNN policy + Q-guided search, retrained on SHELF66 | PDDL pick/place, teacher feasibility checker | REAP search, tl = 300 s, budget 16,384 | as REAP | solved / timeout | **adapted** (checker, batching, `worker_time_limit_s`); variable length native |

**Evaluation adapter (all methods).**
- Each committed plan is re-verified by the same `phys_ext.py` R11_EXT_12 evaluator: X_CHUNKED with bounds [L] (baselines execute all
  moves from the carried state, with no interim connector), final connector, endpoint Y for t0, and continuous replay.
- Monotone contract: each object moves at most once, to an originally empty cell, and the target is protected. These are planner-side
  restrictions shared by all methods, not native to the papers (E-M4M and MO-SeGMan are non-monotone). This is disclosed; native
  non-monotone success is not measurable in this harness.

## 2. Horizon trace (every depth / length / candidate limit)

| Location | Limit | Effect on R11 BENCH_COMP |
|---|---|---|
| `analytical/contract.py:9` | `K_MAX = env R11_KMAX (default 3)` | 12 in R11 comp/fresh runs (`run_comp.sh`, `run_fresh_bl.sh`) |
| `analytical/contract.py:45,50` | eligible / legality use K_MAX | fine at 12 |
| `analytical/phys.py:107` | `len(prefix) > K_MAX` -> rejected | fine at 12 (illegal_rejected = 0) |
| `analytical/em4m.py:135` | expand closes at K_MAX | fine |
| `analytical/mosegman.py:257` | SGFS `idx < K_MAX + 1`, `stuck_lim = 2` | fine; the stuck limit is the reference behaviour |
| `analytical/msmcts.py:152` | rollout `range(K_MAX + 1)` | fine |
| **`disco_grid/data.py:214`** | **`len(seq) > 3 -> length_gt_3`** | **hard cap 3 for all three analytical planners (D1)** |
| `disco_grid/env.py:737-748` | 3D transition calls `validate_repair_sequence` -> INELIGIBLE | the path of D1 |
| `disco_grid/data.py:187` | `legal_actions_at_prefix`: `depth >= 3` -> no actions | DISCO-Grid inference/training cap (adaptation) |
| `disco_grid/env.py:1012`, `evaluate.py:95`, `policy.py:1053,1133` | `remaining_steps = 3 - depth` / `3` | DISCO observation horizon |
| `disco_grid/policy.py:198,286` | feature `remaining_steps / 3` | horizon feature normalised to 3 |
| `disco_grid/evaluate.py:158` | `depth = 3 - remaining_steps` | rule branching (root vs intermediate) |
| `disco_grid/evaluate.py:299,376` | open-loop / closed-loop loops `range(3)` | DISCO output length <= 3 |
| `disco_grid/mcts.py:742`, cohort `per_tree.max_depth = 3` | training MCTS depth 3 | training data K<=3 |
| `neural_object_retrieval/policy.py:57,62` | `for depth in range(4)`, `if depth == 3: break` | NOR output length <= 3 |
| `neural_object_retrieval/graph.py:37` | `is_legal`: 1 <= len <= 3 | not on the predict path |
| REAP `run_reap.sh` | tl = 300 s, budget 16,384 | variable length; no K cap |
| `phys_ext.py:25` | `MAX_RELOC_R11 = 12` | evaluator, fine |

**Can each method generate, retain and return 4/5-action plans?**
- Before the fix:
  - analytical planners: they generate depth-4 candidates (`max_depth_tried` 4), but the physics layer rejects every 4th step, so no
    plan of 4+ actions can be retained or returned;
  - DISCO and NOR: they cannot generate one at all.
- After the fix / Experiment A: all can. See §3 (witness test) and §6 (DISCO returns lengths 1-9, NOR 3-7).

## 3. Controlled dev diagnostic (K = 1..5; stage-1 / pilot dev roots only; never TEST or fresh)

**Suite.** Two roots per K, chosen from roots whose shortest verified R11_EXT_12 witness has length K (`baseline_audit/diag_sel.json`,
from `reports/stage1/phys*.jsonl`).

**Witness test** (`witness_test.py`; oracle plans used for diagnosis only). Each witness is stepped through the analytical physical layer
(carried state), then the terminal check runs and the prediction line is emitted:

| K | original layer (R11_KMAX = 12) | fixed layer |
|---|---|---|
| 1-3 (6 roots) | executed, z = 1, returned length = K | identical |
| 4 (2 roots) | `step4_failed`, INELIGIBLE = 1, returned 0 | executed 4, z = 1, returned 4 |
| 5 (2 roots) | `step4_failed`, INELIGIBLE = 1, returned 0 | executed 5, z = 1, returned 5 |

The returned prediction equals the witness sequence, which was already verified X = Y = replay = 1 under R11_EXT_12. The output therefore
reaches the verifier faithfully.

**Planner diagnostic** (`diag_K1to5_summary.txt`): 10 roots x 3 methods x {original, fixed}, 300 CPU-s, with depth instrumentation.
- K1-K3 outcomes are identical between original and fixed.
- On the K4/K5 roots, the fixed variants execute depth-4 transitions and INELIGIBLE drops to 0:
  - E-M4M: 40 -> 0 INELIGIBLE;
  - MS-MCTS: 8 -> 0, with `max_depth_exec` 3 -> 4.
- No 4/5-action plan is found within 300 CPU-s. The remaining failure is budget / search, not the cap: ~20-30 executed transitions per
  run, and MO-SeGMan exhausts after 18-48 CPU-s because SGFS stalls (stuck limit 2) before any relocation.
- Candidate coverage: the witness objects and destinations lie inside each planner's action grammar (legal originally-empty cells), as
  the witness test executes them through the same grammar. Whether a planner's candidate *selection* proposes them is method-specific:
  - E-M4M's NGR agents come from the obstacle-ignorant path blockers;
  - MS-MCTS's O_b comes from linear paths, a coarse proxy in 3D (`ADAPTATIONS.md` §3D).

## 4. Failure decomposition (BENCH_COMP 99, original R11 analytical runs)

| Method | SOLVED | TIMEOUT (budget) | EXHAUSTED (search space) | roots with INELIGIBLE (cap) | mean CPU-s |
|---|---|---|---|---|---|
| E-M4M | 13 | 86 | 0 | 56 | 281.6 |
| MO-SeGMan | 2 | 58 | 39 | 7 | 212.6 |
| MS-MCTS | 1 | 29 | 69 | 53 | 201.4 |

For the corrected rerun see §5. The original runs had no committed-plan verification failures: every original REPAIR on these roots also verified. Verified outcomes are decomposed into no_repair / fail_X (motion or connector) / fail_Y (endpoint) /
fail_replay, as in `agg_audit.py`.

## 5. Corrected analytical rerun (frozen protocol; user-approved)

Protocol: `baseline_audit/BASELINE_RERUN_PROTOCOL.md`. 117 roots (BENCH_COMP 99 + fresh long 18, r11g/r11h ids, public rows only);
E-M4M / MO-SeGMan / MS-MCTS, paper config, seed 0, 300 CPU-s, R11_KMAX 12, fixed `envs.py` only; gvlab2, 21 lanes; predictions sealed
(`rerun/SHA256SUMS`) before verification; unchanged R11_EXT_12 evaluator; 0 unverified (`baseline_audit/AGG_117.json`).

| Method | Corrected (cap 12 effective) | Original (effective cap 3) | comp99 / fresh18 corrected (orig) | paired gain/loss, sign p | max returned length |
|---|---|---|---|---|---|
| E-M4M | **22 / 117** [.128, .268] | 14 / 117 [.073, .191] | 20 / 2 (13 / 1) | +8 / −0, p = .008 | 4 (was 3) |
| MO-SeGMan | **4 / 117** [.013, .085] | 3 / 117 [.009, .073] | 4 / 0 (2 / 1) | +2 / −1, p = 1.0 | 4 |
| MS-MCTS | **8 / 117** [.035, .129] | 1 / 117 [.002, .047] | 4 / 4 (1 / 0) | +7 / −0, p = .016 | 4 |

**Failure decomposition (corrected).** Every committed REPAIR verified X = Y = replay = 1, so there are 0 motion / endpoint / contract /
serialization failures among committed plans; every failure is a no-repair:

| Method | SOLVED | TIMEOUT (budget exhaustion) | EXHAUSTED (search space / stuck) | INELIGIBLE | transitions / run | terminal checks / run | CPU-h |
|---|---|---|---|---|---|---|---|
| E-M4M | 22 | 95 | 0 | 0 | 16.4 | 5.2 | 9.0 |
| MO-SeGMan | 4 | 73 | 40 | 0 | 10.9 | 2.4 | 7.0 |
| MS-MCTS | 8 | 58 | 51 | 0 | 14.3 | 4.4 | 7.4 |

Max depth tried / executed per run:
- E-M4M: tried 4+ in 68/117 runs, executed 4+ in 37;
- MS-MCTS: tried 4+ in 61, executed 4+ in 52;
- MO-SeGMan: tried 4 in 10, executed 4 in 8.

Returned lengths (corrected):
- E-M4M: 1×1, 3×12, 4×9;
- MO-SeGMan: 2, 3, 3, 4;
- MS-MCTS: 3×1, 4×7.

The fix is decisive for E-M4M and MS-MCTS. What remains binding is the 300 CPU-s oracle-physics budget (~10-15 CPU-s per executed
relocation), not the horizon.

**Measured cost.** Planning 23.4 CPU-h (2.4 h wall on 21 lanes). Verification 40 new jobs, 0.4 CPU-h.

## 6. Experiment A: learned baselines, OOD horizon (frozen K<=3 checkpoints, variable-H inference, H = 12)

**Code.** `baseline_audit/learned_varH.patch`. `DISCO_H` / `NOR_H` default to 3, which reproduces the originals: parity is 99/99 identical
decisions and moves for DISCO s0/s1/s2 and NOR on BENCH_COMP.

**Horizon feature.** DISCO's `remaining_steps` keeps its exact meaning (H - depth) for legality and depth bookkeeping. The network feature
is `min(remaining, 3) / 3`, i.e. the remaining budget saturated at the training maximum, so every input stays in the training support
{0, 1/3, 2/3, 1}.
- This is the honest extension of a feature that was only ever trained on budgets <= 3.
- Disclosed: from depth 1 on, the network sees "3 or more steps left" (= 1) where training showed 2/3 or 1/3.
- Depth remains visible through the moved-object mask.
- NOR has no horizon input. Its STOP head is evaluated at every depth, and the first depth with p >= TAU is committed (rule unchanged).

**Results** (117 long roots = BENCH_COMP 99 + fresh long 18; R11_EXT_12; 0 unverified):

| Method | H = 3 (original) | H = 12 (Exp A) | Wilson 95% (H12) | returned lengths (H12) | failures (H12) |
|---|---|---|---|---|---|
| DISCO s0 | 2 / 117 | 6 / 117 | .024-.107 | 1-9 (mostly 4-5) | fail_X 101, fail_Y 10 |
| DISCO s1 | — | 7 / 117 | .029-.118 | 1-9 | fail_X 101, fail_Y 9 |
| DISCO s2 | — | 6 / 117 | .024-.107 | 1-9 | fail_X 102, fail_Y 9 |
| NOR s0 | 2 / 117 | 2 / 117 | .005-.060 | 0 (98 abstain), 3-7 | fail_X 17 |
| REAP (native) | 23 / 99 comp | 29 / 117 (23 comp + 6 fresh long) | .178-.333 | 3-7 | fail_X 22, 66 timeout -> abstain |

- DISCO s0, H12 vs H3, paired: +5 / -1, sign p = .22.
- Lifting our adaptation restriction lets DISCO and NOR emit long plans, but the open-loop predicted-edit plans of length 4+ are mostly
  not physically executable (fail_X).
- Verification cost: 27,216 CPU-s (342 jobs, gvlab2).

## 7. Fairness

- **R10 vs R11 horizon inconsistency.**
  - MIXED-469 reuses sealed R10 cap-3 analytical runs on the 370 short roots. That is consistent: their reference length is <= 3, and
    the R10 cap was effective.
  - On the 99 BENCH_COMP roots, R11 declared cap 12 but D1 made it effectively 3. Both now report an *effective cap 3* on short roots
    and a corrected cap 12 on long roots (§5).
  - The DISCO/NOR rows on MIXED-469 were H = 3 (adaptation restriction); Experiment A gives the H = 12 row.
- **Budgets, never interchangeable:**
  - analytical: 300 CPU-s per root on one core, physics included;
  - REAP: tl = 300 s per problem, ~257 CPU-s per root measured on comp99 (25,439 CPU-s / 99);
  - DISCO/NOR: CPU inference in milliseconds to seconds, no simulator calls during selection;
  - ours (GA-MCTS / REC): Blackwell GPU process plus CPU; wall and CPU reported separately in `R11_FINAL_REPORT.md`.
- **Native vs contract success.** Every row is success under our monotone pick-and-place contract with R11_EXT_12 verification. Native
  (non-monotone, own motion planner) success is not measurable here, and this is disclosed.
- **Adaptations disclosed** in §1 and in the methods' `ADAPTATIONS.md` / READMEs. No capability was silently removed beyond the depth-3
  restriction, which is now lifted.

## 8. Learned-baseline provenance and Experiment B

**Provenance.**
- DISCO-Grid frozen R1_ALL_succonly s0-2: 86 3D TRAIN roots (V3.4 TRAIN, K0-3 + NONE ladder), 172 trees (R0 + R1).
  `per_tree.max_depth = 3`, 32 sim calls, 24 iterations; 51 CPU-h measured (sum of tree wall time, single-thread).
- NOR full_s0: 1,766 3D TRAIN roots, reference-path labels 5.0 CPU-h, GPU 2.3 min/seed.
- REAP 12h: 600 train roots of `split_v4.json` (class-proportional, K<=3) + 50 val; 21,593 s wall x 12 workers per segment, 2 segments;
  370 TEST roots never used.
- All three checkpoints are therefore K<=3-trained.

**Experiment B inventory** (`baseline_audit/expB_inventory.txt`). Independent K>=4 roots: a root is excluded when its parent family
appears in BENCH_COMP-99, fresh-118, TEST_SHORT-370 or the BENCH_SHORT union.
- 14 r11-derivation K4 roots (9 families); 27 further roots share fresh families and are EXCLUDED;
- 5 k45-A4 roots;
- 11 STOP_DEV / pilot roots (disclosed: our policy-development data);
- 9 REAP `raw_k4_ordered`.
- Total 39.

New generation (namespaces r11x/r11y/r11z, new slot ids hence new seeds and families) is running under the frozen deadline rule in
`BASELINE_RERUN_PROTOCOL.md`. Status and results below.

**Experiment B results.** The frozen protocol is in `BASELINE_RERUN_PROTOCOL.md` (Exp B section, frozen 00:15 IST).

*Training set: 79 roots* (`baseline_audit/expB/EXPB_TRAINING_SET.json`).
- 40 new: 34 K4 + 6 K5, from 19 new families (Blackwell r11y 28, gvlab r11x 10, gvlab2 r11z 2).
- 39 inventory roots, of which 11 are STOP_DEV / pilot roots: our policy-development data, disclosed.
- Family-disjointness check against BENCH_COMP-99, fresh-118, TEST_SHORT-370 and the BENCH_SHORT union: 0 overlaps.
- The CUTOFF fired by the 40th-root clause at 2026-11-29T21:50:51Z (03:20 IST). Derivation ran on to 07:00, because the automatic stop
  on the 40th root was not armed. The 41 roots accepted after the CUTOFF are excluded, as the frozen rule requires. Disclosed.

*Reductions (disclosed):*
- DISCO: one collection round instead of two.
- REAP: one 3 h fine-tune segment instead of 6 h.
- Generation was thermally throttled on Blackwell and gvlab2, and stopped on the laptop.

*DISCO.*
- Collection: unchanged PW-MCTS, max depth 6, 64 sim calls, 48 iterations, frozen R1 s0 prior, one tree per training root. 79 trees:
  29 with a verified solution, 53 successful terminal nodes, 24.5 CPU-h.
- Distillation: the unchanged `campaign.fit_worker` on R0 86 + R1 86 + 79 new = 251 trees, warm-started from the frozen R1 fits,
  45 epochs, seeds 0-2, ~0.6 CPU-h in total (`expB/disco_fit_results.json`).
- Reported arm under the frozen rule: successful_only, since there are 53 >= 10 successful paths.
- Additional horizon constant found and fixed: `disco_grid/distill.py:110` checked `remaining_steps == 3 - depth`. It now accepts each
  tree's own horizon (3 or H). O0 features are unchanged (saturated feature as in Exp A).

*NOR.*
- Training rollout extended to depth 6, plus the 79 roots: OSNet / RPNet targets from collision-ignorant reference paths and verified
  witness prefixes.
- STOP labels: S0 = 0 (decided: the root needs repair) and witness endpoint = 1. These two labels are the only additions; the
  "never invent a negative" rule still holds.
- Tensors: 18,444 states (vs 16,069 originally), OSNet 10,869 targets, RPNet 24,409, STOP 7,829.
- Retrained with 3 seeds on the Blackwell GPU, same hyper-parameters. T recalibrated on decided VAL endpoints by the original rule.

*Evaluation.* Same 117 roots, H = 12 inference, predictions sealed (`expB/pred/SHA256SUMS_*` on gvlab2), R11_EXT_12 on gvlab2,
0 unverified.

| Method | Exp A (frozen, H 12) | **Exp B (retrained)** | Wilson 95% (Exp B) | comp99 / fresh18 (Exp B) | failures (Exp B) |
|---|---|---|---|---|---|
| DISCO s0 | 6 / 117 | **9 / 117** | .041-.140 | 7 / 2 | fail_X 104, fail_Y 3, no-repair 1 |
| DISCO s1 | 7 / 117 | **9 / 117** | .041-.140 | 8 / 1 | fail_X 101, fail_Y 7 |
| DISCO s2 | 6 / 117 | **5 / 117** | .018-.096 | 4 / 1 | fail_X 104, fail_Y 8 |
| NOR s0 | 2 / 117 | **0 / 117** | .000-.032 | 0 / 0 | no-repair 102, fail_X 15 |
| NOR s1 | — | **0 / 117** | .000-.032 | 0 / 0 | no-repair 82, fail_X 34, fail_Y 1 |
| NOR s2 | — | **1 / 117** | .002-.047 | 1 / 0 | no-repair 94, fail_X 21, fail_Y 1 |
| REAP | 29 / 117 (native, original runs) | **8 / 117** | .035-.129 | 6 / 2 | no-repair 92, fail_X 17 |

- **REAP Exp B is effectively a Q-only fine-tune (disclosed limitation).**
  - The 3 h segment hit its walltime (exit 143). `run_train66.sh` then copied the validation-best checkpoint, which came from the first
    validation pass (58/306).
  - The copied `policy_gnn.pt` and `policy_readout.pt` are byte-identical to the frozen 12h model; only `q_gnn` and `q_readout` changed.
- **Harness control (diagnostic, not tuning).** The frozen 12h model was run on the same harness used for the Exp B eval (one
  117-problem chunk, 8 parallel workers, tl 300 s, budget 16,384).
  - It scored 28 / 117 [.171, .324]: comp 22 vs 23 originally, fresh long 6 vs 6. This reproduces the native 29.
  - So the drop to 8 is caused by the fine-tuned Q networks, not by the harness. Under the predeclared rule the Exp B number is reported
    as is.
  - REAP eval cost on gvlab2: Exp B 33,147 CPU-s (4,425 s wall, 8 workers); control 30,269 CPU-s.
- Retraining on independent K4/K5 data does not materially change either learned baseline: DISCO goes from 6-7 to 5-9, NOR from 2 to
  0-1. For REAP, the walltime-limited Q-only fine-tune degrades it (29 -> 8).
- DISCO's long open-loop plans remain physically non-executable (fail_X), and NOR mostly abstains.
- Verification cost: DISCO 350 jobs, 6.6 CPU-h; NOR 73 jobs, 0.7 CPU-h.

## 9. Confirmed defects

| ID | Defect | Evidence | Status |
|---|---|---|---|
| D1 | Analytical baselines effectively capped at 3 despite R11_KMAX = 12 | `disco_grid/data.py:214`, `env.py:737`; 4,360 / 780 / 44 INELIGIBLE on comp; witness test | fixed + rerun (§5) |
| D2 | DISCO-Grid / NOR-Grid depth 3 hard-wired by our adaptation, reported as if native | §2 table | Exp A (H = 12) + Exp B |
| D3 | REAP fresh predictions never converted; `fresh_all` copy overwrote wave-1 `chunk_00.csv` | `run_fresh_bl2.sh` `cp` line; 16 vs 18 long roots | fixed (audit namespace) |
| D4 | `R11_FINAL_REPORT.md` describes analytical BENCH_COMP runs as cap 12 and DISCO/NOR limits as native | report §1 | to be corrected in the manuscript tables |

## 10. Compute (measured)

| Experiment | CPU-h | GPU-h | wall | host |
|---|---|---|---|---|
| Dev K1-5 diagnostic (2 × 30 runs) + witness test | ~4.5 | 0 | 0.4 h | gvlab2 |
| Corrected analytical rerun (117 × 3) | 23.4 planning + 0.4 verification | 0 | 2.4 h + 0.1 h | gvlab2 |
| Exp A learned inference (DISCO × 3, NOR; 117) | < 0.1 | 0 | minutes | gvlab2 (CPU) |
| Exp A verification (342 jobs) | 7.6 | 0 | 1.3 h | gvlab2 |
| REAP fresh-long verification (10 jobs) | 0.16 | 0 | 0.2 h | gvlab2 |
| Exp B (approved staged plan, ≤ 1.3 × 390 CPU-h) | see §8 | ~1 | ~12 h | gvlab, Blackwell, gvlab2 (evaluation only), laptop |
