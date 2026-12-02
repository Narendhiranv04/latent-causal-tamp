# R12.0 fidelity audit: original methods vs our adaptations

Classes: **A** necessary adaptation to the common benchmark; **B** harmless implementation difference; **C** potentially
performance-affecting deviation; **D** confirmed implementation defect. Source-level notes (papers fully extracted, official repos
cloned at the commits below) are in `sources/ORIGINAL_SOURCES.md` (this directory).

## Sources

| Method | Paper | Official code @ commit | Our adaptation (code) |
|---|---|---|---|
| E-M4M | arXiv 2303.13385v1 (ICAPS 2023); M4M 2303.13352v1 (ICRA 2023) | github.com/dhruvms/em4m @ 791fc0af0ff5; m4m @ 54b38840df90 | `baselines/analytical/em4m.py` (`naren/analytical-baselines-k3-finalize` @ 7ae0e54b7d), `ADAPTATIONS.md` |
| MO-SeGMan | arXiv 2511.01476v1 | github.com/CankutBoraTuncer/MO-SeGMan @ 938c2a3e710a | `baselines/analytical/mosegman.py` |
| MS-MCTS | arXiv 2305.17175v3 (IROS 2024) | none found | `baselines/analytical/msmcts.py` |
| REAP | arXiv 2610.23973v1 (CoRL 2026) | github.com/elicited-preconditions/reap @ d2ba23dfdd8d (= the commit our copy is built on) | teammate shelf66 adaptation `reap_shelf/` (`reap_yadu.patch`), gvlab2 `naren_workspace/r11/bl_audit/reap_ft` (own copy) |
| DISCO | arXiv 2610.25785v1 (CoRL 2026) | github.com/kallol-saha/DISCO @ 93245fe258ab (our README pinned c62b32e5) | `baselines/disco_grid/` (`naren/disco-grid-final` @ 56b71743e9; frozen copy gvlab2 `r10/baselines/learned/code/disco_grid`) |
| NOR | arXiv 2402.06976v1 (ICRA 2024) | none found | `baselines/neural_object_retrieval/` (`naren/baseline-sorc-grid` @ 58d2e4c84a) |

## Common benchmark layer (all methods)

| Aspect | Originals | Ours | Class |
|---|---|---|---|
| Domain | continuous poses (E-M4M, MO-SeGMan, DISCO, NOR), discrete grid (REAP) | 6x6 confined shelf, xArm7 side grasps, MuJoCo, objects on cells | A |
| Rearrangement grammar | non-monotone (E-M4M pushes many objects, MO-SeGMan / MS-MCTS / REAP move objects repeatedly) | monotone: each non-target object at most once, to an originally-empty legal cell, never the goal cell | A (shared contract; native non-monotone success not measurable — disclosed per method, "restricted-grid adaptation") |
| Goal | retrieve / place goal objects | make one fixed target task feasible (terminal connector to q_ref + target Y) | A |
| Horizon | none / num objects / loop limit 5 | H_max = 12 everywhere (R12) | A |
| Analytical length cap | — | `disco_grid/data.py:214` `length_gt_3` reached through `RepairEnv.transition` (`env.py:737`) | **D (D1)**; fixed by `fixed/envs.py`, generalised to H_max in R12 |

## E-M4M

| Aspect | Original | Ours | Class | R12 |
|---|---|---|---|---|
| Action | non-prehensile pushes (line segments, PyBullet-validated), many objects may move | one executed pick-and-place relocation per object | A (benchmark is pick-and-place) — restricted-grid adaptation | keep, disclose |
| Placement | CBS on 4-connected 1 cm grid; goals outside NGR | optimal goal assignment (Hungarian on lattice distances) over legal originally-empty cells outside NGR | A/B (CBS paths are irrelevant to pick-and-place; assignment keeps "which object goes where") | keep |
| Search | best-first over rearrangement vertices, κ invalid goals, re-expansion, +/- caches | same control flow; transition cache, negative cache with lattice box | B | keep |
| Priority | Naive Bayes φ1, φ2, φ3 (MLE, 2,400 points) | φ1, φ2 with the reference constants, φ3 dropped (masses not public) | C (minor; φ3 needs non-public parameters) → A | keep, disclose |
| Termination | Done(v): NGR clear or retrieval plan succeeds | terminal check at every vertex (connector + Y) | A | keep |
| Budget | 5 min | 300 CPU-s (R11 reference) | C (budget-bound, §5 audit) | 300 CPU-s reference + anytime cuts |
| Horizon | none | contract K_MAX = 12 but physics capped at 3 (D1) | **D** (fixed) | H_max 12 throughout; regression test |

