# R10: final dataset release, clean training and unified evaluation (consolidated)

- **Branch:** `naren/rss27-fig3-retarget-home`; final results commit `12f54e45cc` and its descendants.
- **Host:** every computation ran on **gvlab2** (RTX 5090, Threadripper 7960X). Other hosts were used only for sha256-verified copies of existing files.
- **Results files:** every number below comes from the raw records in the results registry: `agg/short3d_r10u.json`, `agg/short3d_r10t.json`, `agg/short2d_r10u.json`, `agg/comp3d.json`, `feas/FEAS_INDEPENDENT.json`. Each registry cell names its results file and sha256.
- **Freezes:** the protocol was frozen before any new TEST outcome (`R10_PROTOCOL_FREEZE.json` sha 1d0a40e4…, commit f015efa9b9). Models are frozen in `R10_MODEL_FREEZE.json`, the dataset in `release/R10_DATASET_SEAL.json` (a537366e…).

## Task status

| Task | Status | Result / reason |
|---|---|---|
| R10.0 dataset release | **CORRECTED, PASS-WITH-QUALIFICATIONS** | 2D cross-split duplicates and lineage twins quarantined. Local labels re-assigned by parent family. 18 contradictory duplicate labels dropped. Q2 restricted to canonical TRAIN/VAL. Original TEST is held out from all training and selection, but its outcomes were viewed historically (V3-6, V3.1-4, V3.2 E6, DISCO, K≤3 ablation), so it is **not blind**. A blind top-up was not affordable (~200 CPU-h before evaluation) |
| R10.1 audit | **CORRECTED** | R9 composition recount reproduced exactly. Planner public/private co-loading fixed and tested. Clean-model loading now fails closed (cVAE, scalers, hashes). Lineage defect found: R8A's flow-matching control came from another lineage (now retrained). Y-only empty-sequence bug caught in smoke tests before sealing |
| R10.2 clean training | **COMPLETE** | All components retrained from scratch on canonical TRAIN/VAL, seeds 0–2. Selection is VAL-only: 3D G1 s2 + cVAE s1; 2D G1 s2 + cVAE s2 (2D seeds differ from R7) |
| R10.9 short horizon (2D + 3D) | **COMPLETE** | 22 arms (2D) and 25 arms (3D) on the canonical union of TEST and V3.4. 0 UNKNOWN |
| R10.3 Y-only | **COMPLETE-POSITIVE for X** | Large losses without X; see below |
| R10.4 baselines (3D) | **COMPLETE** | E-M4M, MO-SeGMan, MS-MCTS (300 CPU-s and the 60 s cut), REAP (faithful teammate 12 h model, contract-scored), DISCO-Grid s0–s2, NOR-Grid |
| R10.5 independent feasibility | **COMPLETE** | 319 fresh certified-label scenes, plus 28 UNKNOWN reported separately |
| R10.6 task and seed robustness | **PARTIAL** | Short horizon: task conditioning, alternate feasibility bundles and full seed bundles all done (3D), the latter except 2D SEED0/1. Composition: no-task done; seed and alternate-bundle composition runs **BLOCKED by the GPU budget** |
| R10.7 CR composition | **COMPLETE** | CR-derived proposals in REC and GA (count-matched CR4/CR8 modes) |
| R10.10 composition | **COMPLETE** (native, G0, Y-only, no-task, CR) | Proposal-mode-matched diagnostic **BLOCKED by the GPU budget** |

## (a) Short horizon on the primary TEST_SHORT roster (task success on K1–K3 roots; paired Δ vs FINAL; Holm-corrected p)

