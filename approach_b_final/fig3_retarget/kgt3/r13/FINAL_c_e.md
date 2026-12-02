# R13 FINAL: panel (c) Ours and panel (e), batched 340-scene evaluation

Provenance: **run**: ~/r13/final/run (sealed: PLANS 0b1a776c..., CHECKPOINTS 1ed493a9...); **harness**: R11 pilot.py via r13/plan_r13.py, R13_BSCORE=1; **scoring**: batched X scoring (bscore; equivalence 2.5e-6); **models**: R10 freeze X d601b07d / cVAE 4ea33f79 / base d9f482ef (sha-asserted); **policy**: R11_POLICY_FREEZE e67f4275 (G-CAL, tau .8, checkpoints 1..180 s); **config**: H_max 12, m_exact 8, pwfix, K<=3 floor, 300 s, seed 0; **host**: Blackwell RTX PRO 5000; **concurrency**: 4 planners on 1 GPU, CPUs 20-23 pinned, no other GPU process (monitor.log); **cpu_overlap**: panel (g) verifier used CPUs 20-23 15:35:41-15:36:36 IST: 35 roots (window +-60 s) quarantined and replanned 19:54-20:05 IST on the same 4 lanes; the rerun's CPU-load monitor stopped logging after its first 30 s (load record incomplete; GPU procs 4 at start); **verification**: R11_EXT_12 via R12 inbox pred_extra/r13_final (253 new jobs; rest exact-key reused); **cohort**: TEST_SHORT corrective 241 + BENCH_COMP 99; **old_results**: R11 A3 / R12 unbatched results are historical diagnostics only, not mixed

| Arm | Cohort | Verified success / n (unverified) | SR % (conservative) | Planning wall mean / median, s | Returned plan found, median s | Energy evals (sum) | Termination |
|---|---|---|---|---|---|---|---|
| GA-MCTS-ADAPT | TEST_SHORT_241 | 175/241 (20) | 72.6 | 8.48 / 1.0 | 0.19 | 130966 | {'EXHAUSTED': 148, 'ADAPTIVE_STOP(p>=tau)': 90, 'DEADLINE': 2, 'OTHER:CapReached:x_unique': 1} |
| GA-MCTS-ADAPT | BENCH_COMP_99 | 68/99 (1) | 68.7 | 86.14 / 15.4 | 2.48 | 366163 | {'ADAPTIVE_STOP(p>=tau)': 46, 'EXHAUSTED': 35, 'DEADLINE': 17, 'OTHER:CapReached:x_unique': 1} |
| GA-MCTS-ADAPT | ALL_340 | 243/340 (21) | 71.5 | 31.1 / 1.03 | 0.47 | 497129 | {'EXHAUSTED': 183, 'ADAPTIVE_STOP(p>=tau)': 136, 'DEADLINE': 19, 'OTHER:CapReached:x_unique': 2} |
| GA-MCTS | TEST_SHORT_241 | 172/241 (20) | 71.4 | 26.78 / 1.61 | 0.22 | 327202 | {'EXHAUSTED': 229, 'DEADLINE': 12} |
| GA-MCTS | BENCH_COMP_99 | 69/99 (1) | 69.7 | 106.54 / 21.8 | 5.02 | 440235 | {'EXHAUSTED': 77, 'DEADLINE': 21, 'OTHER:CapReached:x_unique': 1} |
| GA-MCTS | ALL_340 | 241/340 (21) | 70.9 | 50.01 / 2.48 | 0.6 | 767437 | {'EXHAUSTED': 306, 'DEADLINE': 33, 'OTHER:CapReached:x_unique': 1} |
| REC-PERM | TEST_SHORT_241 | 57/241 (164) | 23.7 | 1.97 / 1.29 | 1.33 | 0 | {'REC_COMPLETE': 241} |
| REC-PERM | BENCH_COMP_99 | 60/99 (0) | 60.6 | 6.55 / 5.12 | 5.06 | 0 | {'REC_COMPLETE': 99} |
| REC-PERM | ALL_340 | 117/340 (164) | 34.4 | 3.3 / 1.85 | 1.83 | 0 | {'REC_COMPLETE': 340} |

By K:

| Arm | K | success / n (unverified) | wall mean / median s |
|---|---|---|---|
| GA-MCTS-ADAPT | K1 | 31/53 (4) | 0.82 / 0.2 |
| GA-MCTS-ADAPT | K2 | 70/86 (6) | 0.75 / 0.31 |
| GA-MCTS-ADAPT | K3 | 74/102 (10) | 18.99 / 1.03 |
| GA-MCTS-ADAPT | L4 | 50/68 (0) | 72.66 / 3.53 |
| GA-MCTS-ADAPT | L5 | 18/31 (1) | 115.71 / 110.14 |
| GA-MCTS | K1 | 31/53 (4) | 4.82 / 0.21 |
| GA-MCTS | K2 | 69/86 (6) | 23.51 / 0.32 |
| GA-MCTS | K3 | 72/102 (10) | 40.96 / 2.55 |
| GA-MCTS | L4 | 50/68 (0) | 97.49 / 19.86 |
| GA-MCTS | L5 | 19/31 (1) | 126.39 / 123.02 |
| REC-PERM | K1 | 14/53 (23) | 0.72 / 0.33 |
| REC-PERM | K2 | 25/86 (57) | 1.75 / 0.44 |
| REC-PERM | K3 | 18/102 (84) | 2.81 / 1.85 |
| REC-PERM | L4 | 50/68 (0) | 5.9 / 4.37 |
| REC-PERM | L5 | 10/31 (0) | 7.99 / 6.21 |

