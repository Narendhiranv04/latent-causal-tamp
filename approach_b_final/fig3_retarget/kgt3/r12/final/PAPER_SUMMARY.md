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
- **Ours vs baselines (c).** Historical unbatched R11 results are 82.6 % (K<=3) and 65.7 % (K=4,5), above every baseline in this table. The final batched evaluation (R13) is pending, so the final (c) Ours row is not yet filled. Planning hosts and budget semantics also differ between methods, so no strict latency-superiority claim is made.
- **Learned target feasibility (d).** Ours (Y) has the highest TPR (.947) but a lower TNR (.840). Its AUROC .963 is below PIGINet .974 (CI of the difference includes 0). The claim is competitive, not superior.

## Not supported
- Assignment-based MCTS outperforming ordered MCTS in long-horizon success: (g) does not show it. Ordered is numerically higher at K=4,5.
- Strict planning-latency superiority across methods: hosts, budget semantics (CPU-s vs wall) and concurrency differ.

## Limitations
- (g) compares two complete approaches: search representation and scoring change together, so the effects of chunking and unordered search are not isolated. Ordered-arm SR is identical across seeds even though time-to-plan differs (identical-seed audit accepted).
- Planning ran on four parity-checked hosts with different CPUs (Threadripper 7960X, Xeon Gold 5317, Core Ultra 9 285K, Ryzen 9 8940HX). Fixed CPU-s budgets give less search on slower hosts.
- Seeds: DISCO A/B and NOR A/B seeds 1-2 are still completing. The table aggregates completed seeds by the pre-registered mean ± sd policy and marks them (‡). No best-seed selection.
- Panels (e) and (f) and the final Ours (c) row depend on the R13 batched evaluation (pending).
- Monotone pick-and-place contract shared by all methods (each object moved once, to an originally empty cell). The native non-monotone variants of E-M4M / MO-SeGMan are not measured.