## MO-SeGMan

| Aspect | Original | Ours | Class | R12 |
|---|---|---|---|---|
| Goal order | dependency graph + ATSP (Gurobi) over goal objects | single target -> sequence [T] | A | keep |
| Critical set | power-set elimination with RRT re-plan per subset | subset feasibility = some obstacle-ignorant plan's blockers lie within the subset (no RRT per subset) | C (approximation of feasibility test; the executed transitions/terminal still decide) | keep, disclose |
| Relocation points | local occupancy + EDT + mask convolution, count ∝ w_r | legal originally-empty cells off the path sweep, EDT >= 75th pct, same k / 20 / amount | A | keep |
| SGFS | iteration limit (unstated), stuck limit max(2, |O_g|/4), c0/visit | max_iter = K_MAX + 1 (13 at H_max 12), stuck 2, 5/sqrt(visit+1) (reference code) | B | keep |
| Motion | KOMO + Bi-RRT, kinematic only | physical execution of each relocation | A | keep |
| Budget | 1000 s | 300 CPU-s | C | anytime cuts; budget disclosed |

## MS-MCTS

| Aspect | Original | Ours | Class | R12 |
|---|---|---|---|---|
| Stages | topological order over goal objects | one stage (only T has a goal) | A | keep |
| Buffers | grid points + Gaussian offsets, filtered, nearest m | legal originally-empty cells off paths, nearest first, m = 2 successes, 4 tries | A (grid) + C (m, tries not stated) | keep, disclose |
| Paths | linear XY tunnel + SAT | linear paths projected from base; executed transitions decide | A | keep |
| Rollout / reward | random regions until o_k at goal; −displacement; tuned UCB | same; UCB1-Tuned; a verified rollout is returned | B | keep |
| Stuck threshold | unstated | 2 | C (unstated in paper) | keep, disclose |
| Budget | 60 s | 300 CPU-s | B (more than native) | keep |
| Horizon | none | rollout `range(K_MAX+1)` | fine at 12 after D1 fix | — |

## REAP

| Aspect | Original (paper / official code) | Ours (shelf66) | Class | R12 |
|---|---|---|---|---|
| Representation | relational PDDL state graph, one atom per applicable action | same (shelf66 PDDL via `roots66_to_pddl.py` / `prep.py`) | B | keep |
| Model | one R-GNN (30 shared layers, width 64 shelf) with Q head; code adds a softmax policy head trained jointly with aux CE 0.1 | official code unchanged (`worker.py`) | — | keep |
| **Policy modules** | `policy_gnn` is constructed and saved but never used in any forward pass (`utils.py:123-139` policy head uses `q_gnn`); `policy_readout` gets gradients but is in no optimizer (`worker.py:506-512`: Adam over `q_readout`, `q_pooling`, `q_gnn` only); config comment: "aux policy CE ... trains only the GNN trunk" | identical | **native behaviour, not a defect.** R11's "policy GNN / readout byte-identical" is expected for every REAP run, including from-scratch | R12 records module hashes to show it; documents it |
| Feasibility oracle | MINK/RRT, VAMP, or a precomputed motion library (shelf) | shelf66 teacher library (`lib66v2`, YADU_LIB) + teacher on a miss | A | keep |
| Training | async DQN, ε-greedy WA* w=2, frozen target copy per trainer iteration, dead-end −50, replay 20 chunks, adaptive budget 4096 (+1024, cap 16384), wall-clock limited (paper ablations 24 h) | same config (`confined.yaml`); `search_batching 64`, `worker_time_limit_s 60` (slow teacher checker) | B/A | keep |
| Schedule (historical 12h model) | — | lineage v4_part* -> v4_s1 (1.2 h) -> seg1 (4.3 h) -> seg2 (6.0 h), 12 workers, final weights | C (pieced lineage) | Arm A/B from scratch, one documented 12 h schedule, resumable segments |
| R11 Exp B | — | 3 h warm-start fine-tune; in-training validation of 306 problems x 300 s completed one pass only | **D (schedule incomplete)** | replaced by full from-scratch runs |
| Checkpoint | confined shelf: final weights; other envs: validation-best | final weights (copied run dir) | B | final weights of the completed schedule; VAL curve from snapshots |
| Horizon | no horizon input (paper); depth uncapped | `HorizonHGraphEncoder` exists but confined config uses the standard encoder | B | keep |
| Inference | GBFS on Q, motion-planner check per expansion, 300 s | tl 300 s, budget 16,384, 8 workers | B | keep |
| Conversion | — | `run_fresh_bl2.sh` overwrote wave-1 `chunk_00.csv` (D3) | **D (D3)**; fixed | per-chunk namespaced conversion + count gate |

