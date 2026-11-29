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
- **Baselines.**
  - E-M4M, MO-SeGMan and MS-MCTS at 300 CPU-s. On the 99 composition scenes they ran with a common 12-relocation cap. On the 370 short scenes the sealed R10 runs are reused, which had a 3-relocation cap.
  - REAP (native variable length), DISCO-Grid and NOR-Grid.
  - Every method's plans were re-verified by the same R11_EXT_12 evaluator: X, endpoint Y and continuous replay.

## 2. MIXED-469 (DEV-EXPOSED FIXED BENCHMARK, not independent)

Corrective strata: K1 53, K2 86, K3 102 (TEST_SHORT), plus L_ref 4: 68 and L_ref 5: 31 (BENCH_COMP); 340 in total. The remaining strata are K0 (67) and NONE (62).

**Corrective roots, verified success:**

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
| GA-MCTS vs E-M4M | 148 / 35 | +33.2 pp | 1e-17 |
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

## 3. Resources (A3)

See `RESOURCE_LEDGER.jsonl` and `out/resources_a3.jsonl`. CPU-core-s, GPU-process-s and wall time are reported separately.

## 4. Fresh independent cohort

Assembled at 18:00 IST with the frozen rule. Pending (filled in below).
