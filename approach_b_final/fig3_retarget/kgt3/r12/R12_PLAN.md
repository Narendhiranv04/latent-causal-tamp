# R12 plan: faithful baseline reconstruction, complete retraining, final evaluation

Directive: `R12_DIRECTIVE.md` (verbatim, this directory). Branch `naren/r12-faithful-baselines` from `naren/r11-adaptive-termination`
@ ec11c86288 plus the audit-branch code (`r11/BASELINE_AUDIT_REPORT.md`, `r11/baseline_audit/`, copied unchanged from
`naren/r11-baseline-audit` @ ac49437298). R10/R11 artefacts, LEGOLAS checkpoints and the frozen stopping model are never modified.
Status file (overwritten during the campaign): `/home/naren/kgt3_runs/r12/STATUS.md`. Resource ledger: `R12_RESOURCE_LEDGER.jsonl`.
Host workspaces (new, collision-free): gvlab2 `~/naren_workspace/r12`, Blackwell `~/r12`, gvlab `/home/nav/r12`, laptop
`/home/naren/kgt3_runs/r12`.

## 0. What R11 left open (evidence, see `R12_FIDELITY_AUDIT.md`)

| Item | R11 state | R12 action |
|---|---|---|
| REAP Exp B | 3 h warm-started fine-tune from the 12h model, 8/117 vs control 28/117; "policy weights unchanged" | Audit shows the unchanged `policy_gnn`/`policy_readout` are **native REAP behaviour, not a defect** (official `worker.py:507-512` optimises only `q_gnn`, `q_readout`, `q_pooling`; `policy_gnn` is never used in a forward pass; the aux-CE trains the `q_gnn` trunk through a frozen readout). The real defect is the schedule: 3 h fine-tune vs the ~12 h native from-scratch schedule. R12 retrains **from scratch** with the full native schedule for both arms. |
| DISCO-Grid | open-loop predicted edits (primary), learned STOP, horizon feature `remaining/3` (saturated in Exp A/B), succ-only distillation (Exp B), one collection round, MCTS depth 3/6 | Native DISCO: closed-loop best-of-B (policy samples ranked by Q), no horizon feature, no STOP (episode ends at goal / horizon / no feasible action), all-feasible-edge distillation, 2 rounds. All restored (§3). |
| NOR-Grid | open-loop hypothetical edits, learned STOP head (our adapter), depth 3 | Native NOR: closed-loop greedy OSNet/RPNet with a reachability (goal) check before every step, relocation-path check, loop limit; learned-STOP open-loop kept as separately named diagnostic `NOR-OL-STOP`. |
| Analytical | D1 fixed for the 117 long roots only; short 370 = R10 cap-3 runs | Rerun all three at H_max = 12 on short + long + new cohort with the fixed layer; 300 CPU-s reference point plus anytime cuts. |
| Data | 79 Exp B roots (40 new + 39 inventory) + 41 excluded by the R11 cutoff | New frozen R12 inclusion rule; reuse all 120; generate more to ~100 K4 + ~100 K5 TRAIN, ~60 VAL, 40-60 sealed TEST. |

## 1. Common contract (R12.1)

- H_max = 12 for every method on every scene (upper bound, never a requested length). No method receives K, reference length,
  blocker identities, witnesses or labels.
- Shared monotone grammar retained (each movable non-target object moves at most once, to an originally-empty legal cell, never the
  goal cell). This is a restricted-grid adaptation for every baseline and is disclosed per method.
- One physical layer for all closed-loop / search methods: DISCO stage-2 `RepairEnv` 3D with the length cap lifted to H_max
  (generalised `fixed/envs.py`). Transitions are functional (a failed transition returns no successor and leaves the prior state
  intact).
- Goal test used by every method that natively checks its goal during planning (E-M4M Done(v), DISCO G(s), NOR reachability,
  MS-MCTS/MO-SeGMan terminal) = the existing terminal query (free-gripper connector to q_ref, then target Y). Its calls count toward
  that method's planning cost.
