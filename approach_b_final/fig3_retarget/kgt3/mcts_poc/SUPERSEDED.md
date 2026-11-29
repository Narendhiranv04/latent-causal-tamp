# SUPERSEDED (R11 Amendment 1, 2026-11-29)

The GA vs GA-MCTS comparison in `MCTS_COMPARISON_REPORT.md`, `MCTS_COMPOSITION_RESULTS.json` and `reports/eval/` was produced with a GA-MCTS
progressive-widening dead-selection bug (`mcts_ga.Search.select` never expands a PW-limited node whose existing children are all exhausted;
`run()` then idles in `select()` until the deadline).  In those records 37 of the 49 GA-MCTS budget-stop roots spent > 50 % of their wall time
in `select()` (median 78 %).  The runtime, "never stops early" and late-stagnation interpretations are therefore invalid; the verified
success numbers are those of the buggy search.  Historical files are preserved unchanged.

Corrected rerun (R9 checkpoints, H = 5, same domain, budgets 5/10/20/30/60/180 s, unchanged verification): `kgt3/r11/mcts_rerun.py`
(`kgt3/r11/pwfix.py` active), results under `kgt3/r11/reports/mcts_rerun/` on branch `naren/r11-adaptive-termination`.
No stopping analysis may use the superseded trajectories.

Corrected three-seed comparison (verified successes / 99 at 5/10/20/30/60/180 s): GA 25/35/40/55/62/66; GA-MCTS seed 0 49/51/57/62/66/69,
seed 1 48/51/57/61/64/69, seed 2 47/51/58/63/66/69 (Holm-significant at 5, 10, 20 s).  This establishes improved ANYTIME search performance,
not reduced unrestricted full-budget runtime (mean full-budget plan time GA-MCTS 129.5 s vs GA 65.0 s).
Report: branch naren/r11-adaptive-termination, approach_b_final/fig3_retarget/kgt3/r11/R11_STAGE1_REPORT.md section 1 and
approach_b_final/fig3_retarget/kgt3/r11/reports/mcts_rerun/EVAL_RESULTS.md.  This note was added on this branch per R11 Amendment 2; nothing was deleted.