| Arm | 3D (n = 241) | Δ | 2D (n = 398) | Δ |
|---|---|---|---|---|
| **FINAL** | **197 (81.7%)** | — | **237 (59.5%)** | — |
| B0, historical production (qualified) | 198 | +0.4 | 214 | −5.8 (n.s.) |
| No X/Y coupling | 189 | −3.3 | 216 | −5.3 (n.s.) |
| Order-invariant X | 166 | **−12.9** | 191 | **−11.6** |
| Direct Z | 183 | −5.8 | 212 | −6.3; abstains correctly on only 12/146 (3D: 27/62) |
| **Y-only** (same pool, pY ranking) | 111 | **−35.7** | 169 | **−17.1** |
| Y-only, VAL-calibrated operating point | 112 | **−35.3** | 169 | **−17.1** |
| Uniform proposals | 156 | **−17.0** | 170 | **−16.8** |
| Flow-matching proposals | 192 | −2.1 | 222 | −3.8 |
| No task conditioning | 194 | −1.2 | 246 | +2.3 |
| Top-1 destination | 149 | **−19.9** | 139 | **−24.6** |
| Single candidate | 32 | **−68.5** | 48 | **−47.5** |
| CR cVAE alone | 125 | **−29.9** | 179 | **−14.6** |
| CR pool + our X/Y | 205 | +3.3 | 230 | −1.8 |
| Factorized pool, count-matched (FC4) | 191 | −2.5 | 170 | **−16.8** |
| Representation A1 / M1 / G0 | 191 / 183 / 192 | −2.5 / −5.8 / −2.1 | 215 / 215 / 242 | **−5.5 / −5.5** / +1.3 |
| Alternate feasibility bundles X0 / X1 | 200 / 214 | +1.2 / +7.1 | 230 / 238 | −1.8 / +0.3 |
| Full seed bundles s0 / s1 / s2 | 206 / 214 / 196 | +3.7 / +7.1 / −0.4 | not run (budget) | |

**Diagnostics:**
- Rank-only on corrective roots: FINAL 215 / 242 against Y-only 121 / 171 (3D / 2D).
- All the 3D and 2D benchmark rows (V3.4) and the pooled descriptive union are in the agg files. The pattern is identical; 3D benchmark FINAL is 79.9%.

**Readings:**
- **X reasoning is necessary.** Removing it costs 35.7 pp in 3D and 17.1 pp in 2D, and VAL calibration does not rescue Y-only.
- Order sensitivity, learned proposals, multiple destinations and pool search all matter in both domains.
- **Not established:**
  - X/Y coupling;
  - task conditioning;
  - cVAE over flow matching (only 2D trends);
  - factorized generation, since CR + our X/Y is on par with FINAL.

## (b) 3D rearrangement baselines on TEST_SHORT_3D (241 corrective roots; same teacher; no oracle K)

| Method | Task success | NOOP (67) | ABSTAIN (62) | Planning cost |
|---|---|---|---|---|
| **FINAL** | **197 (81.7%)** | 61 | 46 | GPU, median 0.3 s per root (gvlab2 under load) |
| E-M4M | 130 (53.9%) | 65 | 62 | 300 CPU-s budget (60 s cut: 19) |
| REAP, 12 h model | 121 (50.2%) | 67 | 62 | 48 plans violate our contract (>3 moves / move-twice / occupied destination), scored as failures; ~150–200 s per root, CPU |
| MS-MCTS | 86 (35.7%) | 66 | 62 | 300 CPU-s (60 s cut: 25) |
| DISCO-Grid s0 / s1 / s2 | 83 / 82 / 83 | 21 / 19 / 18 | 0 | 9–14 ms (measured under host load) |
| MO-SeGMan | 71 (29.5%) | 65 | 62 | 300 CPU-s (60 s cut: 7) |
| NOR-Grid | 39 (16.2%) | 51 | 62 | 67 ms |

- All Δ vs FINAL are significant after Holm.
- **Timing qualification:** the learned-baseline and FINAL latencies were measured while gvlab2 carried other R10 load. A quiet-host re-timing was **not done**. The analytical columns are CPU-s budgets, not latencies.

## (c) Independent 3D initial-target feasibility (TEST_FEAS_3D: 319 certified scenes, 113 positive / 206 negative, 137 templates; threshold 0.5)

| Method | TP / FP / TN / FN | TPR | TNR | AUROC [95% CI] | AUPRC | ECE |
|---|---|---|---|---|---|---|
| **PIGINet** | 105 / 17 / 189 / 8 | .929 | .917 | **.974** [.948, .991] | .967 | .067 |
| Ours (final Y) | 107 / 33 / 173 / 6 | **.947** | .840 | .963 [.938, .982] | .947 | .093 |
| GRN | 96 / 19 / 187 / 17 | .850 | .908 | .949 [.921, .972] | .924 | .043 |
| SCNet | 91 / 15 / 191 / 22 | .805 | **.927** | .945 [.912, .969] | .917 | .103 |

