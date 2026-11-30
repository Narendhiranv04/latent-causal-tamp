# R12 NOR implementation gates (DEV roots only; witnesses used only as positive controls, never by the planner)

Code: `code/` (sha256 in `CODE_SHA256.txt`). Physical runs on gvlab2 (`~/naren_workspace/r12/nor`), physics = analytical layer
(`wt/`: R11 `wt_fix`, i.e. DISCO stage-2 RepairEnv 3D with the D1 length-cap lift, R11_KMAX = 12), env3d python + torch site appended.

| Gate | Test | Result |
|---|---|---|
| R (regression) | `tests/test_nor_r12.py` (9 tests, no physics): H default 12 / NOR_H=3 parity flag; legality accepts 6-move prefixes, rejects target / goal / originally occupied / moved-twice; open-loop diagnostic rolls past 3 (8 moves on an 8-object scene); closed loop: NOOP at root, REPAIR of length 5, NO_PLAN retry order (3 regions then next object), execution failure stops, loop limit, budget exhaustion -> ABSTAIN; no oracle fields read | **PASS** (9/9) |
| P (parity) | `samples.py` at NOR_H = 3 vs the R11 `full_3d.npz` tensors | **PASS**: identical arrays (all keys); at NOR_H = 12 the label rollout adds 1,978 states (18,047 vs 16,069) |
| G1 witness positive control | `closed.py --script` with the 10 DEV witness roots K1-K5 (`r11/baseline_audit/diag_sel.json`), goal test before each step | 9/10 GOAL_REACHED, returned lengths 1,1,2,2,3,3,4,5 and 3 (a K4 root whose goal test already succeeds after 3 witness moves: reference length is not minimal); 1 K5 root: step-2 plan exceeds the common 45-s per-call CPU cap (UNKNOWN, nothing executed) -> NO_EXECUTABLE_RELOCATION; with the cap raised to 600 s (gate only) it executes 5 moves and reaches the goal (128 CPU-s). The cap is the shared analytical-layer setting (not a defect); its effect on long roots is a disclosed budget limitation |
| G1b verifier | sealed G1 predictions -> unchanged R11_EXT_12 `phys_ext.py` (X_CHUNKED bounds [L], connector, endpoint Y, replay) | 2/10 jobs verified X = Y = replay = 1 before the thermal stop; remaining jobs pending (resumable) |
| G2 invalid actions | scripted: move the target, move to the goal cell, move to an originally occupied cell, move an object twice | **PASS**: all ILLEGAL, rejected by the contract before physics (0 transition calls for them), decision ABSTAIN |
| G3 variable-length emission | learned models on DEV roots | pending (needs trained models) |
| G4 conversion | prediction count = input rows, ids / cells consistent, `vjobs.py` dedup | pending |
| G5 overfit + gradients | 64-sample debugging set, Adam 1e-3, 600 steps, dropout off (Blackwell GPU) | **PASS**: OSNet MSE 0.0398 -> 1.9e-6, RPNet 0.931 -> 2.3e-4; every parameter has a non-zero gradient except OSNet `head.2.bias` (adds the same constant to every object score before the softmax: mathematically gradient-free, not a defect) |
| G6 no oracle | `closed.py` reads public rows only (`contract.public_row`); raw records scrubbed by `envs.load_root`; witness only in `--script` gate mode | **PASS** (code review + regression test) |
| G7 terminal semantics | NOOP on goal-feasible roots, failure on infeasible ones | pending (DEV K0 / NONE roots) |
| L label parity | `labels.py` (RealPhys.ref_paths) on Blackwell vs gvlab2 for 2 VAL roots | **PASS**: identical reference paths |
