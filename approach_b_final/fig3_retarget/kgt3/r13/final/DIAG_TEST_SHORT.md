# TEST_SHORT 241: batched adaptive S1 (R13 final) vs unbatched adaptive S1 (R11 A3 online), paired by root (read-only diagnosis)

Data: `DIAG_TEST_SHORT_adapt_batched_vs_unbatched.json` (script `diag_ts.py`). Both runs are labelled from the same normalised ledger table, so the comparison is like for like. This table gives 185 old successes, not the registry's 199. The difference is the label source and the 15 old plans still unverified here. Nothing was changed.

## Pairing

- **Same returned plan (seq + partition):** 201/241.
- **Outcome old → new:**

  | Old → new | Roots |
  |---|---|
  | S → S | 175 |
  | F → F | 41 |
  | unverified both | 11 |
  | **S → F** | **6** |
  | S → unverified | 4 |
  | unverified → S | 4 |

- **Known discordant roots: 6 lost, 0 gained.** Sign test p ≈ 0.03. The 8 roots with an unverified side could move this from −6 to −2 at best.

## Cause per discordant root

10 of the 14 are a *different returned plan under the same adaptive stop*, usually the same length m. In 1 more, the plan is different and neither run stopped early (old hit the hard deadline, new exhausted). In 3, the old run stopped early with a short plan (m 2–3) and the new run did not stop and returned m = 4.

**Mechanism:**
- S1 checks G-CAL at fixed *wall-clock* checkpoints (1, 2, 5, … s).
- Batched scoring runs 5–10× more evaluations per second, so at each checkpoint the search is further along and holds a different (lower-energy) incumbent.
- G-CAL is overconfident on such short plans. The R13 CAL_SELECT data showed this: 7/64 failures at m ≤ 3 and 6/28 at m = 4 at τ .8.
- So some lower-energy incumbents pass τ and fail physically.

This is a timing–stopping interaction, not a change in the planner: models, energy and DP are identical, and the equivalence tolerance is 2.5e-6.

## Noise reference

The R12 diagnostic found same-seed, same-config path nondeterminism of about 1 root per 99 (comp99, online vs budget path). The −6 known here (−2 to −10 depending on the 8 unknown-side roots) is larger than that. It is consistent with the systematic mechanism above, not only run-to-run noise.

On the same batched run, adaptive vs full budget on TEST_SHORT is 179 vs 175 known successes. Adaptive stopping itself does not hurt within the batched configuration.

## Conclusion

The batched adaptive S1 on TEST_SHORT is 179 (+15 unverified) against old unbatched 185 (+15 unverified) on identical labels: a small, likely systematic drop. The cause is that the τ = 0.8 rule is evaluated at wall-clock checkpoints under faster search. Not changed, per the freeze. Reported as a limitation of the wall-clock checkpoint semantics of S1.