## DISCO

| Aspect | Original | Ours (R11) | Class | R12 |
|---|---|---|---|---|
| Actions | two rectified-flow actors (grasp, place) over point clouds; per-object policy | factorised categorical object x destination over known geometry | A | keep |
| Pre-training | BC on single-step feasible placements | P0 on Q2 single-step positives | B | retrain P0 with corrected schema |
| Search | training-only PW-MCTS, k 2, α .3, C 1.5, B 32, max depth = #objects | same constants, B = 2, max depth 3 (R11 Exp B 6) | **D (D2, depth 3 ours)**; B = 2 C | depth H_max, B per pilot (disclosed) |
| Rewards / prior | progress reward; round 1 prior = progress, round 2 = Q | geometric reward; R1 prior from P0 / R2 from Q1 | B | keep |
| Policy target | **all feasible expanded edges** (§4.3, Eq. 12; ablation 52.8 % vs 32.3 % succ-only) | frozen arm R1_ALL_succonly; Exp B succ-only by frozen rule | **C** | all-feasible edges (primary) |
| Value target | fraction of successful visited leaves, BCE weighted log(1+#leaves) | same | — | keep |
| Rounds | 2 | R0 + R1 (2) for K<=3; Exp B one new round | C | 2 rounds per arm |
| Horizon feature | none (inputs: point clouds + actions) | `remaining_steps/3` (`policy.py:198,286`), saturated `min(rem,3)/3` in Exp A/B | **C** | removed (feature held at 0, schema `o0_noH`), both arms retrained |
| STOP | none; episode ends at goal, horizon, or no feasible action | learned STOP token + Q(STOP) | C | removed in primary (goal test before each action); learned-STOP kept as diagnostic |
| Inference | closed-loop: sample B, execute argmax Q, re-observe; no simulator lookahead | primary open-loop predicted edits (no execution), closed-loop secondary | **C** | closed-loop primary; `DISCO-OL` diagnostic |
| Depth limits at inference | — | `data.py:187`, `env.py:1012`, `evaluate.py:95,158,299,376`, `policy.py:198,286,1053,1133`, `mcts.py:742`, `distill.py:110` | **D (D2)** | parameterised by H_max, regression tests |

## NOR

| Aspect | Original | Ours (R11) | Class | R12 |
|---|---|---|---|---|
| Inputs | object boxes, region cells (observed flag), robot base, target grasp | object tokens, cell tokens, goal features | A (full observability) | keep |
| OSNet | Transformer, MSE on normalised blocking counts of collision-ignorant RRT paths | same (`homotopy.py` reference paths, counts) | B | keep |
| RPNet | max cost for occupied / unobserved / path-blocking regions, else distance to the object's initial location | illegal or majority-swept -> 1, else 0.9 x distance / max | B | keep |
| Training states | not stated | S0 + label-policy greedy rollout <= 3 (Exp B 6) + witness prefixes | D2 (depth) | rollout to H_max |
| Termination | RRT-Connect reachability check of the target before each step; stop when reachable; loop limit 5 = failure | learned STOP head (BCE on decided endpoint Y), calibrated τ; no reachability check | **C** | goal test before each step (primary) |
| Execution | relocation performed if its path exists; state updated by execution | open-loop hypothetical edits, no execution, verified only at the end | **C** | closed-loop physical execution; NO_PLAN_FOUND -> next region / next object |
| Depth | loop limit 5 | `policy.py:57,62` depth 3 | **D (D2)** | H_max 12 (paper 5, disclosed) |
| STOP labels (R11 Exp B) | — | added S0 = 0 and witness endpoint = 1 to the "decided endpoint Y only" rule | C (report vs frozen rule discrepancy) | diagnostic only; labels = decided endpoint Y |

## Conclusions of the audit

1. REAP's unchanged policy modules are native; R11 Exp B failed because of an incomplete warm-start schedule, not frozen modules.
2. DISCO-Grid's primary R11 protocol deviated from native DISCO in four performance-relevant ways (open-loop, learned STOP,
   horizon feature, successful-only distillation) besides the depth defect. R12 restores the native mechanism.
