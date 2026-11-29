# R11 final report: statistically justified stopping for variable-horizon LEGOLAS (A3 deadline version)

Branch `naren/r11-adaptive-termination`. Never merged. Results fall into three classes, reported separately:

| Class | Scenes | Exposure |
|---|---|---|
| **DEV / CAL** | STOP_DEV | VAL bucket exposed to R10 model selection; DEV exposed |
| **DEV-EXPOSED FIXED BENCHMARK** | MIXED-469 = TEST_SHORT_3D 370 + BENCH_COMP_3D 99 | outcomes viewed historically |
| **INDEPENDENT FRESH** | AUDIT and TEST (section 4) | fresh, held out from all selection |

## 1. What was done

- **Pilot and Stage 1:** see `R11_PILOT_REPORT.md` and `R11_STAGE1_REPORT.md`.
- **Corrected GA-MCTS.** A progressive-widening dead-selection defect was found and fixed. The 99-scene comparison was rerun with 3 seeds. The fix improves anytime performance, not full-budget runtime.
- **Separate 12-relocation evaluator** (R11_EXT_12). Parity with the old contract is 48/48 jobs. One genuine verified 7-relocation repair exists (`R11_RECONCILIATION.md`).
- **Exact chunk DP through m = 8.** The beam fallback for m > 8 was never invoked (H_eff ≤ 8 on every scene).
- **Policies frozen before any MIXED or fresh outcome** (`R11_POLICY_FREEZE.json`, `R11_POLICY_REPORT.md`):
  - G-CAL: τ = 0.8;
  - strict short-only G-SHORT: τ = 0.9;
  - REC-CAL: θ = 0.8.
- **Online evaluation on MIXED-469** of GA-MCTS-ADAPT and REC-CAL, plus budget-only GA-MCTS, REC-A1 and REC-PERM. Same-path G-CAL and G-SHORT truncations are reported as diagnostics.
- **Baselines (audited; see `BASELINE_AUDIT_REPORT.md` on `naren/r11-baseline-audit`).**
  - **Analytical E-M4M, MO-SeGMan, MS-MCTS (300 CPU-s).** The original R11 runs were *effectively capped at 3 relocations* (D1): `R11_KMAX=12` reached the planners' contract, but the inherited DISCO RepairEnv validator (`disco_grid/data.py:214`, `length_gt_3`) rejected every 4th+ move. The original BENCH_COMP / fresh-long rows are INVALID (D1) and kept only in Appendix A. They are replaced by the corrected cap-12 rerun on the 117 long roots (frozen protocol, same R11_EXT_12 verifier): **E-M4M 22/117 (orig 14), MO-SeGMan 4/117 (3), MS-MCTS 8/117 (1)**. On the 370 short scenes the sealed R10 runs are reused; their cap 3 was effective and matches the reference length ≤ 3.
  - **DISCO-Grid and NOR-Grid.** The K ≤ 3 limit was a restriction of OUR adaptation (depth 3 hard-wired), not a property of the original methods (D2). Experiment A uses the frozen K ≤ 3 checkpoints with H = 12 inference: **DISCO s0/s1/s2 6/7/6 of 117, NOR 2/117**. Experiment B (retrained on independent K ≥ 4 data) is pending (~12:00).
  - **REAP:** natively variable-length; **29/117** (23 comp + 6 fresh long, after the D3 conversion fix).
  - Every method's plans were re-verified by the same R11_EXT_12 evaluator (X, endpoint Y, continuous replay). Budgets differ and are reported separately (CPU-s for baselines; GPU-process wall for ours).

## 2. MIXED-469 (DEV-EXPOSED FIXED BENCHMARK, not independent)

Corrective strata: K1 53, K2 86, K3 102 (TEST_SHORT), plus L_ref 4: 68 and L_ref 5: 31 (BENCH_COMP); 340 in total. The remaining strata are K0 (67) and NONE (62).

**Corrective roots, verified success:**

