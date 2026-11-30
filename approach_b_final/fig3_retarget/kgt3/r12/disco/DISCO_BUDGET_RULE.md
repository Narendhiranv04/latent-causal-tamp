# R12 DISCO collection budget rule (pre-stated 2026-11-30T13:56:33Z, BEFORE any pilot outcome)

- Short roots (the 86 historical K<=3 TRAIN roots): historical E16 per-tree budget, 24 MCTS iterations, 32 sim calls (transition +
  goal-test calls), B = 2 per expansion, max depth 12. Same in R1 and R2.
- Long roots (R12 K4/K5 TRAIN): C_long = the smallest c in {64, 96, 128} such that, among the pilot trees that find a verified
  solution within 128 calls, >= 80 % found their FIRST verified solution at <= c calls; if no pilot tree finds a solution within 128
  calls, C_long = 128. Iterations 96 (non-binding cap). Same C_long in R1 and R2.
- Pilot: 5 R11 Exp B / inventory roots that are R12-TRAIN-eligible (EXISTING_AUDIT provenance OK, no exclusion hits; 3 L4 + 2 L5,
  distinct families), P0 prior (R1 conditions), 128 calls, 96 iterations, gvlab. The budget is therefore set on R11 TRAIN-eligible
  roots only (never VAL / TEST / benchmark roots). Pilot trees are not used for distillation (R1 regenerates those roots under C_long).
- Rounds: 2 (DISCO paper). A third round for an arm is run only if its seed-0 P2/Q2 model's DEV success on the R12 long VAL set
  exceeds its P1/Q1 model's by >= 5 percentage points AND compute allows; otherwise stop at 2.

## Amendment 1 (2026-11-30T14:26:45Z, deadline amendment R12_AMENDMENT_1_deadline.md; written BEFORE computing any pilot statistic)
The separate 5-root pilot (~5.3 CPU-h of lanes) is cancelled to fit the training cutoff (2026-12-01 10:00 IST). Pilot evidence instead =
the existing R11 Exp B DISCO trees on R12-TRAIN-eligible roots (gvlab /home/nav/r11x/expB/trees: depth-6, 64-call cap, R11 R1-s0 distilled
prior), no new physics. C_long = the smallest c in {32, 48, 64} such that >= 80 % of the trees that found a verified solution within 64
calls found their first one at <= c calls; if none found one, 64. Limitation (disclosed): the evidence uses a distilled R11 prior,
not P0, and a 64-call ceiling (solutions needing > 64 calls are not observable). Root sub-sampling for long roots, if compute forces
it, is by sha256(root_id) order within K (deterministic, outcome-blind) and is disclosed with the exact fraction.

## Amendment 2 (2026-11-30T14:31:22Z, main-session decision)
DISCO training cutoff 2026-12-01 11:00 IST (freeze 11:30). At 06:00 IST the remaining collection is projected from measured throughput;
the outcome-blind sha256-ordered subsample of long roots for Arm-B R2 is applied ONLY if that projection exceeds 11:00 IST. gvlab CPUs
20-23 may be used if furqan's job has ended and >= 4 CPUs stay free.

## Disclosure (2026-11-30T14:39:16Z)
Main session: 7 roots are 3D snapshot-split VAL roots used for selection/dev-val (lapNt-w0000-s019, srvNt-w0003-s021, srvNt-w0005-s004,
srvNt-w0011-s022, srvNt-w0014-s017, D3H_GVLAB4_a64ab8b1d4, D3H_GVLAB_92e6ce4c04). They are excluded from all DISCO collection and
distillation (moved to gvlab long_roots_quarantine/; no R1 tree had been started for them). Three of them (srvNt-w0005-s004,
srvNt-w0014-s017, D3H_GVLAB_92e6ce4c04) were among the 26 historical R11 trees used as budget evidence; recomputing without them
(23 trees, first-solution calls 7,10,13,13,13,24,31,48) gives the same C_long = 32 (PILOT_RESULT.json recheck). D3H_GVLAB_92e6ce4c04 was
also one of the 10 DEV witness positive controls in the implementation gates (env/verifier only; never training data).
