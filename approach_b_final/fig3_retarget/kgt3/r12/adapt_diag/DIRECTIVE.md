# Adaptive-MCTS 295 s diagnostic (user directive, verbatim, 2026-12-02 ~05:00 IST)
I am concerned about the 295 s median planning time for the adaptive MCTS on the 99 BENCH_COMP scenes.
Do not interrupt any ongoing experiments or change the methodology yet. I want a detailed diagnostic investigation using the existing logs and checkpoint results.
1. Report the distribution of termination reasons: reliability threshold reached, time budget exhausted, and search space exhausted. Separate K4 and K5.
2. For every scene, determine when the final returned assignment and its execution order were first discovered, when the last energy improvement occurred, and when planning terminated.
3. Report these statistics separately for physically successful and unsuccessful scenes.
4. Plot the best-so-far energy and calibrated reliability against search time. Report the distribution of the highest calibrated reliability achieved and how many scenes never reach 0.8.
5. Evaluate whether the logistic stopping model is sufficiently calibrated for K4 and K5, given the multiplicative chunk-wise executability formulation. Compare predicted reliability against actual physical success using the existing development and held-out results without fitting on the held-out cohort.
6. Profile the computational breakdown between MCTS operations, hypothetical scene construction, neural inference, subset DP, chunk evaluation, caching and batching. Determine whether equivalent chunk evaluations are unnecessarily repeated.
7. Compare the adaptive and fixed-budget variants scene by scene using the same 99-scene cohort, seeds and configurations. Explain why adaptive MCTS achieves 65/99 while the earlier fixed-budget results achieve 66/99 at 60 s and 69/99 at 180 s.
8. Investigate whether the search is discovering successful solutions early but subsequently replacing them with lower-energy, physically unsuccessful solutions, using already verified checkpoints wherever available.
The central question is whether the 300 s consumption is caused by insufficient search, expensive energy evaluation, poor calibration, or unnecessary continuation after a good solution has already been discovered.
Do not retrain, modify thresholds, launch additional expensive experiments or change the existing results. First establish the actual cause using available evidence.