Baseline rows here are the ORIGINAL adapters. Analytical L4/L5 cells are INVALID (D1, effective cap 3). DISCO/NOR are H = 3 (our adaptation restriction). For the long roots, use Table I(b) in section 3b, which has the corrected rows.

| Method | Success / 340 | 95 % Wilson CI | K1 / K2 / K3 | L4 / L5 | Mean / median / p90 planning wall (s) |
|---|---|---|---|---|---|
| GA-MCTS budget-only (300 s) | 256 | .70–.80 | 35 / 74 / 81 | 50 / 16 | 132.9 / 44.7 / 295.0 |
| **GA-MCTS-ADAPT (online, G-CAL τ = .8)** | **264** | .73–.82 | 35 / 76 / 88 | 51 / 14 | **89.2 / 1.5 / 295.0** |
| REC-A1 | 245 | .67–.77 | 32 / 74 / 86 | 41 / 12 | 8.4 / 2.9 / 25.4 |
| REC-PERM | 254 | .70–.79 | 31 / 75 / 88 | 50 / 10 | 6.7 / 4.7 / 14.8 |
| REC-CAL (online) | 239 | .65–.75 | 32 / 77 / 89 | **30** / 11 | 5.3 / 2.0 / 16.3 |
| REAP | 145 | .38–.48 | 48 / 49 / 25 | 16 / 7 | (native, CPU) |
| E-M4M (300 CPU-s) | 143 | .37–.47 | 46 / 55 / 29 | 10 / 3 | CPU budget |
| MS-MCTS | 87 | .21–.30 | 41 / 29 / 16 | 1 / 0 | CPU budget |
| DISCO-Grid s0 | 84 | .20–.30 | 28 / 29 / 26 | 1 / 0 | ms |
| MO-SeGMan | 73 | .17–.26 | 40 / 29 / 2 | 2 / 0 | CPU budget |
| NOR-Grid | 41 | .09–.16 | 18 / 19 / 2 | 2 / 0 | ms |

**Paired comparisons** (corrective roots, exact sign test):

| Comparison | Gains / losses | Difference | p |
|---|---|---|---|
| GA-MCTS-ADAPT vs budget-only GA-MCTS | 13 / 5 | +2.35 pp | .10 |
| REC-CAL vs REC-A1 | 12 / 18 | −1.8 pp | .36 |
| REC-CAL vs REC-PERM | 14 / 29 | −4.4 pp | .03 |
| GA-MCTS vs E-M4M (original adapter; L4/L5 INVALID, see Table I(b)) | 148 / 35 | +33.2 pp | 1e-17 |
| GA-MCTS vs REAP | 145 / 34 | +32.7 pp | 2e-17 |

Online GA-MCTS-ADAPT stopped early on 150 roots. 19 of those stopped incumbents failed. No net success was lost versus budget-only (the difference is +8 roots). Mean planning time fell by 33 %.

**Same-path diagnostics:**

| Arm | Success / 340 | Mean wall (s) | Note |
|---|---|---|---|
| GA-MCTS + G-CAL | 264 | 92.3 | |
| GA-MCTS + G-SHORT (strict short-only) | 259 | 89.2 | |
| REC-A1 + G-CAL | 247 | — | |
| REC-PERM + G-CAL | 255 | — | |

- On NONE roots (historical ≤ 3-action no-witness), GA-MCTS / ADAPT found verified repairs on 9 / 10, REC-A1 on 4, REC-CAL on 5, and REC-PERM on 2.
- On K0 roots, all of our planners return NOOP or a valid result on 66 / 67.

**What this supports (exposed benchmark):**
- **Global calibrated termination for GA-MCTS works:** online, no success loss, 33 % lower mean planning time.
- **The REC-CAL local-sufficiency policy is NOT supported.** It loses long-horizon (L4) successes.
  - It stops prerequisite discovery when the calibrated temporary-task feasibility is high, but that local feasibility does not translate into a complete-repair success.
  - REC-A1 and REC-PERM remain the reference.

## 3. Fresh independent cohort (INDEPENDENT FRESH)

