# Paper-ready summary (DRAFT; R14 FINAL_DIRECTIVE §7). Regenerate the table with `python3 final/assemble.py`. Cell provenance: final/TABLE_I_PROVENANCE.json

Values come only from verified registry cells; nothing is extrapolated. Pending items are listed in TABLE_I_PROVENANCE.json["pending"].

## Strongly supported
- **(b) Component ablations.** R10 fixed-budget planner, TEST_SHORT corrective 241 (3D) / 398 (2D), matched arms, R10 sealed verification. Removing X (Y-only: 46.1 vs 81.7 in 3D) makes the planner significantly worse, and so do:
  - order-invariant X (68.9);
  - uniform proposals (64.7);
  - top-1 destination (61.8);
  - a single candidate (13.3).
  (Paired family-cluster bootstrap + Holm, R10 report.)
- **Long-horizon (K=4,5) rearrangement on BENCH_COMP 99 is hard for all external baselines** under a common 12-relocation contract and the same verifier:
  - analytical 4.0-20.2 %;
  - K<=3-trained REAP 23.2 %, DISCO 4.0 %, NOR 3.0 %.
- **Retraining with K4/K5 data (Train K<=5)** improves REAP (23.2 -> 30.3) and DISCO (4.0 -> 26.3) on K=4,5, but not NOR (3.0 -> 3.0). Each figure is seed 0 or seed mean, with seed status per the ‡ marks.
- **(g) Ordered (singleton X) and assignment (composition) MCTS reach similar verified success.** Mean over 3 seeds [min-max]:
  - K<=3: 79.7 [79.7-79.7] vs 78.8 [78.4-79.3];
  - K=4,5: 67.7 [67.7-67.7] vs 64.6 [63.6-66.7].
  Assignment finds its returned plan faster on K<=3 (median 0.8 s vs 3.5 s; total latency 1.7 s vs 9.0 s). On K=4,5 the time-to-plan is similar (57.1 s vs 52.5 s).

## Partially supported
- **Ours vs baselines (c), final batched evaluation** (R13 FINAL_c_e, fully verified; Blackwell, 4 planners/GPU):
  - Ours (adaptive MCTS, τ=0.8): 191/241 = 79.3 % on K<=3 and 68/99 = 68.7 % on K=4,5. That is above every external baseline on both cohorts:
    - K<=3: best external baseline E-M4M 56.8 %;
    - K=4,5: best external baseline REAP K<=5-trained 30.3 %.
  - Hosts, budget semantics (CPU-s vs wall) and concurrency differ between methods, so no strict latency-superiority claim is made.
- **Learned target feasibility (d).** Ours (Y) has the highest TPR (.947) but a lower TNR (.840). Its AUROC .963 is below PIGINet .974 (the CI of the difference includes 0). The claim is competitive, not superior.
- **Adaptive termination (e).** Adaptive (τ=0.8) vs full budget:
  - K<=3: 191 vs 188, median planning 1.0 s vs 1.6 s;
  - K=4,5: 68 vs 69, median 15.4 s vs 21.8 s.
  The rule saves planning time at essentially unchanged success. It is not a success improvement.

## Not supported
- MCTS composition beating the recursive planner on short horizons: in the matched batched run, REC-PERM is slightly higher on K<=3 (194/241 = 80.5 % vs ours 79.3 %). Ours leads on K=4,5 (68.7 % vs REC-PERM 60.6 %), so the composition advantage is supported only for long horizons.
- Assignment-based MCTS outperforming ordered MCTS in long-horizon success: (g) does not show it. Ordered is numerically higher at K=4,5.
- Strict planning-latency superiority across methods: hosts, budget semantics (CPU-s vs wall) and concurrency differ.

## Limitations
- **Old vs new results for ours.** The batched final evaluation scores fewer successes on K<=3 than the historical unbatched R11 run: 191 vs 199 under R11's own A3 ledgers (−8; the R13 paired diagnostic on its own label table reports the drop as −7). R13's paired diagnostic attributes this to the stopping rule firing at different wall-clock points under different scoring throughput, which yields different returned plans on a few roots. The historical 82.6 % is no longer quoted. Old and new timings are never mixed (R12_FIDELITY_AUDIT.md reconciliation section).
- (g) compares two complete approaches: search representation and scoring change together, so the effects of chunking and unordered search are not isolated. Ordered-arm SR is identical across seeds even though time-to-plan differs (identical-seed audit accepted).
- Planning ran on four parity-checked hosts with different CPUs (Threadripper 7960X, Xeon Gold 5317, Core Ultra 9 285K, Ryzen 9 8940HX). Fixed CPU-s budgets give less search on slower hosts.
- Seeds: DISCO A/B and NOR A/B seeds 1-2 are still completing. The table aggregates completed seeds by the pre-registered mean ± sd policy and marks them (‡). No best-seed selection.
- Panel (f) has 1 plan per arm unverified at the final checkpoint (R13 FINAL_panel_f), and is marked.
- Monotone pick-and-place contract shared by all methods (each object moved once, to an originally empty cell). The native non-monotone variants of E-M4M / MO-SeGMan are not measured.
