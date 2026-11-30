# R12 DISCO implementation gates

Code: `disco_grid/` (R11 varH copy + R12 edits), `r12_common.py`, `r12_trees.py`, `r12_fit.py`, `r12_closed_loop.py`.
Runtime representation (all R12 DISCO runs): `DISCO_H=12`, `DISCO_STOP=none`, `DISCO_HFEAT=none` (defaults in `disco_grid/data.py`;
every distilled checkpoint stores `r12={horizon_feature, stop_mode, H_MAX}` and `r12_common.load_proposal` refuses a mismatch).

## R12 edits (each covered by a regression test in `tests/test_r12_disco.py`)

| Site | R11 | R12 |
|---|---|---|
| `data.py` H_MAX | env `DISCO_H`, default 3 | default 12 (legal actions `data.py:188`, sequence check `data.py:215`) |
| `env.py:1012`, `evaluate.py:95/158/299/376`, `distill.py:110` | already H_MAX (R11 Exp A) | unchanged (H_MAX = 12) |
| `mcts.py:742` cohort runner `max_depth=3` | 3 | `D.H_MAX`; R12 driver passes `max_depth=D.H_MAX` |
| `policy.py:198,286` horizon slot | `min(rem,3)/3` (Exp A/B) | `D.horizon_feature()` -> 0.0 (native DISCO has no horizon input) |
| `policy.py:1053,1133` (P0 helpers) | `remaining_steps=3` | `D.H_MAX` (P0 mode does not read the slot) |
| `env.py:250,1015`, `evaluate.py:98` `can_stop` | True | False when `DISCO_STOP=none` |
| `policy.py` STOP eligibility | `obs.can_stop` | also requires `DISCO_STOP != none` (covers stored R11 observations) |
| `distill.py:117` STOP value / policy rows | always | only when `DISCO_STOP != none` |
| `mcts.py:250,267` goal-child prior | Q(STOP) | progress reward (no learned STOP value) |
| checkpoints | — | `r12` representation metadata |

The MCTS goal-test mechanics are unchanged: every visited vertex is goal-tested once with `env.terminal_query` (connector + target Y)
and a success is absorbing (= DISCO's G(s)=1 terminal). Only the learned STOP token / Q(STOP) supervision was removed.

## G0 unit / regression tests (gvlab, no physics) — PASS

`gates/unit_*.log` on two R11 Exp B trees (K4 `3ds66-k45-b2c2-148`, K5 `3ds66-r11x-w0003-s000-r8bk4j1-k5j3`): all checks pass.
- legal actions available at depth 4 (and 5 where >= 6 movable objects), none at H_max; length-5 sequences valid, length-13 rejected;
  object-twice / target / goal-cell / occupied-destination rejected;
- horizon slot = 0 for remaining 12, 8, 3, 1 in both feature builders; STOP never eligible;
- distillation from a tree: 0 STOP rows, policy rows = every feasible expanded edge (28/28);
- gradients reach every used parameter after one update (the task branch's output layer is zero-initialised by design). Unused by
  design in STOP-free mode: `stop_head`, `obj_att_q/k/v` (they feed only the STOP head); `obj_head.4.bias` is softmax
  shift-invariant (zero gradient by construction);
- tiny-set overfit: policy CE reaches the empirical conditional-entropy floor (+0.1), value MSE < 0.01.

## G1-G3 physical gates (gvlab2, R11 DEV diag roots K1-K5, two per K) — PASS

`tests/gates_phys.py` + `tests/gates.sh`; results `gates/G1_G3.json`, `gates/G1_verify_summary.jsonl`.
- G1: each reference witness (positive control only; never given to a planner) executes through the R12 env with carried state,
  every step EXECUTED (including the 4th and 5th relocation), terminal goal test z = 1, prediction line emitted with the full length
  (1,1,2,2,3,3,4,4,5,5). The 10 lines verified by the unchanged R11_EXT_12 evaluator (`phys_ext.py`, X_CHUNKED bounds [L], connector,
  endpoint Y, replay): X = Y = REPLAY = 1 for 10/10.
- G2: target moved, goal cell, occupied destination, object moved twice -> `INELIGIBLE`, nothing executed (10/10 roots).
- G3: after every executed step the object is at its destination cell and marked moved; initial goal test z = 0 on every root.

## G4 closed-loop mechanics smoke — PENDING (needs a free gvlab2 lane)
`tests/smoke_cl.sh`: K3-K5 DEV roots, R12 closed loop, stand-in R11 frozen model; checks emission > 3, goal test each step, retry
rule, budget accounting, verifier conversion.
