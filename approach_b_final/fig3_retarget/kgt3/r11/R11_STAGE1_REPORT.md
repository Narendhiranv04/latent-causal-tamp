# R11 Stage 1: results under Amendment 1

The Stage 1 budget was 120 CPU-core-h and 25 GPU-process-h. Pilot usage is accounted separately.

**Resources used** (`out/resources_stage1.jsonl` on Blackwell, plus the gvlab ledgers):

| Item | Blackwell CPU-core-h | gvlab CPU-core-h | GPU-process-h |
|---|---|---|---|
| Corrected MCTS rerun, 3 seeds (planning) | 13.0 | — | 12.5 |
| Stage-1 STOP_DEV planning (119 VAL roots) | about 3.5 | — | 3.5 |
| Verification (checkpoints + local) | about 13 | — | — |
| Evaluator extension, derivation parity, misc | about 2 | — | — |
| **Blackwell subtotal** | **about 32** | | **16.1** |
| Fresh K3 parent generation | — | 39.2 | — |
| Derivation (still running, capped at 15) | — | 6.8 so far | — |
| **Stage 1 total** | | | **CPU ≤ about 87 / 120; GPU 16.1 / 25** |

- gvlab2 was not used. The laptop was used only for code, tests and light analysis.
- Everything below is **EXPLORATORY**. It comes from STOP_DEV: VAL buckets, which were exposed to R10 model selection, plus DEV and the 99 benchmark scenes, which are outcome-exposed.

## 1. MCTS correction (item 2)

**Fix and tests:**
- `pwfix.py` is now mandatory: every R11 run uses `--pwfix 1`.
- Regression tests cover blocked widening, exhausted children with unfinished legal branches (full exhaustion of every legal set), and productive progression. The suite has 16 tests and all pass.
- `kgt3/mcts_poc/SUPERSEDED.md` marks the old comparison as invalid. Historical files are unchanged. The `naren/mcts-ga-poc` branch itself was not touched; adding the same note there is a separate decision.

**Rerun setup:** R9 checkpoints, H = 5, the original domain, budgets 5/10/20/30/60/180 s, unchanged verification. Each seed's plans were sealed before any job ran. Exact physical results were reused only for identical (root, ordered names, bounds, scene).

**Verified success out of 99:**

| Budget | GA | GA-MCTS seed 0 | Seed 1 | Seed 2 | Seed 0 wins–losses | Holm p |
|---|---|---|---|---|---|---|
| 5 s | 25 | **49** | 48 | 47 | 27–3 | 5e-5 |
| 10 s | 35 | **51** | 51 | 51 | 18–2 | .002 |
| 20 s | 40 | **57** | 57 | 58 | 21–4 | .004 |
| 30 s | 55 | 62 | 61 | 63 | 13–6 | .50 |
| 60 s | 62 | 66 | 64 | 66 | 8–4 | .50 |
| 180 s | 66 | 69 | 69 | 69 | 3–0 | .50 |

- The corrected search no longer spins idly: 0 / 99 roots spend > 50 % of wall time in `select()` (median 1.5 %); median 1,912 evaluations; 48 roots exhausted, 51 hit the budget.
- Mean time at the full budget is 129.5 s for GA-MCTS vs 65.0 s for GA. So the gain is anytime, not a full-runtime speedup.
- Gains are significant at 5–20 s (Holm). Seeds 1 and 2 reproduce the seed-0 numbers within 2 roots at every budget.
- These results supersede the buggy comparison: 50/50/58/64/65/67 then, vs 49/51/57/62/66/69 now.

## 2. Separate evaluator extension, up to 12 relocations (item 3)

- **Implementation:** `phys_ext.py`. The audit found that the only length-dependent check on the evaluator path is `bd_core.check_sequence` (`MAX_ACTIONS = 7`).
- The extension replaces that check inside each worker process only, with: ≤ 12 relocations, t0 never relocated, each object moved once, distinct destinations. Per-action planning, connector (q_ref) handling, target protection and continuous replay are the unchanged code.
- **Parity:** 48 of 48 previously verified pilot jobs (lengths 1–6) reproduce their X, Y, replay and failure phase exactly.
- **Longer sequences:** the 4 length-7 pilot plans that the old contract refused, and 10 synthetic sequences of length 7–9, all evaluated cleanly. No contract error. Each failure is labelled with its phase (relocation index).
- **Greedy executable chains** (a teacher-built positive control on the scenes with the most movers, 8–9): the longest executable prefixes were 6, 5 and 5 relocations.
- **Open:** no executable sequence of 7 or more relocations has been demonstrated on any existing scene. Correctness beyond 6 is established for plumbing and labelling, not for positive execution. Scenes with more vacant capacity are needed before claiming any 7+ evidence.