- Retry rule for closed-loop learned methods (DISCO, NOR): a relocation whose motion planning fails (`NO_PLAN_FOUND`, nothing was
  executed) is discarded and the next-ranked candidate is tried (the analogue of DISCO's "infeasible motion plans are discarded" and
  NOR's "if the path exists, perform"). An execution failure (`GRASP_FAILED`, `EXECUTION_NOT_VERIFIED`) ends the episode as failure
  (the world was disturbed). Disclosed as our interpretation where the paper is silent.
- Planning budget for closed-loop learned methods: 300 CPU-s administrative cap (same reference operating point as analytical);
  anytime success recorded at 30/60/120/300 CPU-s.
- Final verification: unchanged R11_EXT_12 evaluator (`phys_ext.py`, X_CHUNKED bounds [L], final connector, endpoint Y, replay) on
  sealed predictions, gvlab2 only. Baselines return continuous carried-state plans; X_CHUNKED with bounds [L] executes them as one
  chunk (no interim resets), LEGOLAS plans keep their own chunk boundaries. Same success definition for all.

## 2. Phases and gates

| Phase | Content | Gate / artefact |
|---|---|---|
| R12.0 | Source audit of the six methods (papers + official repos, `sources/ORIGINAL_SOURCES.md`), mapping, A-D classes | `R12_FIDELITY_AUDIT.md` (committed with this plan) |
| R12.1 | H_max audit of every location; parameterised code (`r12/code/`), regression tests | horizon trace in `R12_IMPLEMENTATION_GATES.md` |
| gates | DEV K1-K5(+) roots: env accepts > 3, variable-length emission, depth-4/5 actions, witness positive controls through adapter + verifier, invalid actions rejected, conversion count, id/cell/world consistency, no oracle inputs; learned: overfit tiny set + gradient presence | `R12_IMPLEMENTATION_GATES.md`, `r12/tests/` |
| R12.2 | Corpus: reuse 120 roots, generate new families, freeze inclusion + split rule before collecting labels | `R12_DATASET_MANIFEST.json`, disjointness report |
| R12.3A | REAP Arm A (K<=3) and Arm B (+K4/K5) from scratch, native schedule, seeds 0-2 | parameter hashes per checkpoint, curves |
| R12.3B | DISCO P0 -> R1 trees -> P1/Q1 -> R2 trees -> P2/Q2, both arms, distillation seeds 0-2 | coverage stats, losses |
| R12.3C | NOR labels (rollout depth H_max) + OSNet/RPNet both arms seeds 0-2; NOR-OL-STOP diagnostic | label stats, accuracies |
| R12.3D | Analytical audit + rerun H_max 12 | per-root records |
| R12.4 | DEV validation on gvlab2 (short VAL + long VAL), checkpoint freeze | `R12_TRAINING_REPORT.md`, `R12_FREEZE.json` |
| R12.5 | Final eval on gvlab2: short 370, long 99 + 18, new sealed cohort; LEGOLAS GA-MCTS + ADAPT on the new cohort | sealed predictions, per-scene records |
| R12.6 | Tables + stats | `R12_FINAL_REPORT.md`, `R12_MANUSCRIPT_TABLES.tex`, figures |

## 3. Method plans

**REAP (highest priority).** Official code `elicited-preconditions/reap` @ d2ba23d with the teammate's shelf66 checker patch
(`reap_yadu.patch`; only checker/domain/eval-protocol files differ), own copy (never `learned_reap`). Native schedule = the historical
12h model's: `configs/confined.yaml`, 12 workers, `--search_batching 64 --worker_time_limit_s 60`, lib checker, walltime 12 h in
resumable segments (checkpoint = the run's saved weights + optimizer-free warm start, as the historical lineage did). Native confined-
shelf checkpoint rule = final weights (REAP App. B.3); R12 additionally snapshots weights every 2 h (sha256 of every module, L2 diff
per module vs previous snapshot) and evaluates snapshots on the independent VAL set (short VAL + long VAL, gvlab2) to judge
convergence; training is extended in 6 h segments while VAL improves by >= 2 solved problems between consecutive snapshots. The
selected checkpoint is the final one of the completed schedule (no selection on any benchmark).
- Arm A: K<=3 corpus (1,478 train problems of `trainv4_all_solvable`, 306 val), from scratch, seeds 0, 1, 2.
- Arm B: same + the R12 K4/K5 TRAIN corpus (PDDL via `r10/reap/prep.py write_problem`), from scratch, seeds 0, 1, 2.
- Historical controls kept: original 12h model (29/117), R11 Exp B (8/117, appendix).
- If 6 runs x 12 h cannot be completed, priority: Arm B s0, Arm A s0, Arm B s1, Arm A s1, then s2; report exactly what completed.

**DISCO.** Restore native mechanisms: closed-loop best-of-B (B = 32 policy samples, execute argmax Q, re-observe), goal test before
every action (= terminal query), no STOP token in the primary, no horizon / remaining-steps feature (schema `o0_noH`: the feature
slot is held at 0 in training and inference), all-feasible-edge policy distillation, visited-leaf success-fraction value targets with
log-evidence weights, PW-MCTS k 2 / alpha .3 / C 1.5, round-1 prior = progress reward, round-2 prior = Q1, max depth = H_max (DISCO
uses the number of objects; both exceed every reference length). 2 rounds, retrained from P0 with the corrected representation.
- Arm A: the 86 historical K<=3 TRAIN roots. Arm B: 86 + R12 K4/K5 TRAIN. R1 trees on the 86 roots are shared by both arms
  (same P0 prior). Distillation seeds 0-2 on the same trees (disclosed: collection with the seed-0 prior).
- Collection budget per tree raised for long roots until the positive-path yield is meaningful (pilot first, frozen before R2).
- Diagnostics kept and separately named: `DISCO-OL` (R11 open-loop predicted edits), learned-STOP variant.

**NOR.** Primary `NOR` = closed-loop native retrieval: goal test before each step; OSNet argmax object; RPNet argmin legal cell;
relocation executed physically (path check = transition planning; on `NO_PLAN_FOUND` try the next region, then the next object);
loop limit H_max (paper: 5; disclosed). Labels as the paper (collision-ignorant reference-path blocking counts -> OSNet; max cost for
illegal / path-blocking cells, else distance to the object's location -> RPNet), rollout states to depth H_max, both arms, seeds 0-2.
`NOR-OL-STOP` (R11 learned-STOP open-loop) retained as a diagnostic only, labels as the frozen R11 rule (decided endpoint Y only).

**Analytical.** E-M4M, MO-SeGMan, MS-MCTS unchanged except the H_max = 12 layer; 300 CPU-s reference point; one run per root at the
reference budget, anytime cuts from the same run. No trained columns.

## 4. Data (R12.2)

Inclusion rule (frozen before any label collection, recorded in `R12_DATASET_MANIFEST.json`): a root is eligible for R12 TRAIN/VAL
iff it is a physically verified K4/K5 derivation child (witness X = Y = replay = 1, label WITNESS_LEN_K_MIN_UNKNOWN) or inventory root
of the R11 Exp B set, from a parent family absent from BENCH_COMP-99, fresh-118, TEST_SHORT-370, the BENCH_SHORT union and every R12
sealed TEST family. TRAIN/VAL split by sha256(parent family) (VAL ~= 60 roots, K4/K5 balanced where possible), fixed before labels.
The sealed R12 TEST cohort uses a new slot namespace generated after the split freeze, family-disjoint from everything; its rows are
sealed (sha256) and not read by any method until R12.5.

## 5. Resources (initial allocation; measured before launch, revised in STATUS.md)

| Host | Threads / GPU | R12 allocation |
|---|---|---|
| gvlab2 | 48 / RTX 5090 32 GB; /home 31 GB free (rule: keep >= 20 GB) | until R12.4: one REAP run (12 workers + trainer + validator), analytical short rerun (<= 16); afterwards dev validation + final eval (<= 32 workers, >= 8 threads free) |
| Blackwell | 24 / RTX PRO 5000 48 GB; 49 GB free | one REAP run (12 workers + GPU trainer), DISCO collection (<= 6), NOR GPU training |
| gvlab | 24 / 2x RTX 4090; /home 36 GB free | root generation + derivation (<= 14), DISCO collection (<= 6), REAP run when GPU free |
| laptop | 32 (<= 12 workers, temps watched) | NOR labels / training, DISCO distillation, analysis |
| girish | unreachable at start (no route to 10.2.226.95) | — |

No arbitrary deadline. Incomplete training is never reported as complete.
