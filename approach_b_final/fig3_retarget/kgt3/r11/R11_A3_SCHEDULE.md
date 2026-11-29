# R11 A3 schedule (written 2026-11-29 ~12:05 IST, before any fresh-cohort planner outcome exists)

**Absolute deadline:** final results by 2026-11-30 00:00 IST.
- Experiments stop at 22:00 IST.
- 22:00–24:00 is reserved for aggregation, tables, figures and reports.

## Frozen reduced fresh cohort

This replaces the A2 sizes. The A2 family-hash split rule is kept.

### Long scenes

- **Eligible:** every roster root (pool-A K4 child or pool-B K5 child) derived by the ported K45 derivation from fresh parents:
  - r11g (gvlab) and r11h (gvlab2) K3 parents, plus r11p (Blackwell, which yielded 0);
  - certification complete;
  - root file written, with ledger `utc` ≤ **2026-11-29 18:00 IST (12:30 UTC)**.
- **Target:** 20–30 roots. No cap is applied. If more than 30 qualify, the first 30 by `utc` are taken. No performance-based inclusion.
- **Split:** `int(sha256('R11-A2|'+parent_root_id)) % 5` in {0, 1} → AUDIT; {2, 3, 4} → TEST.

### Short scenes

- **Eligible:**
  - r11s (gvlab; K0..K3 RAW templates, 24 slots per class);
  - r11n (Blackwell; NONE_DENSE_TRIM, 24 slots).
- An eligible root must be accepted by the unchanged generator (it fills its slot), with ledger `utc` ≤ 18:00 IST.
- **Per stratum** (K0, K1, K2, K3, NONE): the first 20 accepted roots by slot order.
- **Target:** 60–100 roots.
- **Split:** `int(sha256('R11-A2S|'+root_id)) % 5` in {0, 1} → AUDIT; else TEST.

### Rules for every fresh root

- Public rows (scene and task only) and private evaluator index are separated at assembly.
- Family / geometry de-duplication against the registry is done by `geom_fp`.
- Fresh outcomes are opened only after all policies are frozen (target freeze 17:30 IST).
- AUDIT and TEST are reported separately, with the achieved n and Wilson / Clopper–Pearson CIs.
- No tuning on either.

## Lanes

| Host | Lanes |
|---|---|
| **gvlab2** (48 threads) | CPUs 8–33: r11h generation (26 workers) → may rise to 32 if temperatures stay < 92 °C. CPUs 34–39: derivation. CPUs 40–43: physical verification / analytical baselines. **CPUs 0–7 + 44–47 always free.** Teammate `cpu_governor.py` / `learned_reap` are untouched. |
| **gvlab** | CPUs 16–23: r11s short generation. CPUs 12–15: r11g derivation. Remaining free lanes (≤ 4): analytical baselines. GPUs are never used (another user). |
| **Blackwell** | GPU + CPUs 8–17: MIXED-469 planning (10 concurrent processes). CPUs 18–21: r11n NONE generation. Later: verification workers on 4–7 / 8–17 once planning finishes. ≥ 4 CPUs free; courtesy thermal watchdog on. |
| **Laptop** | Analysis, statistics, plots, reports. |

## Critical path (measured throughput)

1. **[12:00–~15:30] MIXED-469 budget-only traced planning on Blackwell:** REC-A1, REC-PERM, GA-MCTS at 300 s with corrected search, 10 processes.
   - Measured solo rates: about 107 GPU-s per short root and 213 per long root for the 3 arms.
   - Expected 469 roots ≈ 18–20 GPU-process-h, i.e. about 2.5–3.5 h wall at 10 concurrent processes (GPU-contended; measured at launch: REC 38 s vs 8 s solo).
2. **[12:00–16:30] Stopping-policy development** on STOP_DEV + STOP_CAL_SELECT traces (pilot + Stage 1, 124 corrective roots). Simple models only:
   - global: g(log E, m);
   - REC: calibrated y0, p11 ranking.
   - Operating points come from predeclared objectives (see `R11_POLICY_OBJECTIVES.md`, written before selection).
3. **[16:30–17:30] Policy freeze**, then an ONLINE REC evaluation of the modified admission (REC-CAL arm) on MIXED-469 and the fresh cohort. The GA-MCTS adaptive stop is applied online-equivalently by truncating the logged path at the first stop event (the search path is identical up to the stop).
4. **[15:30–20:30] Verification** of sealed MIXED-469 plans (final + stop points), using R11_EXT_12 on Blackwell + gvlab2 CPUs 40–43.
5. **[from 12:30] Baselines:**
   - re-use the sealed R10 TEST_SHORT_3D baseline predictions (exact contract) and the R8A / BENCH_COMP baselines where configs are identical;
   - run new native variable-length runs only where an adapter supports it within the time budget;
   - otherwise report the native limits.
6. **[18:00–21:30] Fresh cohort:** assembly at 18:00, then planning with the frozen policies (Blackwell), then verification.
7. **[22:00] Experiments stop.** Aggregation follows.

**Generation is never on the critical path.** A small K6 / K9 stress test runs only on spare lanes and is reported separately.
