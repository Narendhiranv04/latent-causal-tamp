# R12 table cells (c) and (g) — draft, regenerated from the registry (table_cells.py)

Cohorts: K<=3 = TEST_SHORT corrective (241); K=4,5 = BENCH_COMP (99).  SR = verified successes (R11_EXT_12: X = Y = continuous replay = 1) / corrective
denominator; unverified plans are reported, never counted.  Median planning time = per-scene planning wall (s) [Table g: t_incumbent_s];
MP calls = mean online motion-planner calls per scene during planning; physics queries = mean physics/feasibility queries during planning
(goal tests, transitions, collision/sim checks); offline training, data generation and final verification excluded.  Hardware per host below.

Verification: every method's returned plan is checked by the same unchanged R11_EXT_12 evaluator (phys_ext.py: X_CHUNKED execution with the plan's own chunk bounds — [L] for all baselines, the planner's partition for LEGOLAS/OvA — final connector, endpoint Y, continuous replay), same monotone pick-and-place contract (<=12 relocations, each object moved at most once, to an originally empty cell, target protected), on parity-checked hosts (20/20 label parity on gvlab, Blackwell, laptop vs gvlab2).

| Tab | Column | Cohort | Status | Succ/Den | SR % | Med. time s | Mean MP calls | Mean phys. queries | Plan host(s) | Source |
|---|---|---|---|---|---|---|---|---|---|---|
| c | Ours GA-MCTS-ADAPT | K<=3 TEST_SHORT | DONE | 199/241 | 82.6 | 1.02 (n=241) | 0.0 (n=241) | 0.0 (n=241) | blackwell | R11/MIXED |
| c | Ours GA-MCTS-ADAPT | K=4,5 BENCH_COMP | DONE | 65/99 | 65.7 | 295.01 (n=99) | 0.0 (n=99) | 0.0 (n=99) | blackwell | R11/MIXED |
| c | E-M4M (cap 12) | K<=3 TEST_SHORT | PARTIAL (241/241 planned, 118 unverified) | 19/241 | 7.9 | 269.14 (n=241) | 9.23 (n=241) | 24.63 (n=241) | gvlab | R12/cap12 |
| c | E-M4M (cap 12) | K=4,5 BENCH_COMP | DONE | 20/99 | 20.2 | 300.02 (n=99) | 19.56 (n=99) | 35.95 (n=99) | gvlab2 | R11audit/rerun |
| c | MO-SeGMan (cap 12) | K<=3 TEST_SHORT | PARTIAL (241/241 planned, 59 unverified) | 14/241 | 5.8 | 300.01 (n=241) | 12.1 (n=241) | 25.73 (n=241) | gvlab | R12/cap12 |
| c | MO-SeGMan (cap 12) | K=4,5 BENCH_COMP | DONE | 4/99 | 4.0 | 300.02 (n=99) | 11.67 (n=99) | 25.59 (n=99) | gvlab2 | R11audit/rerun |
| c | MS-MCTS (cap 12) | K<=3 TEST_SHORT | PARTIAL (241/241 planned, 70 unverified) | 0/241 | 0.0 | 300.02 (n=241) | 9.05 (n=241) | 12.5 (n=241) | gvlab | R12/cap12 |
| c | MS-MCTS (cap 12) | K=4,5 BENCH_COMP | DONE | 4/99 | 4.0 | 300.01 (n=99) | 17.46 (n=99) | 21.62 (n=99) | gvlab2 | R11audit/rerun |
| c | REAP original 12h | K<=3 TEST_SHORT | DONE | 122/241 | 50.6 | 149.7 (n=241) | 43.14 (n=241) | 43.14 (n=241) | gvlab2 | R11/orig |
| c | REAP original 12h | K=4,5 BENCH_COMP | DONE | 23/99 | 23.2 | 300.82 (n=99) | 77.99 (n=99) | 77.99 (n=99) | gvlab2 | R11/orig |
| c | DISCO Arm A | K<=3 TEST_SHORT | PENDING (no rows) | 0/241 | None | None (n=0) | None (n=0) | None (n=0) |  |  |
| c | DISCO Arm A | K=4,5 BENCH_COMP | PENDING (no rows) | 0/99 | None | None (n=0) | None (n=0) | None (n=0) |  |  |
| c | NOR r12final A s0 | K<=3 TEST_SHORT | PARTIAL (241/241 planned, 11 unverified) | 88/241 | 36.5 | 254.24 (n=241) | 5.29 (n=241) | 8.43 (n=241) | gvlab | R12 |
| c | NOR r12final A s0 | K=4,5 BENCH_COMP | DONE | 3/99 | 3.0 | 300.0 (n=99) | 11.43 (n=99) | 15.52 (n=99) | gvlab | R12 |
| c | Train K<=5: REAP Arm B c03500 | K=4,5 BENCH_COMP | PARTIAL (27/99 planned, 13 unverified) | 1/99 | 1.0 | 199.51 (n=27) | 90.78 (n=27) | 90.78 (n=27) | blackwell | R12 |
| c | Train K<=5: DISCO Arm B | K=4,5 BENCH_COMP | PENDING (no rows) | 0/99 | None | None (n=0) | None (n=0) | None (n=0) |  |  |
| c | Train K<=5: NOR r12final B s0 | K=4,5 BENCH_COMP | DONE | 3/99 | 3.0 | 300.01 (n=99) | 10.89 (n=99) | 14.34 (n=99) | gvlab | R12 |
| g | OvA A (ordered singleton) s0 | K<=3 TEST_SHORT | PARTIAL (241/241 planned, 180 unverified) | 37/241 | 15.4 | None (n=0) | 0.0 (n=241) | 0.0 (n=241) | blackwell | R12 |
| g | OvA A (ordered singleton) s0 | K=4,5 BENCH_COMP | PARTIAL (99/99 planned, 38 unverified) | 43/99 | 43.4 | None (n=0) | 0.0 (n=99) | 0.0 (n=99) | blackwell | R12 |
| g | OvA B (assignment) s0 | K<=3 TEST_SHORT | PARTIAL (241/241 planned, 190 unverified) | 28/241 | 11.6 | None (n=0) | 0.0 (n=241) | 0.0 (n=241) | blackwell | R12 |
| g | OvA B (assignment) s0 | K=4,5 BENCH_COMP | PARTIAL (99/99 planned, 32 unverified) | 47/99 | 47.5 | None (n=0) | 0.0 (n=99) | 0.0 (n=99) | blackwell | R12 |

Hardware: gvlab2: AMD Threadripper 7960X, RTX 5090; gvlab: Intel Xeon Gold 5317 (CPU only); laptop: AMD Ryzen 9 8940HX (CPU only); Blackwell: Intel Core Ultra 9 285K, RTX PRO 5000 Blackwell

Notes: '?' host = planning job record not yet relayed. n=0 in a time/calls column = not yet recoverable from the logs for that cell (stated per cell). LEGOLAS/OvA MP calls and physics queries are 0 by construction (no simulator or motion planner during planning). Ours (R11) timing host = Blackwell.
