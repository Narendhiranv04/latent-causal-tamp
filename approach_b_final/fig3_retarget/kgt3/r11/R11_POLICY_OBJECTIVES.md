# R11 predeclared policy-selection objectives (written 2026-11-29 ~12:20 IST, before any operating point is selected)

## Data

- **Fitting and selection data:** STOP_DEV only, with corrected search.
  - Pilot: 20 DEV + 16 VAL roots.
  - Stage 1: 119 VAL STOP_DEV-bucket roots.
  - In total: 124 corrective roots plus NOOP roots.
- **STOP_CAL_SELECT traces were not produced.** The A3 deadline means the GPU is used for MIXED-469 instead. This is a declared deviation.
- **Never used for selection:**
  - MIXED-469 (dev-exposed fixed benchmark);
  - the fresh AUDIT / TEST cohort.

## Candidate families (simple only)

| Name | Definition |
|---|---|
| G-CAL | p = logistic(a + b·log(E + 1e-3) + c·m + d·[m ≥ 6]), fit on every distinct verified incumbent (all lengths). |
| G-SHORT (strict short-only control) | p = logistic(a + b·log(E + 1e-3)), fit only on incumbents with m ≤ 3. Applied unchanged to all lengths. Length is out of support for m > 3; this is reported, not fixed. |
| Stop rule (GA-MCTS and REC) | Return the incumbent at the first checkpoint (1, 2, 5, 10, 20, 30, 60, 120, 180, 300 s) where p ≥ τ. Otherwise run to budget (budget-only fallback). **No futility stop**: unsupported, left as future work. |
| REC-CAL (online, changes the search path) | Local sufficiency: if the calibrated temporary-task feasibility q = logistic(α + β·logit(y0)) ≥ θ, the parent's branch gets no prerequisite expansion. Otherwise enabling groups are admitted by joint temporary p11 rank (top `repairs_per_action` by p11 + 1 high-pY extra), with no ΔY margin. |

## Selection objectives, fixed now

| Parameter | Rule (LORO / leave-one-root-out on STOP_DEV) | Grid | If no candidate qualifies |
|---|---|---|---|
| τ for G-CAL and G-SHORT, per planner | Smallest τ such that (i) loss of verified success vs the budget-only final ≤ 1 % of corrective roots, and (ii) accepted-stop failure rate ≤ 5 % | τ ∈ {.5, .6, .7, .8, .9, .95} | Budget-only |
| θ for REC-CAL | Smallest θ such that, among temporary tasks with q ≥ θ, the physically infeasible parent rate (false local sufficiency) ≤ 10 % | θ ∈ {.5, .6, .7, .8, .9, .95} | θ = 1 (no local stop) |

- **Secondary objective,** reported only and never used to choose: median planning-time saved, and model readouts saved.
- **Primary online comparisons** (all paired, same planner, same budget):
  - adaptive vs budget-only on success, coverage, false stop, rescue / harm, abstention, latency and model calls;
  - REC-CAL vs REC-A1 and REC-PERM.
- **If an online result shows a success loss, it is reported as such.** No re-selection on MIXED or fresh data.
