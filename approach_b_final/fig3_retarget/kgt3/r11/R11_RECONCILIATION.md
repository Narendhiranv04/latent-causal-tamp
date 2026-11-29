# R11 reconciliations (Amendment 2 item 4 / Amendment 3 item 7)

## 1. The 7-relocation success: genuine

- **Scene:** VAL root `3ds66-srvNt-w0014-s017` (8 objects; K_legacy NONE: no repair within the short ≤3 contract). It is in the STOP_DEV template bucket. The canonical root file was recovered with a hash check.
- **Planner and arm:** REC-PERM (Stage 1, corrected search, R10 frozen models, H_max 12). Same incumbent from t10 to final.
- **Sequence** (ordered, chunk partition [1, 1, 1, 1, 3], q_ref connectors after moves 1, 2, 3, 4, 7):
  o06→(4,0), o03→(3,0), o05→(2,0), o01→(2,1), o04→(5,5), o00→(4,5), o02→(1,0).
- **Teacher record:** R11_EXT_12 contract, the unchanged SHELF66V3 per-action planner.
  - X = 1: all 7 moves are verified and all 5 connectors ok.
  - Endpoint Y = 1: t0 placed at goal (4,1), witness `a5b9532d…`.
  - Continuous replay = 1: every move and connector replays with no discontinuity.
- **Independent re-verification** with a fresh store (`s1/recheck7_phys.jsonl`): X = 1, Y = 1, replay = 1.
- **Verdict:** a genuine physically verified 7-relocation repair. The Stage-1 report sentence "no 7+ success demonstrated" was wrong. It only considered the greedy constructive test.
- **Not claimed:** minimality. Some moves may be unnecessary.
- The STOPSTATS count "1/21" (now 1/25 after the post-seal pilot additions) is correct.

## 2. 124 vs 123

- The pilot GA-MCTS / REC-A1 final plan on `3ds66-srvNt-w0009-s012` had 7 relocations. It was sealed under the old contract as `UNVERIFIABLE_CONTRACT_GT6`.
- It therefore counted as a corrective root (124) but had no outcome in the continuation tables (123).
- **Resolution:** the post-seal R11_EXT_12 verification of those exact plans (ext validation, phys_ext.jsonl: failures at relocation 0–5) is now joined by exact key in `stopstats.py`.
- All continuation tables now sum to 124 at t ≥ 5 s. Earlier checkpoints have fewer roots because some roots have no incumbent yet.
- Final file: `reports/stage1/STOPSTATS_s1_final.json`, which uses all 1,480 Stage-1 local jobs (Stage 1 + pilot: 742 Y0 tasks, 1,256 groups).
