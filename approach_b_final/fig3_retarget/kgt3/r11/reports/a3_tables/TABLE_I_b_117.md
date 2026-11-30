# Table I(b): same 117 long roots

| Method | Column | comp99 | fresh18 | all 117 | CPU-s / root | GPU-process wall s / root (mean / median) |
|---|---|---|---|---|---|---|
| GA-MCTS (ours) | — | 66/99 [0.57, 0.75] | 11/18 [0.39, 0.80] | 77/117 [0.57, 0.74] | ledger only | 222.9 / 295.0 |
| GA-MCTS-ADAPT (ours) | — | 65/99 [0.56, 0.74] | 13/18 [0.49, 0.88] | 78/117 [0.58, 0.75] | ledger only | 171.3 / 282.9 |
| REC-A1 (ours) | — | 53/99 [0.44, 0.63] | 7/18 [0.20, 0.61] | 60/117 [0.42, 0.60] | ledger only | 12.9 / 8.4 |
| REC-PERM (ours) | — | 60/99 [0.51, 0.70] | 13/18 [0.49, 0.88] | 73/117 [0.53, 0.71] | ledger only | 10.3 / 10.7 |
| REC-CAL (ours) | — | 41/99 [0.32, 0.51] | 9/18 [0.29, 0.71] | 50/117 [0.34, 0.52] | ledger only | 8.0 / 5.5 |
| E-M4M | 1 original (INVALID D1) | 13/99 [0.08, 0.21] | 1/18 [0.01, 0.26] | 14/117 [0.07, 0.19] | 277 | CPU only |
| E-M4M | 2 corr. cap 12 | 20/99 [0.14, 0.29] | 2/18 [0.03, 0.33] | 22/117 [0.13, 0.27] | 277 | CPU only |
| MO-SeGMan | 1 original (INVALID D1) | 2/99 [0.01, 0.07] | 1/18 [0.01, 0.26] | 3/117 [0.01, 0.07] | 215 | CPU only |
| MO-SeGMan | 2 corr. cap 12 | 4/99 [0.02, 0.10] | 0/18 [0.00, 0.18] | 4/117 [0.01, 0.09] | 215 | CPU only |
| MS-MCTS | 1 original (INVALID D1) | 1/99 [0.00, 0.06] | 0/18 [0.00, 0.18] | 1/117 [0.00, 0.05] | 228 | CPU only |
| MS-MCTS | 2 corr. cap 12 | 4/99 [0.02, 0.10] | 4/18 [0.09, 0.45] | 8/117 [0.04, 0.13] | 228 | CPU only |
| REAP (native var.-len.) | 1 original | 23/99 [0.16, 0.33] | not converted (D3) | — | ~257 | CPU only |
| REAP (native var.-len.) | 2 native | 23/99 [0.16, 0.33] | 6/18 [0.16, 0.56] | 29/117 [0.18, 0.33] | ~257 | CPU only |
| REAP (native var.-len.) | 3 Exp B retrained (+79 K4/K5 TRAIN roots, H=12) [Q-only fine-tune; harness control 28/117] | 6/99 [0.03, 0.13] | 2/18 [0.03, 0.33] | 8/117 [0.04, 0.13] | ~257 | CPU only |
| DISCO-Grid s0 | 1 original (H=3, our restriction) | 1/99 [0.00, 0.06] | 1/18 [0.01, 0.26] | 2/117 [0.01, 0.06] | <1 | CPU only |
| DISCO-Grid s0 | 2 Exp A H=12 | 5/99 [0.02, 0.11] | 1/18 [0.01, 0.26] | 6/117 [0.02, 0.11] | <1 | CPU only |
| DISCO-Grid s0 | 3 Exp B retrained (+79 K4/K5 TRAIN roots, H=12) | 7/99 [0.04, 0.14] | 2/18 [0.03, 0.33] | 9/117 [0.04, 0.14] | <1 | CPU only |
| DISCO-Grid s1 | 2 Exp A H=12 | 7/99 [0.04, 0.14] | 0/18 [0.00, 0.18] | 7/117 [0.03, 0.12] | <1 | CPU only |
| DISCO-Grid s1 | 3 Exp B retrained (+79 K4/K5 TRAIN roots, H=12) | 8/99 [0.04, 0.15] | 1/18 [0.01, 0.26] | 9/117 [0.04, 0.14] | <1 | CPU only |
| DISCO-Grid s2 | 2 Exp A H=12 | 4/99 [0.02, 0.10] | 2/18 [0.03, 0.33] | 6/117 [0.02, 0.11] | <1 | CPU only |
| DISCO-Grid s2 | 3 Exp B retrained (+79 K4/K5 TRAIN roots, H=12) | 4/99 [0.02, 0.10] | 1/18 [0.01, 0.26] | 5/117 [0.02, 0.10] | <1 | CPU only |
| NOR-Grid | 1 original (H=3, our restriction) | 2/99 [0.01, 0.07] | 0/18 [0.00, 0.18] | 2/117 [0.01, 0.06] | <1 | CPU only |
| NOR-Grid | 2 Exp A H=12 | 2/99 [0.01, 0.07] | 0/18 [0.00, 0.18] | 2/117 [0.01, 0.06] | <1 | CPU only |
| NOR-Grid | 3 Exp B retrained (+79 K4/K5 TRAIN roots, H=12) s0 | 0/99 [0.00, 0.04] | 0/18 [0.00, 0.18] | 0/117 [0.00, 0.03] | <1 | CPU only |
| NOR-Grid | 3 Exp B retrained (+79 K4/K5 TRAIN roots, H=12) s1 | 0/99 [0.00, 0.04] | 0/18 [0.00, 0.18] | 0/117 [0.00, 0.03] | <1 | CPU only |
| NOR-Grid | 3 Exp B retrained (+79 K4/K5 TRAIN roots, H=12) s2 | 1/99 [0.00, 0.06] | 0/18 [0.00, 0.18] | 1/117 [0.00, 0.05] | <1 | CPU only |

Verified success under the same R11_EXT_12 evaluator (X + endpoint Y + continuous replay) on the same 117 long roots. Ours: sealed MIXED / FRESH per-root outcomes (GPU planning process + CPU; per-root CPU-s not instrumented, aggregate in out/resources_a3.jsonl). Analytical baselines: 300 CPU-s budget, one core, physics included. Column 1 analytical = INVALID (D1: inherited disco_grid/data.py:214 length_gt_3 made the declared cap 12 an effective cap 3). DISCO / NOR column 1 = H = 3, a restriction of OUR adaptation (not native); column 2 = frozen K<=3 checkpoints with H = 12 inference (Exp A, no retraining). fresh18 = 6 AUDIT + 12 TEST long roots. Column 3 = Exp B: DISCO one depth-6 collection round + unchanged distillation (succonly arm), NOR depth-6 relabel + retrain, REAP one 3 h fine-tune; training set 79 roots (40 new + 39 inventory incl. 11 STOP_DEV), family-disjoint from all evaluation sets.