Adaptive S1 threshold attainment and early stops (an estimated-reliability criterion, not a feasibility guarantee):

- TEST_SHORT_241: threshold p>=0.8 attained in 90/241 runs; 90 early stops, 70 verified successful; unsuccessful / unverified early stops: [{'root': '3ds66-lap4-w0176-s003', 'm': 4, 'p': 0.910611408356382, 't': 5.06, 'y': False}, {'root': '3ds66-srv-w0005-s021', 'm': 2, 'p': 0.9739620893524337, 't': 1.093, 'y': False}, {'root': '3ds66-srv3-w0089-s016', 'm': 4, 'p': 0.8936998925183782, 't': 1.129, 'y': False}, {'root': 'D3H_GVLAB_487ed3119a', 'm': 3, 'p': 0.8807904102333644, 't': 1.094, 'y': None}, {'root': '3ds66-srv-w0001-s003', 'm': 0, 'p': 0.958354153688712, 't': 1.027, 'y': 0}, {'root': '3ds66-srv-w0019-s006', 'm': 0, 'p': 0.9641717538535074, 't': 1.187, 'y': 0}, {'root': '3ds66-srv3-w0057-s004', 'm': 4, 'p': 0.9253794003177797, 't': 1.043, 'y': False}, {'root': '3ds66-srv3-w0087-s002', 'm': 4, 'p': 0.8325342826422767, 't': 10.068, 'y': False}, {'root': '3ds66-srv-w0006-s013', 'm': 0, 'p': 0.9865483013117645, 't': 1.063, 'y': 0}, {'root': '3ds66-srv3-w0061-s018', 'm': 3, 'p': 0.9398240330425119, 't': 1.196, 'y': False}, {'root': '3ds66-srv3-w0092-s023', 'm': 4, 'p': 0.8818993223859902, 't': 1.041, 'y': False}, {'root': 'D3H_GVLAB_a50921955a', 'm': 4, 'p': 0.8395093988353158, 't': 1.023, 'y': False}, {'root': 'D3H_GVLAB_f93d7c5509', 'm': 3, 'p': 0.8528027420434203, 't': 1.034, 'y': False}, {'root': 'D3H_GVLAB_15128d4794', 'm': 4, 'p': 0.9004624720693251, 't': 1.007, 'y': False}, {'root': '3ds66-lap3-w0167-s000', 'm': 3, 'p': 0.9390451084107169, 't': 1.029, 'y': False}, {'root': '3ds66-srv-w0029-s023', 'm': 0, 'p': 0.9934994829923044, 't': 1.016, 'y': 0}, {'root': '3ds66-srv3-w0091-s009', 'm': 4, 'p': 0.8279277223216095, 't': 1.089, 'y': None}, {'root': 'D3H_GVLAB4_5dae8a08c0', 'm': 3, 'p': 0.9660843244806196, 't': 1.083, 'y': False}, {'root': '3ds66-srv3-w0089-s001', 'm': 4, 'p': 0.8572197964855478, 't': 1.03, 'y': None}, {'root': 'D3H_GVLAB_c2c06923c0', 'm': 4, 'p': 0.9063275229488029, 't': 1.01, 'y': False}]
- BENCH_COMP_99: threshold p>=0.8 attained in 46/99 runs; 46 early stops, 38 verified successful; unsuccessful / unverified early stops: [{'root': '3ds66-r8bg-w0025-s002-r8bk4j6', 'm': 4, 'p': 0.8435540263164887, 't': 10.976, 'y': False}, {'root': '3ds66-r8bl-w0023-s000-r8bk4j7-k5j2', 'm': 4, 'p': 0.8130837411857704, 't': 2.056, 'y': False}, {'root': '3ds66-r8bl-w0068-s003-r8bk4j8-k5j0', 'm': 5, 'p': 0.8267943225397432, 't': 2.027, 'y': False}, {'root': '3ds66-r8bg-w0001-s003-r8bk4j1', 'm': 3, 'p': 0.811495053933413, 't': 1.023, 'y': False}, {'root': '3ds66-r8bl-w0015-s001-r8bk4j0', 'm': 4, 'p': 0.8283033738466993, 't': 2.003, 'y': False}, {'root': '3ds66-r8bg-w0003-s001-r8bk4j7', 'm': 4, 'p': 0.8641381196860554, 't': 1.02, 'y': False}, {'root': '3ds66-r8bp-w0056-s001-r8bk4j5', 'm': 4, 'p': 0.8663013629988296, 't': 1.033, 'y': False}, {'root': '3ds66-r8bl-w0035-s000-r8bk4j0', 'm': 4, 'p': 0.8514233860842617, 't': 1.033, 'y': False}]

Online motion-planner calls during planning: 0 for all arms (public rows only; audit hook). Physics queries occur only in final verification.
Values with unverified > 0 are conservative (unverified counted as not successful) and will be refreshed when the inbox labels land.