Final cohort (amendment `R11_A3_COHORT_AMENDMENT.md`, committed before any fresh outcome): 118 roots = 18 long (L4 12 / L5 6) + 100 short, split by family hash into AUDIT (49) and TEST (69); 1 wave-1 short root excluded by the slot-order rule (never evaluated). Frozen policies, no tuning. Corrective = K1–K3 + L4/L5. Small n: wide CIs; no paired difference among our arms is significant.

**TEST (corrective n = 48: short 36, long 12):**

| Method | Corrective | 95 % CI | Short K1–K3 (/36) | Long L4+L5 (/12) | Mean wall (s) |
|---|---|---|---|---|---|
| GA-MCTS budget-only | 38 | .66–.88 | 29 | 9 (6/9, 3/3) | 96.7 |
| **GA-MCTS-ADAPT (online)** | **40** | .70–.91 | 30 | 10 (7/9, 3/3) | 84.5 |
| REC-A1 | 33 | .55–.80 | 29 | 4 (4/9, 0/3) | 5.9 |
| REC-PERM | 38 | .66–.88 | 28 | 10 (8/9, 2/3) | 5.1 |
| REC-CAL (online) | 35 | .59–.83 | 29 | 6 (6/9, 0/3) | 4.2 |
| E-M4M † | 26 | .40–.67 | 25 | 1 | CPU |
| MO-SeGMan † | 22 | .33–.60 | 21 | 1 | CPU |
| MS-MCTS † | 19 | .27–.54 | 19 | 0 | CPU |
| DISCO-Grid ‡ | 15 | .20–.45 | 14 | 1 | ms |
| NOR-Grid ‡ | 14 | .18–.43 | 14 | 0 | ms |

**AUDIT (corrective n = 30: short 24, long 6):** GA-MCTS 25 (.66–.93; long 2/6), GA-MCTS-ADAPT 26 (.70–.95; long 3/6), REC-A1 26 (long 3/6), REC-PERM 26 (long 3/6), REC-CAL 26 (long 3/6); E-M4M† 20, MO-SeGMan† 16, MS-MCTS† 15, DISCO‡ 10, NOR‡ 7 (all baselines 0/6 long).

† Original adapter: short-root cells are valid (cap 3 is at least the reference length); long-root cells are INVALID (D1). Corrected long-root results are in Table I(b). ‡ H = 3, a restriction of our adaptation (not native); the H = 12 rows are in Table I(b). Paired (TEST): ADAPT vs budget-only +2/−0 (p = .5); REC-CAL vs REC-PERM +1/−4 (p = .38); REC-CAL vs REC-A1 +3/−1 (p = .63).

**Fresh conclusions:** consistent with MIXED. Online GA-MCTS-ADAPT loses no successes and cuts mean planning time ~13–24 %. REC-CAL is not better than REC-PERM. Neither difference is statistically established at this n.

## 3b. Table I(b): all methods on the same 117 long roots (BENCH_COMP 99 + fresh long 18)

Generated by `table_117.py` from registries only:
- ours: sealed MIXED and FRESH per-root records;
- baselines: `AGG_117.json` from the audit branch.

