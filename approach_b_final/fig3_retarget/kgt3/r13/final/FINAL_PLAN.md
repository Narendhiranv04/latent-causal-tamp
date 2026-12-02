# R13 final batched evaluation (FINAL_DIRECTIVE §1–§3): plan of record (written before any result)

**§1 Freeze.** The methodology is frozen as follows:
- adaptive termination S1: G-CAL τ = 0.8 at checkpoints {1, 2, 5, 10, 20, 30, 60, 120, 180} s, using the R11 policy freeze (sha e67f4275…);
- H_max = 12 and exact chunk DP ≤ 8, with pwfix and the K ≤ 3 production floor, all as in A3;
- the R10 models (X d601b07d…, cVAE 4ea33f79…, base d9f482ef…);
- **batched X scoring (bscore) adopted**. R13-CONV is not adopted.

No change is made to models, proposals, X/Y, energy, chunking, DP or MCTS.

**§2 Cohort.** The 340 paper scenes:
- TEST_SHORT corrective, 241 roots (`TEST_SHORT_241_roots.json`, from the R12 registry: K1 53, K2 86, K3 102);
- BENCH_COMP, 99 roots.

Public rows are taken from `PUBLIC_mixed469.jsonl`. They are byte-identical to the R12 `PUBLIC_test370.jsonl` rows.

**§2 Arms.** All arms run online and independently, so no replay is needed. Every arm runs with seed 0 under the R11 pilot.py harness, through `plan_r13.py` with `R13_BSCORE=1`:

| Arm | Panels |
|---|---|
| GA-MCTS-ADAPT (S1) | (c) Ours, (e) |
| GA-MCTS (full budget, adaptive termination off) | (e) |
| REC-PERM (recursive; algorithm unchanged, re-run with the same batched scoring and protocol) | (e) |

**Compute.**
- **Planners:** 4 fixed, Blackwell RTX PRO 5000 on CPUs 20–23, one thread each, no other GPU process. CPU load is high from DISCO's CPU-only jobs; this is recorded in `monitor.log` every 60 s.
- **Arm order:** rotated per root by pilot.py.
- **Timing:** 300 s per run, deadline inclusive.
- **Verification:** the R11_EXT_12 verifier via the R12 inbox (`pred_extra/r13_final/`). Jobs are deduplicated by exact (root, ordered names, bounds) key.
- **Launch:** 2026-12-02 09:41 UTC (15:11 IST), process group 3069939, output in `~/r13/final/run/`.

**Fields per run.**
- From pilot.py: wall (planning only, excluding verification), stop reason, n_evals (assignment evaluations; all distinct for MCTS), counters (x_unique / y_unique / forwards), the `stop_event` and stop checks (threshold attainment), and the floor.
- t_incumbent: the first time the returned plan was published.
- K stratum, from the registry.
- Online motion-planner calls = 0. The planner reads public rows only; this is audited with `OPEN_AUDIT_*`. Physics queries happen only in final verification.

**Old results.** The unbatched A3 / R12 results stay historical diagnostics and are never mixed with these timings.
