# Frozen protocol: corrected baseline reruns (R11 baseline audit)

Frozen 2026-11-29 ~22:45 IST, before any corrected-run outcome exists. Originals are kept untouched; everything new is under
gvlab2 `naren_workspace/r11/bl_audit/` (namespaces `rerun/` and `expA/`).

## Defect D1 (analytical): effective cap 3 despite R11_KMAX=12
`disco_grid/data.py:214` (`len(seq) > 3 -> "length_gt_3"`) is called by `RepairEnv` 3D `transition` (`disco_grid/env.py:737`) on every
step of E-M4M / MO-SeGMan / MS-MCTS, so a 4th relocation always returned PHYSICALLY_FAILED/INELIGIBLE.
Fix = `fixed/envs.py` `_lift_disco_length_cap` (adapter-local; drops only `length_gt_3` when `len(seq) <= contract.K_MAX`; all other
DISCO grammar rules kept; DISCO worktree not edited). No other change. Verified on dev (stage-1 / pilot roots only, never TEST or fresh):
K4 witnesses rejected at step 4 by the original layer, executed + terminal z = 1 + returned length 4 by the fixed layer.

## Analytical rerun (user-approved)
- Methods E-M4M, MO-SeGMan, MS-MCTS; `--config paper --seeds 0 --budget 300` (CPU-s), `R11_KMAX=12`. Same code, same settings as
  `baselines/run_comp.sh`, with `ANALYTICAL_WORKTREES=bl_audit/wt_fix` (only envs.py differs) and the instrumentation-only runner
  `diag_run.py` (adds depth counters to stats; no planner logic change).
- Roots: the 99 BENCH_COMP_3D roots (`baselines/input/public_comp.jsonl`, sanitized raw paths as the original) + the 18 fresh long roots
  (fresh public ids with generator tag r11g / r11h; public rows + sanitized raw only). These are the only roots where the original runs
  used the broken cap-12 variant on reference length >= 4. (The 370 short MIXED roots are the sealed R10 cap-3 runs: unchanged, reported as
  such.)
- 21 parts on gvlab2 CPUs 22-28,30-43, nice 10 (>= 8 threads free; thermal guard untouched). Seal (sha256) predictions before verification.
- Verification: unchanged `phys_ext.py` R11_EXT_12 (X_CHUNKED, bounds [L], final connector + endpoint Y + replay), exactly as `bjobs.py`.
- No tuning, no reruns of individual roots, no selection on outcomes.

## Experiment A (learned, OOD horizon, no retraining)
- Frozen checkpoints: DISCO `frozen_models/3d_R1_ALL_succonly_s{0,1,2}` (policy_value, B=12, STAGE2_RULE), NOR `models/nor/3d/full_s0`
  (variant full, TAU from calibration.json). REAP: existing native variable-length predictions (comp + fresh).
- Inference code `learned_varH/` = copies with H made a parameter (`DISCO_H`, `NOR_H`; default 3 reproduces the originals: parity 99/99
  identical decisions and moves for disco s0/s1/s2 and nor on BENCH_COMP at H=3). H = 12 for the evaluation.
  - DISCO: `data.py:187` depth cutoff and `data.py:214` length check use H; observation `remaining_steps = H - depth`
    (`env.py:1012`, `evaluate.py:95`); `evaluate.py:158` depth = H - remaining_steps (exact); open-loop loop `range(H)` (`evaluate.py:299,376`).
    Horizon feature (`policy.py:198,286`): `min(remaining_steps, 3)/3` = remaining budget saturated at the training maximum, so every
    value fed to the network lies in the training support {0, 1/3, 2/3, 1}; identical to the original for H = 3. Disclosed: from depth
    1 on the network sees "3 or more steps left" (= 1) instead of the training-time 2/3, 1/3; depth itself remains visible through the
    moved-object mask. Training-time MCTS `max_depth=3` (`mcts.py:742`) is not used at inference (simulation-free deployment).
  - NOR: rollout `range(H + 1)` / stop at depth H (`policy.py:57,62`); the STOP head is evaluated at every depth and the first depth with
    p >= TAU is committed (unchanged rule). NOR features have no horizon input.
- Roots: same 99 + 18 fresh long; verification as above.