## 3. DP (item 4)

- Exact DP is used through m = 8. The beam is used only above 8, and every invocation is logged.
- No assignment larger than 8 has occurred in any R11 run (H_eff ≤ 8 everywhere).

## 4. Data recovery and NONE cases (item 7)

- **VAL scene files:** all 364 of 364 canonical VAL root files were found on gvlab2 (k3abl/abf) and copied to Blackwell. All are hash-verified against the snapshot `root_sha256`. This includes all 58 NONE roots.
- **Stage-1 STOP_DEV traces:** 119 additional VAL-bucket roots, including 27 NONE roots.
- **NONE audit:** NONE rows carry `K_status = NOT_APPLICABLE_NONE`. This means no witness was found under the short-horizon (≤ 3) generator/teacher contract. It is not a certification of infeasibility under H = 12.
- **What the planners did on the 27 NONE roots:**

| Arm | Verified repair found |
|---|---|
| GA-MCTS | 2 |
| REC-A1 | 1 |
| REC-PERM | 3 |

  All other outcomes are failures or abstentions. They stay "budget-relative, not certified".

## 5. Derivation port and generation cost per accepted long root (items 1 and 9)

**Port:** `kgt3/r11/derive/` (`generate_a4.py`, `generate.py`, `evaluate_k45.py`; source hashes in `SOURCE_SHA256_gvlab2.txt`).
- **Reproduction parity:** 6 of 6 historical R8B derivation attempts gave the same accept/reject outcome and reason on Blackwell.
- For the 3 accepted ones, the derived scene geometry hash matches the historical roots exactly.

**Fresh generation on gvlab** (namespace `r11g`, 8 workers, dispatch stopped early for budget):
- 53 attempts produced 18 K3 parents, at 39.2 CPU-h, which is **2.18 CPU-h per K3 parent**.
- The Blackwell `r11p` run produced 0 K3 parents from 8 attempts (6.4 CPU-h; counted in the pilot).

**Derivation** (ported code, gvlab, still running under its 15 CPU-h cap):
- So far: 93 attempts on 14 parent families, 6.8 CPU-h, **7 roster roots** (4 with 4 actions, 3 with 5).
- **Cost per accepted long root (interim): (39.2 + 6.8) / 7 ≈ 6.6 CPU-h on gvlab.** Including the zero-yield Blackwell run, it is about 7.5.
- R8B's historical cross-host figure was 5.9.

## 6. Exploratory stopping evidence (items 5 and 6)

Source: `out/STOPSTATS_s1.json`. Corrected search; pilot plus Stage 1; 124 corrective roots; 1,021 distinct verified incumbents (340 successes). All fits are leave-one-root-out (LORO).

**Global reliability:**

| Model | LORO log-loss | Brier |
|---|---|---|
| Intercept only | .644 | .226 |
| g(log E) | .287 | .086 |
| + length m and an indicator for m ≥ 6 | **.277** | **.083** |
| + chunk count and minimum chunk pX | .278 | .083 |

- Adding length helps a little. Adding chunk features adds nothing beyond that.
- AUROC of −E falls with length: m = 3: .95; m = 4: .92; m = 5: .89; m = 6: .84.
- Success rate by length: m = 5: 33 / 168; m = 6: 11 / 113; m = 7: 1 / 21.
- Long candidates fail despite competitive energies. **The calibrated (E, m) model is needed, not raw exp(−E).**

**Same-path acceptance** ("stop at the first checkpoint where calibrated p ≥ τ"; a valid truncation of the logged path, in-sample LORO, not an audited policy):