The table is also written to `reports/a3_tables/TABLE_I_b_117.{md,json}`. Columns: (1) original adapters; (2) corrected / variable-H without retraining; (3) Exp B retrained, pending. To fill column 3, rerun `table_117.py` with the updated `AGG_117.json`.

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
| REAP (native var.-len.) | 3 Exp B retrained | pending (~12:00) | pending | pending | — | — |
| DISCO-Grid s0 | 1 original (H=3, our restriction) | 1/99 [0.00, 0.06] | 1/18 [0.01, 0.26] | 2/117 [0.01, 0.06] | <1 | CPU only |
| DISCO-Grid s0 | 2 Exp A H=12 | 5/99 [0.02, 0.11] | 1/18 [0.01, 0.26] | 6/117 [0.02, 0.11] | <1 | CPU only |
| DISCO-Grid s0 | 3 Exp B retrained | pending (~12:00) | pending | pending | — | — |
| DISCO-Grid s1 | 2 Exp A H=12 | 7/99 [0.04, 0.14] | 0/18 [0.00, 0.18] | 7/117 [0.03, 0.12] | <1 | CPU only |
| DISCO-Grid s1 | 3 Exp B retrained | pending (~12:00) | pending | pending | — | — |
| DISCO-Grid s2 | 2 Exp A H=12 | 4/99 [0.02, 0.10] | 2/18 [0.03, 0.33] | 6/117 [0.02, 0.11] | <1 | CPU only |
| DISCO-Grid s2 | 3 Exp B retrained | pending (~12:00) | pending | pending | — | — |
| NOR-Grid | 1 original (H=3, our restriction) | 2/99 [0.01, 0.07] | 0/18 [0.00, 0.18] | 2/117 [0.01, 0.06] | <1 | CPU only |
| NOR-Grid | 2 Exp A H=12 | 2/99 [0.01, 0.07] | 0/18 [0.00, 0.18] | 2/117 [0.01, 0.06] | <1 | CPU only |
| NOR-Grid | 3 Exp B retrained | pending (~12:00) | pending | pending | — | — |

Verified success under the same R11_EXT_12 evaluator (X + endpoint Y + continuous replay) on the same 117 long roots. Ours: sealed MIXED / FRESH per-root outcomes (GPU planning process + CPU; per-root CPU-s not instrumented, aggregate in out/resources_a3.jsonl). Analytical baselines: 300 CPU-s budget, one core, physics included. Column 1 analytical = INVALID (D1: inherited disco_grid/data.py:214 length_gt_3 made the declared cap 12 an effective cap 3). DISCO / NOR column 1 = H = 3, a restriction of OUR adaptation (not native); column 2 = frozen K<=3 checkpoints with H = 12 inference (Exp A, no retraining). fresh18 = 6 AUDIT + 12 TEST long roots.

**Reading.**
- On the same 117 long roots, GA-MCTS-ADAPT 78/117 [.58, .75] and GA-MCTS 77/117 are well above the best corrected baseline, REAP at 29/117 [.18, .33]. Corrected E-M4M reaches 22/117.
- The Wilson intervals do not overlap.
- Budgets are not interchangeable: ours uses a GPU process with up to 300 s wall; the analytical baselines get 300 CPU-s on one core, physics included.
- Exp B is still pending.

## 4. Resources (A3)

- Blackwell planning: 38.2 GPU-process-h, 51.2 CPU-h (`out/resources_a3.jsonl`), plus fresh verification (229 jobs, 16 workers, ~13 min).
- gvlab2 baselines + baseline verification: ~17 CPU-h of verification, plus baseline runs.
- gvlab generation + derivation: ~20 CPU-h for derivation, plus generation.

## 5. Limitations

- Baselines are adapted to our monotone pick-and-place contract, so native success is not measurable here.
- Analytical planners remain budget-bound at 300 CPU-s.
- Exp B (retrained DISCO, NOR and REAP) is pending.
- The fresh-cohort baseline rows use the original adapters; their long-root cells are INVALID (D1), and the corrected long results are in Table I(b).
- Fresh n is small (12 long TEST roots).
- MIXED is dev-exposed.
- REAP was not run on fresh.

## Appendix A. Original analytical / learned baseline rows on the long roots

These rows are kept for the record only. The analytical rows are INVALID (D1). The DISCO/NOR rows are H = 3, a restriction of our adaptation (D2).

| Method | comp99 | fresh18 | all 117 | Status |
|---|---|---|---|---|
| E-M4M | 13 | 1 | 14 | INVALID (D1) |
| MO-SeGMan | 2 | 1 | 3 | INVALID (D1) |
| MS-MCTS | 1 | 0 | 1 | INVALID (D1) |
| DISCO-Grid s0 (H = 3) | 1 | 1 | 2 | adaptation restriction (D2) |
| NOR-Grid (H = 3) | 2 | 0 | 2 | adaptation restriction (D2) |
| REAP | 23 | not converted (D3) | — | fresh conversion bug, fixed |