- The scenes were generated fresh from original-TEST templates in namespace r10f. No predictor trained or selected on these templates (the V4 split equals our original split).
- Scores were sealed before labels were joined.
- **Ours is not the best feasibility predictor**: PIGINet leads on AUROC.
- Not recomputed in R10: the V3.4 sensitivity excluding the 8 budget-relative negatives. The R8A V3.4 table remains historical.

## (d) 3D composition on BENCH_COMP_3D (99 roots: 68 with L_ref 4, 31 with L_ref 5; exposed fixed benchmark, not blind)

| Arm | Success | Long (4–5) | L_ref 4 / L_ref 5 | Plan s median / p90 | Deadline stops |
|---|---|---|---|---|---|
| H3 (final model, ≤ 3) | 21 | 0 | 21 / 0 | 0.2 / 0.7 | 0 |
| Flat insertion | 53 | 43 | 43 / 10 | 5.9 / 19.3 | 0 |
| **REC (Fig. 3A)** | **54** | 40 | 41 / 13 | 7.2 / 22.9 | 0 |
| **GA (Fig. 3B)** | **63** | 62 | 49 / 14 | 58.5 / 175.0 | 22 |
| B0, historical (qualified) | 8 | 0 | 7 / 1 | 0.2 / 0.7 | 0 |
| REC / GA, original-data-only X (G0) | 44 / 50 | 31 / 48 | | | |
| GA, pure Y endpoint (no X) | 3 | 2 | | 0.1 | |
| GA, Y-selected endpoints + X order | 52 | 46 | | 1.7 | |
| H3 / REC / GA, no-task cVAE | 21 / 56 / 68 | 0 / 43 / 66 | | | |
| REC / GA, CR-derived proposals | 63 / 67 | 51 / 64 | | | |

**Paired comparisons (Holm within family):**
- REC vs H3: +33.3 pp [23, 43], p 5e-8.
- GA vs H3: +42.4 pp [30, 54], p 8e-9.
- GA vs REC: +9.1 pp, n.s.
- GA vs flat: +10.1 pp, n.s.
- H3 vs B0: +13.1 pp, p .004.
- Local supervision (main vs G0): +10.1 (REC) and +13.1 (GA), n.s. after Holm (.14 / .09).
- Y-only: −60.6 (pure) and −11.1 (Y-selected endpoints + X order), both significant.
- Task conditioning: −2 / −5, n.s.
- CR proposals: +9 / +4 in favour of CR, n.s.

**Readings:**
- **Composition beyond three actions reproduces with the clean lineage.** GA verifies 62 long repairs and REC 40, against 0 for H3.
- **The R9 claim "strict local supervision is necessary for composition" (G0 14 / 8) does NOT reproduce.** The clean G0 control reaches 44 / 50. The supported statement is a positive but statistically unestablished benefit.
- Global and recursive composition are not significantly different.

## Resources (gvlab2; R10 ceiling 500 CPU-core-h / 40 GPU-process-h)

| Item | CPU-core-h | GPU-process-h |
|---|---|---|
| TEST_FEAS_3D generation | 79.4 | — |
| Analytical baselines (370 × 3 × ≤ 300 CPU-s) | ≈ 94 | — |
| REAP | 17.2 | — |
| Physical verification, short (new queries, 2D + 3D) | ≈ 132 | — |
| Physical verification, composition | 15.9 | — |
| Prediction processes (1 CPU each) / training / feasibility scoring / audits | ≈ 36 | 23.1 + ≈ 0.5 |
| Composition planning | ≈ 8 | 8.4 |
| **Total** | **≈ 380** | **≈ 32** |

**Budget-driven cuts, decided before any affected outcome was read:**
- 2D full seed bundles SEED0 / SEED1;
- composition seed bundles, alternate feasibility bundles and the proposal-mode diagnostic.

## Limitations and claim boundaries

- TEST_SHORT is held out but not blind.
- BENCH tracks are exposed.
- No minimum-K or causal claims.
- No claim of best feasibility predictor.
- REAP's adaptation is the teammate's SHELF66 port, not the original paper's domain.
- Timings were not measured on a quiet host.
- The DISCO / NOR / FINAL latency comparison is indicative only.
- Separate side experiments (not part of R10):
  - the MCTS-GA PoC (branch `naren/mcts-ga-poc`) was later found to contain a progressive-widening bug, and its runtime interpretation is **superseded** (see R11);
  - R11 (adaptive stopping) runs on branch `naren/r11-adaptive-termination`.