| Arm | τ | Accepted / 124 | Failures among accepted | Lost vs budget-only final | Median time saved |
|---|---|---|---|---|---|
| GA-MCTS | .8 | 69 | 2 | 0 | 10 s |
| GA-MCTS | .9 | 50 | 1 | — | — |
| REC-A1 | .8 | 69 | 3 | 0 | — (REC already finishes in seconds) |

- **Adding a "no incumbent change in the last block" requirement did not help.** At τ = .8 on GA-MCTS it raised failures among accepted from 2 to 4.

**REC local decisions:**
- **Temporary no-op y0 is miscalibrated:**

| y0 version | Log-loss | Brier | AUROC |
|---|---|---|---|
| Raw | .664 | .216 | .82 |
| LORO logistic-calibrated | .414 | .133 | — |

- **Of 448 admitted groups:**
  - 339 were added for parent moves that were already physically feasible (unnecessary expansion);
  - 191 groups were not themselves executable;
  - 12 newly obstructed the parent.
- **Usefulness of enabling groups when the parent is blocked** (253 cases, 61 useful):

| Signal | AUROC |
|---|---|
| ΔY | .74 |
| p11 | **.90** |
| pY_C | .88 |
| pX | .80 |

  - 28 useful groups were rejected; 5 of those had ΔY < .10.
  - **ΔY is a weaker signal than the joint p11; a fixed ΔY margin is not supported.**
- **Final success:** REC-PERM 84 vs REC-A1 80 (8 roots solved only by PERM, 4 only by A1).

**Candidate direction** (development only, not frozen):
- REC: calibrated y0 to decide whether to stop expanding a local branch; rank and retain groups by p11 and calibrated X rather than a ΔY margin.
- Global stop: calibrated (log E, m) reliability with a predeclared τ.
- These must be re-run online and audited on the CAL_AUDIT VAL bucket plus the fresh audit cohort before any claim.

## 7. A2 freeze and revised authorization request

`R11_A2_COHORT_FREEZE.json` was committed before any fresh-cohort outcome existed:
- 100 long (40 audit / 60 test) and 100 short (40 / 60, 20 per K stratum).
- Family-hash assignment; precision targets stated in the file.

**Revised A2 forecast** from measured costs:

| Component | CPU-core-h | GPU-process-h |
|---|---|---|
| Long generation: 100 roots × ≈ 6.6–7.5 CPU-h | 660–750 | — |
| Short generation, 100 roots (not re-measured; R10 estimate 0.18 CPU-h per root) | ≈ 20 | — |
| Tracing + verification of the 200 fresh roots + 254 VAL CAL roots | ≈ 70 | ≈ 15 |
| MIXED 469 + baselines | ≈ 180 | ≈ 25 |
| Online policy reruns | ≈ 30 | ≈ 15 |
| **Total, with 1.3× contingency** | **≈ 1,250–1,350** | **≈ 70** |

Short-root tracing is more expensive than the pilot suggested: STOP_DEV short roots cost about 107 GPU-s per root, because NONE / difficult roots run GA-MCTS to its 300 s cap.

**Requested stages:**
1. **Stage 2a:** generation of the remaining ~93 long + 100 short roots, about 900 CPU-h. Run in parallel on gvlab (≤ 8–12 free lanes), gvlab2 (≤ 40 lanes, ≥ 4 free, home disk ≤ 10 GB), and Blackwell (≤ 4 workers, thermal). Wall about 24–36 h.
2. **Stage 2b:** policy freeze on development data, then the CAL_AUDIT run and the MIXED 469 evaluation, about 300 CPU-h / 45 GPU-h.
3. **Stage 3:** the fresh-test opening, only after the policy freeze.

If the full A2 is too expensive, a smaller option is 60 long (≈ 450 CPU-h). It halves the long audit precision: about ±12.3 → ±16 pp.

**Blockers and decisions:**
- No executable sequence of 7+ relocations exists yet, so H > 6 evidence needs new scene capacity.
- Should the `naren/mcts-ga-poc` branch get its own SUPERSEDED note?
- gvlab2 lane allocation for Stage 2a.

Note: section 6 local numbers were computed with 1,200 / 1,480 local jobs; the final file reports/stage1/STOPSTATS_s1.json includes all 1,480 (values above in the commit message).
