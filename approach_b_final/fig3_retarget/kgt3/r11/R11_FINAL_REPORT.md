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
- **Baselines (PROVISIONAL — PENDING BASELINE AUDIT; no superiority claim is made).**
  - **Analytical E-M4M, MO-SeGMan, MS-MCTS (300 CPU-s): effectively capped at 3 relocations.** R11 declared `R11_KMAX=12`, but the inherited DISCO RepairEnv validator (`disco_grid/data.py:214`, `length_gt_3`) silently rejected every 4th+ move (56/99 E-M4M and 53/99 MS-MCTS BENCH_COMP roots hit INELIGIBLE rejections). Their **BENCH_COMP (L4/L5) and fresh-long results are INVALID** pending a corrected rerun, which the audit agent is doing on `naren/r11-baseline-audit`. On the 370 short scenes the sealed R10 runs (≤3 cap by design) are reused. Original results are preserved unchanged below.
  - **DISCO-Grid and NOR-Grid: native K ≤ 3 by architecture** (cannot represent L4/L5 repairs).
  - **REAP:** natively variable-length (not run on the fresh cohort).
  - Every method's plans were re-verified by the same R11_EXT_12 evaluator: X, endpoint Y and continuous replay.

## 2. MIXED-469 (DEV-EXPOSED FIXED BENCHMARK, not independent)

Corrective strata: K1 53, K2 86, K3 102 (TEST_SHORT), plus L_ref 4: 68 and L_ref 5: 31 (BENCH_COMP); 340 in total. The remaining strata are K0 (67) and NONE (62).

**Corrective roots, verified success:**

Baseline rows: PROVISIONAL; analytical L4/L5 INVALID (effective cap 3); DISCO/NOR native K ≤ 3.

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
| GA-MCTS vs E-M4M (PROVISIONAL, E-M4M L4/L5 INVALID) | 148 / 35 | +33.2 pp | 1e-17 |
| GA-MCTS vs REAP (PROVISIONAL) | 145 / 34 | +32.7 pp | 2e-17 |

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

† PROVISIONAL; long-root results INVALID (effective cap 3). ‡ native K ≤ 3. Paired (TEST): ADAPT vs budget-only +2/−0 (p = .5); REC-CAL vs REC-PERM +1/−4 (p = .38); REC-CAL vs REC-A1 +3/−1 (p = .63).

**Fresh conclusions:** consistent with MIXED. Online GA-MCTS-ADAPT loses no successes and cuts mean planning time ~13–24 %. REC-CAL is not better than REC-PERM. Neither difference is statistically established at this n.

### Corrected analytical-baseline rows (corrected rerun pending)

Rows for E-M4M, MO-SeGMan and MS-MCTS, with the real 12-relocation cap, will be dropped in from the registry. To regenerate the tables, add arms `BL:em4m_fix`, `BL:mosegman_fix` and `BL:msmcts_fix` to the MIXED/FRESH registry JSONs and rerun `tables_figs.py`. That script prints any arm in its ORDER list that is present in the registry.

| Method | MIXED corrective /340 | Fresh TEST /48 | Fresh AUDIT /30 |
|---|---|---|---|
| E-M4M (corrected) | corrected rerun pending | corrected rerun pending | corrected rerun pending |
| MO-SeGMan (corrected) | corrected rerun pending | corrected rerun pending | corrected rerun pending |
| MS-MCTS (corrected) | corrected rerun pending | corrected rerun pending | corrected rerun pending |

## 4. Resources (A3)

- Blackwell planning: 38.2 GPU-process-h, 51.2 CPU-h (`out/resources_a3.jsonl`), plus fresh verification (229 jobs, 16 workers, ~13 min).
- gvlab2 baselines + baseline verification: ~17 CPU-h of verification, plus baseline runs.
- gvlab generation + derivation: ~20 CPU-h for derivation, plus generation.

## 5. Limitations

- External-baseline comparisons are PROVISIONAL; analytical long-horizon results are invalid until the audit rerun.
- Fresh n is small (12 long TEST roots).
- MIXED is dev-exposed.
- REAP was not run on fresh.
