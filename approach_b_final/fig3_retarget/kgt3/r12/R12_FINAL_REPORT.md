# R12 final report (draft, regenerated with the tables; branch naren/r12-faithful-baselines)

Directive: /home/naren/kgt3_runs/r12/R12_FINAL_DIRECTIVE.md. Per-scene results: registry/R12_RESULTS_REGISTRY.jsonl.gz (status, plan/verify host, wall, CPU, MP calls, physics queries per row). Cell sources: R12_TABLE_CELLS.md/.json. Tables: R12_MANUSCRIPT_TABLES.tex. Freeze: R12_FREEZE.json. Plot: fig_r12_tables.png.

## 1. Data (R12_DATASET_INVENTORY.json)
- LEGOLAS_FINAL_v1 counts verified from the files:
  - 2D 3802/917/729/719/0 and 3D 1859/402/370/395/99 (TRAIN/VAL/TEST_SHORT/BENCH_SHORT/BENCH_COMP); 9,292 unique scenes.
  - Q2: 198,504 / 47,240.
  - Fresh 118: AUDIT 43 / TEST 75 (the 49/69 in the R11 report is a text error).
  - 117 = 99 + 18 long.
  - 347 feasibility scenes (319 + 28 UNKNOWN).
  - The 21 R12 test roots are kept and excluded.
- 0 evaluation-scene training leakage for any method.
- The 2 R12 VAL roots in REAP-B stage-1 / DISCO R1 trees are flagged; neither is in any evaluation cohort.
- Table cohorts (user): K<=3 = TEST_SHORT corrective 241; K=4,5 = BENCH_COMP 99. Other cohorts (BENCH_SHORT 395, fresh 118) are in the registry.

## 2. Table (c)
| Column | Cohort | Status | Succ/Den | SR % | Med. s | MP calls | Phys. queries | Plan host |
|---|---|---|---|---|---|---|---|---|
| Ours GA-MCTS-ADAPT | K<=3 TEST_SHORT | DONE | 199/241 | 82.6 | 1.02 | 0.0 | 0.0 | blackwell |
| Ours GA-MCTS-ADAPT | K=4,5 BENCH_COMP | DONE | 65/99 | 65.7 | 295.01 | 0.0 | 0.0 | blackwell |
| E-M4M (cap 12) | K<=3 TEST_SHORT | DONE | 137/241 | 56.8 | 269.14 | 9.23 | 24.63 | gvlab |
| E-M4M (cap 12) | K=4,5 BENCH_COMP | DONE | 20/99 | 20.2 | 300.02 | 19.56 | 35.95 | gvlab2 |
| MO-SeGMan (cap 12) | K<=3 TEST_SHORT | DONE | 73/241 | 30.3 | 300.01 | 12.1 | 25.73 | gvlab |
| MO-SeGMan (cap 12) | K=4,5 BENCH_COMP | DONE | 4/99 | 4.0 | 300.02 | 11.67 | 25.59 | gvlab2 |
| MS-MCTS (cap 12) | K<=3 TEST_SHORT | DONE | 70/241 | 29.0 | 300.02 | 9.05 | 12.5 | gvlab |
| MS-MCTS (cap 12) | K=4,5 BENCH_COMP | DONE | 4/99 | 4.0 | 300.01 | 17.46 | 21.62 | gvlab2 |
| REAP original 12h | K<=3 TEST_SHORT | DONE | 122/241 | 50.6 | 149.7 | 43.14 | 43.14 | gvlab2 |
| REAP original 12h | K=4,5 BENCH_COMP | DONE | 23/99 | 23.2 | 300.82 | 77.99 | 77.99 | gvlab2 |
| DISCO Arm A s0 | K<=3 TEST_SHORT | DONE | 113/241 | 46.9 | 310.0 | 8.51 | 6.4 | gvlab |
| DISCO Arm A s0 | K=4,5 BENCH_COMP | DONE | 4/99 | 4.0 | 338.13 | 10.36 | 8.01 | gvlab |
| DISCO Arm A s1 (extra seed) | K<=3 TEST_SHORT | PARTIAL (113/241 planned, 47 unverified) | 10/241 | 4.1 | 236.57 | 8.81 | 6.61 | gvlab |
| DISCO Arm A s1 (extra seed) | K=4,5 BENCH_COMP | DONE | 4/99 | 4.0 | 360.31 | 10.39 | 8.02 | gvlab |
| DISCO Arm A s2 (extra seed) | K<=3 TEST_SHORT | PENDING (no rows) | 0/241 | None | None | None | None |  |
| DISCO Arm A s2 (extra seed) | K=4,5 BENCH_COMP | PENDING (no rows) | 0/99 | None | None | None | None |  |
| NOR r12final A s0 | K<=3 TEST_SHORT | DONE | 99/241 | 41.1 | 254.24 | 5.29 | 8.43 | gvlab |
| NOR r12final A s0 | K=4,5 BENCH_COMP | DONE | 3/99 | 3.0 | 300.0 | 11.43 | 15.52 | gvlab |
| Train K<=5: REAP Arm B c03500 | K=4,5 BENCH_COMP | DONE | 30/99 | 30.3 | 277.13 | 93.35 | 93.35 | blackwell |
| Train K<=5: DISCO Arm B s0 | K=4,5 BENCH_COMP | DONE | 26/99 | 26.3 | 300.77 | 23.53 | 19.37 | server |
| Train K<=5: NOR r12final B s0 | K=4,5 BENCH_COMP | DONE | 3/99 | 3.0 | 300.01 | 10.89 | 14.34 | gvlab |

