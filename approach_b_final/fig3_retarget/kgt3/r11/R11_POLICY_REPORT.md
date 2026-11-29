# R11 policy report: frozen stopping policies (A3)

- Freeze file: `R11_POLICY_FREEZE.json`, committed in `1b99e5baf3` before any MIXED or fresh outcome existed.
- Objectives: `R11_POLICY_OBJECTIVES.md`, predeclared before selection.
- Fitting data: STOP_DEV only (pilot + Stage 1, corrected search): 124 corrective roots, 1,025 distinct verified incumbents, 742 matched local Y0 labels.
- The VAL STOP_DEV bucket was exposed to R10 model selection, and DEV is outcome-exposed.
- STOP_CAL_SELECT traces were not produced because of the A3 deadline. This is a declared deviation.

## Frozen models

| Policy | Model | Fit set | Operating point (predeclared rule) |
|---|---|---|---|
| **G-CAL** (long-aware global reliability) | p = σ(a + b·log(E + 1e-3) + c·m + d·[m ≥ 6]) | all lengths | τ = 0.8 for GA-MCTS, REC-A1 and REC-PERM |
| **G-SHORT** (strict short-only control) | p = σ(a + b·log(E + 1e-3)) | m ≤ 3 only | τ = 0.9 |
| **REC-CAL** (local sufficiency) | q = σ(α + β·logit(y0)) | 742 matched temporary tasks | θ = 0.8 |

Selection evidence, all leave-one-root-out (LORO):
- **G-CAL:** at τ = 0.8, GA-MCTS accepts 69 of 124 roots with 2 failures among accepted (2.9 %) and 0 success lost. τ = 0.7 fails the ≤ 5 % false-stop criterion.
- **G-SHORT:** at τ = 0.9, 69 accepted with 2 failures.
- **REC-CAL:** false local sufficiency is 8.4 % among 429 temporary tasks with q ≥ 0.8.
- **Futility stopping:** not supported, so not used. Search runs to the budget when reliability stays low.

## Algorithms (pseudocode)

```
GLOBAL STOP (GA-MCTS-ADAPT; REC + G-CAL)                     # online; public inputs + frozen model outputs only
  incumbent <- floor K<=3 candidate (if any)
  for each search batch:
      evaluate assignments (exact grouped DP for m <= 8, declared beam above)
      update incumbent <- argmin (E, length, chunks)
      if elapsed crossed a checkpoint t in {1,2,5,10,20,30,60,120,180,300} s:
          p <- G-CAL(E_incumbent, m_incumbent)
          if p >= tau: return incumbent  [reason ADAPTIVE_STOP, reliability p]
  return incumbent at budget / exhaustion  [reason BUDGET or EXHAUSTED]   # budget-only fallback, no futility stop

REC-CAL local step (parent action a on hypothetical scene S, temporary task "pick A, place at d")
  y0 <- frozen temporary no-op pY(S, task);  q <- Y0-CAL(y0)
  if q >= theta: keep a with NO prerequisite expansion           [LOCAL_SUFFICIENT]
  else:
      score every legal enabling group g (1..3 actions): p11(g | S, task), pY_C(g)
      admit the top repairs_per_action groups by p11 (+1 highest-pY_C group); NO fixed dY margin
      recurse on each admitted enabler (depth / room / readout caps unchanged)
  the no-extra-action alternative is always retained; complete candidates -> fixed-order chunk DP -> global selection / stop
```

Every stop decision logs a reason code, the elapsed time, the returned length, the reliability p and the incumbent.

## Evaluation plan (A3)

- **MIXED-469** (dev-exposed fixed benchmark):
  - online GA-MCTS-ADAPT and REC-CAL vs budget-only GA-MCTS, REC-A1 and REC-PERM;
  - same-path G-CAL and G-SHORT truncations as diagnostics;
  - baselines.
- **Fresh cohort** (independent): AUDIT and TEST reported separately, with no tuning on either.

## Limitations

- The calibration is fit on exposed development data. Any risk bound holds only within that support.
- Length ≥ 7 is barely represented: 25 incumbents, 1 success.
- No CAL_SELECT / CAL_AUDIT VAL traces exist because of the deadline. The independent check is the fresh AUDIT cohort.
