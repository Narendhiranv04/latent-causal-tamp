# R12 table cells (c) and (g) — draft, regenerated from the registry (table_cells.py)

Cohorts: K<=3 = TEST_SHORT corrective (241); K=4,5 = BENCH_COMP (99).  SR = verified successes (R11_EXT_12: X = Y = continuous replay = 1) / corrective
denominator; unverified plans are reported, never counted.  Median planning time = per-scene planning wall (s) [Table g: t_incumbent_s];
MP calls = mean online motion-planner calls per scene during planning; physics queries = mean physics/feasibility queries during planning
(goal tests, transitions, collision/sim checks); offline training, data generation and final verification excluded.  Hardware per host below.

Verification: every method's returned plan is checked by the same unchanged R11_EXT_12 evaluator (phys_ext.py: X_CHUNKED execution with the plan's own chunk bounds — [L] for all baselines, the planner's partition for LEGOLAS/OvA — final connector, endpoint Y, continuous replay), same monotone pick-and-place contract (<=12 relocations, each object moved at most once, to an originally empty cell, target protected), on parity-checked hosts (20/20 label parity on gvlab, Blackwell, laptop vs gvlab2).

| Tab | Column | Cohort | Status | Succ/Den (unverified) | SR % | Med. time s | Mean MP calls | Mean phys. queries | Plan host(s) | Source |
|---|---|---|---|---|---|---|---|---|---|---|
| c | Ours GA-MCTS-ADAPT | K<=3 TEST_SHORT | DONE | 199/241 (0) | 82.6 | 1.02 (n=241) | 0.0 (n=241) | 0.0 (n=241) | blackwell | R11/MIXED |
| c | Ours GA-MCTS-ADAPT | K=4,5 BENCH_COMP | DONE | 65/99 (0) | 65.7 | 295.01 (n=99) | 0.0 (n=99) | 0.0 (n=99) | blackwell | R11/MIXED |
| c | E-M4M (cap 12) | K<=3 TEST_SHORT | DONE | 137/241 (0) | 56.8 | 269.14 (n=241) | 9.23 (n=241) | 24.63 (n=241) | gvlab | R12/cap12 |
| c | E-M4M (cap 12) | K=4,5 BENCH_COMP | DONE | 20/99 (0) | 20.2 | 300.02 (n=99) | 19.56 (n=99) | 35.95 (n=99) | gvlab2 | R11audit/rerun |
| c | MO-SeGMan (cap 12) | K<=3 TEST_SHORT | DONE | 73/241 (0) | 30.3 | 300.01 (n=241) | 12.1 (n=241) | 25.73 (n=241) | gvlab | R12/cap12 |
| c | MO-SeGMan (cap 12) | K=4,5 BENCH_COMP | DONE | 4/99 (0) | 4.0 | 300.02 (n=99) | 11.67 (n=99) | 25.59 (n=99) | gvlab2 | R11audit/rerun |
| c | MS-MCTS (cap 12) | K<=3 TEST_SHORT | DONE | 70/241 (0) | 29.0 | 300.02 (n=241) | 9.05 (n=241) | 12.5 (n=241) | gvlab | R12/cap12 |
| c | MS-MCTS (cap 12) | K=4,5 BENCH_COMP | DONE | 4/99 (0) | 4.0 | 300.01 (n=99) | 17.46 (n=99) | 21.62 (n=99) | gvlab2 | R11audit/rerun |
| c | REAP original 12h | K<=3 TEST_SHORT | DONE | 122/241 (0) | 50.6 | 149.7 (n=241) | 43.14 (n=241) | 43.14 (n=241) | gvlab2 | R11/orig |
| c | REAP original 12h | K=4,5 BENCH_COMP | DONE | 23/99 (0) | 23.2 | 300.82 (n=99) | 77.99 (n=99) | 77.99 (n=99) | gvlab2 | R11/orig |
| c | DISCO Arm A s0 | K<=3 TEST_SHORT | DONE | 113/241 (0) | 46.9 | 310.0 (n=241) | 8.51 (n=241) | 6.4 (n=241) | gvlab | R12 |
| c | DISCO Arm A s0 | K=4,5 BENCH_COMP | DONE | 4/99 (0) | 4.0 | 338.13 (n=99) | 10.36 (n=99) | 8.01 (n=99) | gvlab | R12 |
| c | DISCO Arm A s1 (extra seed) | K<=3 TEST_SHORT | DONE | 119/241 (0) | 49.4 | 267.68 (n=241) | 8.41 (n=241) | 6.29 (n=241) | gvlab | R12 |
| c | DISCO Arm A s1 (extra seed) | K=4,5 BENCH_COMP | DONE | 4/99 (0) | 4.0 | 360.31 (n=99) | 10.39 (n=99) | 8.02 (n=99) | gvlab | R12 |
| c | DISCO Arm A s2 (extra seed) | K<=3 TEST_SHORT | DONE | 125/241 (0) | 51.9 | 307.85 (n=241) | 8.43 (n=241) | 6.32 (n=241) | gvlab | R12 |
| c | DISCO Arm A s2 (extra seed) | K=4,5 BENCH_COMP | DONE | 4/99 (0) | 4.0 | 351.69 (n=99) | 10.16 (n=99) | 7.77 (n=99) | gvlab | R12 |
| c | NOR r12final A s0 | K<=3 TEST_SHORT | DONE | 99/241 (0) | 41.1 | 254.24 (n=241) | 5.29 (n=241) | 8.43 (n=241) | gvlab | R12 |
| c | NOR r12final A s0 | K=4,5 BENCH_COMP | DONE | 3/99 (0) | 3.0 | 300.0 (n=99) | 11.43 (n=99) | 15.52 (n=99) | gvlab | R12 |
| c | Train K<=5: REAP Arm B c03500 | K=4,5 BENCH_COMP | DONE | 30/99 (0) | 30.3 | 277.13 (n=99) | 93.35 (n=99) | 93.35 (n=99) | blackwell | R12 |
| c | Train K<=5: DISCO Arm B s0 | K=4,5 BENCH_COMP | DONE | 26/99 (0) | 26.3 | 300.77 (n=99) | 23.53 (n=99) | 19.37 (n=99) | server | R12 |
| c | Train K<=5: NOR r12final B s0 | K=4,5 BENCH_COMP | DONE | 3/99 (0) | 3.0 | 300.01 (n=99) | 10.89 (n=99) | 14.34 (n=99) | gvlab | R12 |
| c | NOR r12final A s1 (extra seed) | K<=3 TEST_SHORT | PARTIAL (173/241 planned, 0 unverified) | 86/241 (0) | 35.7 | 106.36 (n=173) | 7.08 (n=173) | 10.47 (n=173) | gvlab | R12 |
| c | NOR r12final A s1 (extra seed) | K=4,5 BENCH_COMP | PARTIAL (66/99 planned, 0 unverified) | 1/99 (0) | 1.0 | 321.49 (n=66) | 7.17 (n=66) | 9.85 (n=66) | gvlab | R12 |
| c | NOR r12final A s2 (extra seed) | K<=3 TEST_SHORT | PARTIAL (227/241 planned, 0 unverified) | 122/241 (0) | 50.6 | 92.92 (n=227) | 7.69 (n=227) | 11.19 (n=227) | gvlab | R12 |
| c | NOR r12final A s2 (extra seed) | K=4,5 BENCH_COMP | PARTIAL (44/99 planned, 0 unverified) | 2/99 (0) | 2.0 | 323.19 (n=44) | 6.95 (n=44) | 9.66 (n=44) | gvlab | R12 |
| c | Train K<=5: NOR r12final B s1 (extra seed) | K=4,5 BENCH_COMP | PARTIAL (46/99 planned, 0 unverified) | 0/99 (0) | 0.0 | 324.98 (n=46) | 7.46 (n=46) | 10.17 (n=46) | gvlab | R12 |
| c | Train K<=5: NOR r12final B s2 (extra seed) | K=4,5 BENCH_COMP | PARTIAL (46/99 planned, 0 unverified) | 1/99 (0) | 1.0 | 323.93 (n=46) | 7.28 (n=46) | 10.07 (n=46) | gvlab | R12 |
| c | Train K<=5: DISCO Arm B s1 (extra seed) | K=4,5 BENCH_COMP | DONE | 20/99 (0) | 20.2 | 301.7 (n=99) | 23.91 (n=99) | 19.7 (n=99) | server | R12 |
| c | Train K<=5: DISCO Arm B s2 (extra seed) | K=4,5 BENCH_COMP | DONE | 19/99 (0) | 19.2 | 294.28 (n=99) | 21.73 (n=99) | 17.67 (n=99) | server | R12 |
| g | OvA A (ordered singleton) s0 | K<=3 TEST_SHORT | DONE | 192/241 (0) | 79.7 | 3.97 (n=222) | 0.0 (n=241) | 0.0 (n=241) | server | R12 |
| g | OvA A (ordered singleton) s0 | K=4,5 BENCH_COMP | DONE | 67/99 (0) | 67.7 | 50.2 (n=99) | 0.0 (n=99) | 0.0 (n=99) | server | R12 |
| g | OvA A (ordered singleton) s1 | K<=3 TEST_SHORT | DONE | 192/241 (0) | 79.7 | 2.6 (n=222) | 0.0 (n=241) | 0.0 (n=241) | server | R12 |
| g | OvA A (ordered singleton) s1 | K=4,5 BENCH_COMP | DONE | 67/99 (0) | 67.7 | 40.19 (n=99) | 0.0 (n=99) | 0.0 (n=99) | server | R12 |
| g | OvA A (ordered singleton) s2 | K<=3 TEST_SHORT | DONE | 192/241 (0) | 79.7 | 3.87 (n=222) | 0.0 (n=241) | 0.0 (n=241) | server | R12 |
| g | OvA A (ordered singleton) s2 | K=4,5 BENCH_COMP | DONE | 67/99 (0) | 67.7 | 67.0 (n=99) | 0.0 (n=99) | 0.0 (n=99) | server | R12 |
| g | OvA B (assignment) s0 | K<=3 TEST_SHORT | DONE | 191/241 (0) | 79.3 | 0.81 (n=222) | 0.0 (n=241) | 0.0 (n=241) | server | R12 |
| g | OvA B (assignment) s0 | K=4,5 BENCH_COMP | DONE | 63/99 (0) | 63.6 | 54.28 (n=99) | 0.0 (n=99) | 0.0 (n=99) | server | R12 |
| g | OvA B (assignment) s1 | K<=3 TEST_SHORT | DONE | 189/241 (0) | 78.4 | 0.67 (n=222) | 0.0 (n=241) | 0.0 (n=241) | server | R12 |
| g | OvA B (assignment) s1 | K=4,5 BENCH_COMP | DONE | 66/99 (0) | 66.7 | 52.07 (n=99) | 0.0 (n=99) | 0.0 (n=99) | server | R12 |
| g | OvA B (assignment) s2 | K<=3 TEST_SHORT | DONE | 190/241 (0) | 78.8 | 0.87 (n=222) | 0.0 (n=241) | 0.0 (n=241) | server | R12 |
| g | OvA B (assignment) s2 | K=4,5 BENCH_COMP | DONE | 63/99 (0) | 63.6 | 65.05 (n=99) | 0.0 (n=99) | 0.0 (n=99) | server | R12 |

Hardware: gvlab2: AMD Threadripper 7960X, RTX 5090; gvlab: Intel Xeon Gold 5317 (CPU only); laptop: AMD Ryzen 9 8940HX (CPU only); Blackwell: Intel Core Ultra 9 285K, RTX PRO 5000 Blackwell; Blackwell: Intel Core Ultra 9 285K, RTX PRO 5000 Blackwell; laptop: AMD Ryzen 9 8940HX (CPU only); gvlab2: AMD Threadripper 7960X, RTX 5090

Notes: '?' host = planning job record not yet relayed. n=0 in a time/calls column = not yet recoverable from the logs for that cell (stated per cell). LEGOLAS/OvA MP calls and physics queries are 0 by construction (no simulator or motion planner during planning). Ours (R11) timing host = Blackwell.