- Fixed-budget LEGOLAS (R10 FINAL) scores 197/241 = 81.7 % vs adaptive 199/241 = 82.6 % on the same scenes.
- **Pending:** DISCO Arm A seeds 1-2 (extra seeds; the table uses seed 0).

## 3. Table (g): ordered vs assignment MCTS (seeds 0-2)
| Column | Cohort | Status | Succ/Den | SR % | Med. s | MP calls | Phys. queries | Plan host |
|---|---|---|---|---|---|---|---|---|
| OvA A (ordered singleton) s0 | K<=3 TEST_SHORT | DONE | 192/241 | 79.7 | 3.97 | 0.0 | 0.0 | server |
| OvA A (ordered singleton) s0 | K=4,5 BENCH_COMP | DONE | 67/99 | 67.7 | 50.2 | 0.0 | 0.0 | server |
| OvA A (ordered singleton) s1 | K<=3 TEST_SHORT | DONE | 192/241 | 79.7 | 2.6 | 0.0 | 0.0 | server |
| OvA A (ordered singleton) s1 | K=4,5 BENCH_COMP | DONE | 67/99 | 67.7 | 40.19 | 0.0 | 0.0 | server |
| OvA A (ordered singleton) s2 | K<=3 TEST_SHORT | DONE | 192/241 | 79.7 | 3.87 | 0.0 | 0.0 | server |
| OvA A (ordered singleton) s2 | K=4,5 BENCH_COMP | DONE | 67/99 | 67.7 | 67.0 | 0.0 | 0.0 | server |
| OvA B (assignment) s0 | K<=3 TEST_SHORT | DONE | 191/241 | 79.3 | 0.81 | 0.0 | 0.0 | server |
| OvA B (assignment) s0 | K=4,5 BENCH_COMP | DONE | 63/99 | 63.6 | 54.28 | 0.0 | 0.0 | server |
| OvA B (assignment) s1 | K<=3 TEST_SHORT | DONE | 189/241 | 78.4 | 0.67 | 0.0 | 0.0 | server |
| OvA B (assignment) s1 | K=4,5 BENCH_COMP | DONE | 66/99 | 66.7 | 52.07 | 0.0 | 0.0 | server |
| OvA B (assignment) s2 | K<=3 TEST_SHORT | DONE | 190/241 | 78.8 | 0.87 | 0.0 | 0.0 | server |
| OvA B (assignment) s2 | K=4,5 BENCH_COMP | DONE | 63/99 | 63.6 | 65.05 | 0.0 | 0.0 | server |

- Ordered (A) gives identical SR on all three seeds while t_incumbent differs. Flagged for the MCTS stream to confirm that seed sensitivity is expected for the final returned plan.

## 4. Training / checkpoints (R12_FREEZE.json)
- **NOR r12final:** A/B × s0-2, early stopping on holdout.
- **REAP:** original 12h, plus Arm B full native schedule (3,707 chunks), with c03500 selected on VAL; the final weights were worst on VAL.
- **DISCO:** A = A_P2. B = B_P2, chosen by the round-3 rule (B_P3 16/63 < B_P2 21/63 long VAL). Canonical fit is gvlab torch 2.5.1; the Blackwell torch 2.11 refit gives 20/63 (diagnostic). C_long = 32 by the pilot rule.
- **Analytical:** corrected cap 12.
- **LEGOLAS:** R10 freeze. The R11 results are reused (timing host Blackwell). BENCH_SHORT 395 was run with the frozen R11 production config.

## 5. Execution notes / deviations
- **Planning hosts:** planning ran on gvlab, Blackwell and the laptop (user decision), all parity-checked against gvlab2.
- **Verification hosts:** verification ran on all four hosts after the 20/20 label parity.
- **gvlab2 cooling:** 1-2 lanes only.
- **Hosts and timing:** host and hardware are recorded per row. Wall times compare within a host.
- **Superseded results:**
  - R10 cap-3 analytical rows on TEST_SHORT (kept as HISTORICAL);
  - R11 Exp A/B baseline rows;
  - R10 cap-3-scored REAP rows (the R11 R11_EXT_12 re-verification of the same plans is used).

## 6. Remaining
- DISCO Arm A seeds 1-2 and DISCO Arm B seeds 1-2 (Blackwell queue).
- R13 (separate stream) verification inbox.
