# GA vs GA-MCTS on the 99 K = 4/5 composition scenes (proof of concept)

**Setup.**
- **Models:** the finalized R9 checkpoints (3D G1 s2 X/Y, cVAE q2init_all s1); no retraining.
- **Planners:** GA and GA-MCTS share the scorer, the initial S1 top-4 proposal pool, the constraints, the energies and the final selection. Only the order in which assignments are explored differs.
- **Frozen MCTS config:** `MCTS_PROTOCOL_FREEZE.json`, c = 0.2 with progressive widening, chosen on the 20 exposed DEV roots by learned energy only; seed 0.
- **Anytime protocol:** one uninterrupted 180 s trajectory per root and planner. The incumbent is recorded at 5/10/20/30/60/180 s, measured end to end (proposals, floor, inference, search, selection). Maximum deadline overrun: 0 s.
- **Verification:**
  - all 99 roots × 2 planners × 6 budgets were sealed (`PLANS_EVAL.jsonl.SEAL` 9a25d918…) before any physical verification;
  - verification used the unchanged `physical3d.py` (X_CHUNKED + endpoint Y + continuous replay);
  - exact duplicates were verified once: 156 new jobs, 171 exact reuses of sealed R8C records, 861 duplicates.
- **Host:** Blackwell, with GA and GA-MCTS interleaved under the same load (`hostlog.jsonl`).
- **References:** H3 and REC come from the sealed R8C records, timed on gvlab2.

**Disclosed incident.** The first plan merge on Blackwell read an empty roster (a path default pointed at gvlab2) and sealed 0 records. It was re-run with the Blackwell roster before any verification; the empty seal is kept as `PLANS_EVAL.jsonl.SEAL.empty_bug`.

## Results (verified success /99; planning seconds on Blackwell)

| Budget | GA (L4, L5) | GA-MCTS (L4, L5) | MCTS wins–losses | Δ pp [95% family CI] | p (sign) | p (Holm) |
|---|---|---|---|---|---|---|
| 5 s | 26 (22, 4) | **50** (37, 13) | 26–2 | **+24.2** [15.2, 33.3] | 3e-6 | **2e-5** |
| 10 s | 36 (32, 4) | **50** (38, 12) | 20–6 | **+14.1** [5.1, 23.2] | .009 | **.047** |
| 20 s | 50 (45, 5) | 58 (45, 13) | 17–9 | +8.1 [−2.0, 17.2] | .17 | .68 |
| 30 s | 59 (48, 11) | 64 (49, 15) | 12–7 | +5.1 [−3.0, 14.1] | .36 | 1 |
| 60 s | 64 (51, 13) | 65 (49, 16) | 5–4 | +1.0 [−5.1, 7.1] | 1 | 1 |
| 180 s | 66 (51, 15) | 67 (49, 18) | 3–2 | +1.0 [−3.0, 5.1] | 1 | 1 |

| Reference (sealed R8C, gvlab2) | Success (L4, L5) | Plan s mean / median / p90 |
|---|---|---|
| H3 | 23 (19, 4) | 0.2 / 0.1 / 0.4 |
| REC | 59 (44, 15) | 7.8 / 6.7 / 14.8 |
| GA (R9 run) | 64 (51, 13) | 83.8 / 80.2 / 175.0 |

**Time profile:**
- **Mean planning time:** GA 55.1 s (it stops early once it has scored every assignment: 69 exhausted, 8 budget stops). GA-MCTS 120.7 s (it never stops early: 49 budget stops, 50 exhausted).
- **Median time to the final incumbent:** GA-MCTS 10.0 s, GA 23.5 s.
- **Time to reach GA's 180 s energy:** GA-MCTS reaches it on 54/99 roots, with median 7.5 s against GA's 23.5 s (paired median saving 5.2 s).
- **Area under the success-vs-log-budget curve:** +7.5 pp [1.9, 13.2].
- **First verified budget:** on the 68 roots both planners eventually verify, MCTS has a verified plan earlier on 28 and GA on 9.

## Answers

1. **Did MCTS reduce global planning time?**
   - Yes, in the anytime sense: at small budgets it finds verified repairs that GA has not reached.
   - No, in wall time when run to the full budget: GA-MCTS keeps searching, so its mean planning time at a 180 s cap (121 s) is higher than GA's (55 s).
2. **By how much, under which budgets?**
   - GA-MCTS at 30 s matches GA's full R9 result (64/99) and GA's own 60 s result (64/99).
   - GA-MCTS at 5 s (50/99) equals GA at 20 s (50/99).
   - That is roughly a 2–4× reduction in the budget needed for a given success level, below 30 s.
   - The advantage is significant at 5 s and 10 s (Holm-corrected) and not significant from 20 s up.
3. **Physical success:** 50 / 50 / 58 / 64 / 65 / 67 of 99 at 5 / 10 / 20 / 30 / 60 / 180 s.
4. **Did it preserve the advantages of global composition?**
   - Yes. At every budget it is at or above GA's success, and at ≥ 30 s it is at or above REC's 59/99.
   - Its L_ref 5 successes are higher than GA's at every budget (e.g. 18 vs 15 at 180 s).
   - At 60–180 s it trails GA on L_ref 4 by 2 roots.
   - From 60 s on the two planners are statistically indistinguishable, which is not proof of equivalence.
5. **Remaining bottleneck:** X/Y inference is 88% of planning time: a fixed per-scene forward overhead of about 4 ms (network 48%, input building 29%). The subset DP is 11%. MCTS changes only which assignments get scored, not what each score costs, so batching scene readouts across assignments is the next lever.
6. **Is MCTS justified for K = 6, 9?**
   - It is promising. Its gain concentrates exactly where exhaustive assignment enumeration cannot finish (small budgets, L_ref 5), and the assignment space grows combinatorially with K.
   - But this PoC is only K = 4/5 with one seed and a fixed H = 5. Larger K needs cheaper per-assignment scoring (batched readouts) as well as deeper trees.
7. **Supporting reuse of dynamically vacated destinations** would need:
   - destinations that become legal after a move (an occupancy state per tree node rather than the initial-vacancy pool);
   - proposals re-queried on intermediate scenes (as REC does);
   - order-dependent legality in expansion, so a node becomes an ordered partial plan or carries precedence constraints;
   - the grouped subset DP extended to respect move-before-reuse precedence.

**Limitations:**
- One seed. Seeds 1 and 2 were dropped before outcomes, to keep within the 12 GPU-h budget.
- Exposed fixed benchmark (the R9 cohort).
- Blackwell timings are not directly comparable with gvlab2 references.
- L_ref values are witness lengths, not certified minima.

**Cost (Blackwell, separate from R10):** 7.9 CPU-h and 6.15 GPU-process-h in total, including Phase 1.