3. NOR-Grid's learned STOP and open-loop hypothetical edits replace the paper's reachability-checked closed-loop retrieval. R12
   restores it; the learned-STOP adapter becomes a diagnostic.
4. Analytical planners: no material deviation beyond D1 and the shared pick-and-place / monotone contract; remaining C items are
   unstated paper parameters or approximations required by the grid; budgets disclosed.

## Final R12 evaluation contract (appended 2026-12-02; the audit above is unchanged)

- **Common physical contract for every method.** Monotone pick-and-place: each object moves at most once, to an originally empty cell, the target is protected, and at most H_max = 12 relocations. Analytical cap-12 runs use the corrected adapter (D1 fixed). DISCO and NOR are parameterised by H_max (D2 removed).
- **Common verification.** Every returned plan is verified by the same unchanged R11_EXT_12 evaluator: `phys_ext.py` sha256 20658644…, X_CHUNKED execution with the plan's own chunk bounds, final connector, endpoint Y, continuous replay.
  - Baselines execute one continuous chunk, bounds [L].
  - LEGOLAS / OvA plans keep their own partition: OvA-A uses singleton bounds [1..L]; OvA-B and LEGOLAS use their DP chunks.
  - Labels are reused only on an exact (scene, ordered moves, bounds) key, never across a different partition.
  - Verifier label parity on 20 gvlab2-verified plans: gvlab 20/20, laptop 20/20, Blackwell 20/20 (run 2, after an uncontended rerun; run 1 had 4 capped UNKNOWN components and 0 label conflicts).
- **Planning hosts.** Plan parity was checked against gvlab2:
  - gvlab: analytical / NOR identical plans on 10 dev roots, except 3 E-M4M budget-bound runs; DISCO closed-loop PASS.
  - laptop: 8/8 analytical, 10/10 NOR.
  - Blackwell: REAP sanity roots; OvA gate roots (identical plans, energy diff ~1e-9).
  - Fixed per-scene CPU budgets mean slower hosts search less within 300 CPU-s. Hosts are recorded per registry row; cross-host timing differences were accepted by the user.
- **Calls.** Mean online motion-planner calls per scene during planning, recorded separately from physics queries. Ours / OvA = 0 / 0.

## Reconciliation: historical unbatched GA-MCTS-ADAPT on TEST_SHORT 241 (registry 199 vs R13 relabel 185)

Recomputed in final/RECONCILE_R11_ADAPT_TS241.json.

- **Registry source.** The registry's 199/241 (82.6 %) is R11 A3 `reports/a3_mixed/MIXED_RESULTS.json` `per_root[...]['GA-MCTS-ADAPT'].o`. Those labels come from R11's own A3 ledgers, verified on Blackwell with R11_EXT_12:
  - `a3_mixed/online/phys.jsonl` (new keys);
  - `a3_mixed/budget/phys.jsonl` (222 of the 241 final ADAPT plans are SAME_AS the budget run's plans);
  - `phys_b.jsonl`.
- **Check.** Re-deriving every root from `online/selection.json` (point `final`) gives exactly 199 success / 42 fail / 0 unlabelled. This matches the registry on all 241 roots (0 differences).
- **Keys.** Those plans are keyed R11P|root|seq|bounds (the plan's own DP partition). 204 of the 222 REPAIR keys are absent from the R12-era ledgers (R12 hosts + R11 baseline ledgers), because they were never re-verified in R12.
- **R13's 185.** R13's diagnostic (`kgt3/r13/final/DIAG_TEST_SHORT.md`) relabels the same old plans from its normalised ledger table and finds 185 success / 41 fail / 15 unlabelled. With no label conflicts this is exactly consistent: 199 = 185 + 14, so the 15 unlabelled plans are 14 R11 successes and 1 R11 failure. The count gap is therefore a missing-label (label-source coverage) effect, not a contract change: same R11_EXT_12 contract, own chunk bounds, no 0↔1 conflict on any plan labelled in both.
- **Not yet identified.** The 15 root ids can only be named from R13's per-root old labels, which `DIAG_TEST_SHORT_adapt_batched_vs_unbatched.json` does not store (it keeps discordant rows only). They need an export from the R13 agent.
- **Historical only.** The 82.6 % previously quoted is the R11 unbatched run (Blackwell, R11 timing). The final table uses the batched R13 evaluation (FINAL_c_e), and the old value stays a historical diagnostic.
