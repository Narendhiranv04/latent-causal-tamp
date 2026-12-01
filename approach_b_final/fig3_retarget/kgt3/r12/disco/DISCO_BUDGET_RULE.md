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

## 06:00 decision (2026-12-01T00:14:11Z, 05:4x IST; written before any R2B outcome)
Measured: R1 short 86/86, long R1 96/156 (manifest TRAIN L>=4 = 156), R2A 42/86. chain_B stalled 3.5 h waiting for a SPLIT_FROZEN marker
file that DATA never wrote on gvlab (manifest present) -> the 8-15 lanes were idle 20:31Z-00:15Z (our defect, disclosed).
Projection for full schedule: long R1 17 + R2A 9 + R2B 62 lane-h on 12 lanes = ~7.3 h -> ~13:00 IST > 11:00 -> fallback applies.
Arm-B R2 = all 86 short roots + the first 45 long TRAIN roots in sha256(root_id) order (45/156 = 28.8 %); long R1 is completed for all 156.

## Final-directive restoration (2026-12-01T01:17Z, 06:47 IST; R12_FINAL_DIRECTIVE.md §2/§9: no arbitrary cutoffs, complete the intended schedule)
- The 06:00 fallback above (Arm-B R2 = 86 short + first 45 long) was purely deadline-driven -> REVERTED. chain_B2.sh (pgid 3802580) killed
  while still waiting for R1 (no R2B tree had been started); replaced by hosts/chain_B3.sh. Arm-B R2 = all 242 Arm-B roots (86 short + 156
  long), as in the pre-deadline chain_gvlab_B.sh. B_P2 fits R1 + R2B on all 242 roots.
- Defect fixed (pre-deadline chain_gvlab_B.sh and chain_B2.sh ran R2B on short roots with 96 iterations): R2B short roots use this rule's
  short budget (24 iterations / 32 calls; 10/86 R1 short trees were iteration-bound, so the cap matters), long roots 96 / 32.
- A lanes (17-19) join the shared R2B claim queue after A_P2 (hosts/join_A_to_R2B.sh); tree seeds use only the tag prefix "R2B".
- Kept: C_long = 32 (Amendment 1). The rule was outcome-blind and its trees are valid DISCO search experience; restoring the {64,96,128}
  P0-pilot rule would mean rerunning the pilot and all 156 long R1 trees (+~10-20 h on 12 lanes). Disclosed as a deviation from the
  original pre-stated rule; flagged to MAIN for an explicit decision.
- Round 3: unchanged rule (seed-0 P2 vs P1 long-VAL DEV success >= +5 pp); "compute allows" is now always true. Dev validation: hosts/devlane.sh
  (closed loop, seed 0, 103 VAL roots, gvlab; VAL-only selection is not benchmark evaluation, §7).
