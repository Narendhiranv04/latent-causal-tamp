# SUPERSEDED (R11 Amendment 1, 2026-11-29)

The GA vs GA-MCTS comparison in `MCTS_COMPARISON_REPORT.md`, `MCTS_COMPOSITION_RESULTS.json` and `reports/eval/` was produced with a GA-MCTS
progressive-widening dead-selection bug (`mcts_ga.Search.select` never expands a PW-limited node whose existing children are all exhausted;
`run()` then idles in `select()` until the deadline).  In those records 37 of the 49 GA-MCTS budget-stop roots spent > 50 % of their wall time
in `select()` (median 78 %).  The runtime, "never stops early" and late-stagnation interpretations are therefore invalid; the verified
success numbers are those of the buggy search.  Historical files are preserved unchanged.

Corrected rerun (R9 checkpoints, H = 5, same domain, budgets 5/10/20/30/60/180 s, unchanged verification): `kgt3/r11/mcts_rerun.py`
(`kgt3/r11/pwfix.py` active), results under `kgt3/r11/reports/mcts_rerun/` on branch `naren/r11-adaptive-termination`.
No stopping analysis may use the superseded trajectories.
