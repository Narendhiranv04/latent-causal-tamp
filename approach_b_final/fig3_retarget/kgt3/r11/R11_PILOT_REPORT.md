# R11 bounded pilot: measured costs, exploratory distributions, gate decisions

**Read this first.**
- Everything in sections 4–6 is **EXPLORATORY**. It comes from 36 development roots: 20 exposed DEV L_ref 4/5 roots, plus 16 VAL roots from the STOP_DEV template bucket, which was exposed to R10 model selection.
- No stop policy was fitted, selected or frozen.
- No R10 TEST outcome was used.
- Physical results are verified sealed checkpoints. They do not validate any policy.

Branch `naren/r11-adaptive-termination`. Host: Blackwell only (see `R11_PREFLIGHT.md`). Models: the **R10 frozen 3D models** (X `d601b07d…`, cVAE `4ea33f79…`, strict-hash loader); the R9 checkpoints were used only for the historical parity check.

## 1. What was run

| Stage | Content | Result |
|---|---|---|
| Tests | `tests/test_r11.py` (14) + MCTS (17) + public loader (5), on Blackwell | **36 / 36 pass** |
| Flag parity | REC-A1, H = 5, 20 DEV roots, trace off vs on | **20 / 20 identical** (plans and readout counters) |
| Historical parity | R9 checkpoints, R8C config, REC-A1 traced vs the sealed R8C DEV REC plans | **20 / 20 identical** |
| MCTS parity | GA-MCTS with a deterministic readout cap (60k), trace off vs on, 4 DEV roots at H = 5 and at H = 12 | **4 / 4 identical** at both H |
| Isolation | open-file audit of every planning process; `scan_tokens`; AST test | only the public roster, models, bundle, config and own output files were opened |
| DP profile | exact vs beam DP, m = 4–7 (the DEV domains have ≤ 7 movers with proposals) | section 3 |
| H profile | GA-MCTS + REC-A1 at H = 5 / 8 / 12, 4 DEV roots, 45 s | section 2 |
| **Main pilot** | 36 roots × {REC-A1, REC-PERM, GA-MCTS}, H_max = 12, 300 s, full no-early-stop traces, `m_exact = 8`, `pwfix` on, 4 processes on 1 GPU | 108 traced plans; plans, checkpoints and traces sealed (`PLANS` `52227ebf…`, `CHECKPOINTS` `b4e5b48b…`) |
| Verification | unchanged `physical3d.py`, exact dedup, after the seal | 276 checkpoint jobs (out of 2,205 checkpoint selections) + 522 matched local jobs. **0 UNKNOWN; 0 errors.** 22 checkpoint selections were > 6 actions (one root), so they are `UNVERIFIABLE_CONTRACT_GT6` |
| Beam validation | online (H = 8, `m_exact` 8 vs 6, 6 DEV roots, 120 s) + offline exact re-scoring of every beam-evaluated set | section 3 |
| Generation cost | fresh K3 parents (namespace `r11p`, 40 slots, 4 workers, 90 min dispatch) | section 7, interim |

**Protocol amendments** (all before any pilot outcome; `reports/PILOT_PROTOCOL.json`):
1. The GA-MCTS dead-selection fix (`pwfix`).
2. `m_exact` 6 → 8. The first launch was aborted after 28 s and archived; it was never sealed.
3. Reduced profiling budgets.

**Operational incidents** (none touched data or other users):
- My own `pkill -f` patterns matched my ssh shells twice. Later kills were made by explicit PID.
- The 8-worker verification pushed the CPU package to 95 °C, so it was stopped and restarted with 4 workers.
- A courtesy watchdog (`thermal_watch.sh`) pauses only R11 physics workers at ≥ 92 °C. It never triggered afterwards (peak about 88 °C).
- Lost in-flight CPU time (about 0.3 CPU-h) is noted in the ledger.

## 2. Horizon: H = 12 is never binding on these scenes

- **H_eff** = min(12, movers, vacant legal cells): {0: 2, 2: 4, 3: 3, 4: 9, 5: 7, 6: 5, 7: 5, 8: 1} roots. **The maximum is 8.** H = 8 and H = 12 produce identical traces.
- **Returned lengths** (all 36 roots; NOOP = 0):

| Arm | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| REC-A1 | 4 | 1 | 6 | 8 | 7 | 7 | 2 | 1 |
| REC-PERM | 4 | 1 | 6 | 4 | 12 | 7 | 2 | – |
| GA-MCTS | 4 | 1 | 6 | 2 | 12 | 8 | 2 | 1 |

  The single length-7 plans (one root) are **unverifiable** under the teacher's `MAX_ACTIONS = 7`.
- **H > 5 changes search paths:**
  - GA-MCTS spends evaluations on m = 6–7 sets (3,502 + 298 of 43,105 evaluations).
  - REC loses `no_room` stops: at H = 5, `no_room` stops 66–119 temporary tasks per root; at H ≥ 6 fewer, and `depth_cap` appears.
  - On the 4 DEV profile roots, the H ≥ 6 energies vs H = 5 were sometimes better (srvNt-w0013: GA-MCTS E .466 → .214) and sometimes worse (REC on w0080: .080 → .274).
- **Profile cost:** GPU memory peak ≤ 271 MB per planning process; RSS ≤ 1.9 GB.

**Gate H.**
- H_max = 12 runs with no failure.
- Verification above 6 relocations is blocked by the teacher contract (user decision needed).
- On this population, "H = 12" is effectively "H = number of movers (≤ 8)". Stress evidence for 6+ needs scenes with more movers, which neither the current generator templates nor the K45 derivation produce routinely.

## 3. Exact vs bounded beam DP (directive 4)

**Model-only profile** (`prof/dp.jsonl`; fresh cache per assignment, 2 random legal assignments per (root, m), 4 DEV roots):

| m | Exact wall / reads / scenes | Beam (8, top-5) wall / reads | Energy regret > 1e-6 | Max regret | Partition recovered |
|---|---|---|---|---|---|
| 4 | .07 s / 128 / 15 | .09 s / 122 | 0 / 8 | 0 | 8 / 8 |
| 5 | .15 s / 480 / 31 | .15 s / 378 | 1 / 8 (≈ 0) | 0.000 | 8 / 8 |
| 6 | .36 s / 1,632 / 63 | .21 s / 882 | **4 / 8** | **.50** | 5 / 8 |
| 7 | .81 s / 5,152 / 127 | .29 s / 1,400 | **3 / 4** | **.35** | 1 / 4 |

**On real search paths** (`prof/beamval.jsonl`; all 30 beam-evaluated m = 7–8 sets of the online `m_exact = 6` runs re-scored exactly):
- 11 / 30 have regret > 1e-6, max **.93 nats**;
- order recovered 21 / 30, partition 19 / 30.

**Online** (`prof/BEAMCMP.json`, `m_exact` 8 vs 6):
- the incumbent is identical at every checkpoint (5–120 s) and at the end on 6 / 6 roots (final ΔE = 0);
- beam was invoked only 13 + 17 times, and no beam-scored set was ever near the incumbent;
- **no stop or incumbent decision changed**, but the evidence is thin.

**Decision:** the declared beam is a material approximation from m = 6.
- Exact DP stays tractable through m = 8: 0.8 s at m = 7; ~2.4 s / 15k reads extrapolated at m = 8.
- The main pilot therefore ran with `m_exact = 8`, so **every evaluated set (m ≤ 7) was exact** (27,268 exact DPs + 15,837 short p11).
- The beam remains only as a declared fallback for m ≥ 9, which never occurred.
- Recommendation: `m_exact = 8` for R11, with beam disclosure only if m ≥ 9 appears.

## 4. GA-MCTS dead-selection spin (audit finding, fixed)

| Setting | Wall in `select()` | Evaluations | Last evaluation | Final E |
|---|---|---|---|---|
| PoC phase-2 records, 49 budget-stop roots | **37 / 49 spent > 50 %** (median 78 %) | — | — | — |
| DEV root, 240 s, PoC code | 172 s | 1,171 | at 60.8 s | .0258 |
| Same root, `pwfix` | 1.8 s | 5,012 | to the deadline | .0132 |
| Main pilot, `pwfix` | median **1.4 %** of wall | — | — | — |

- Main pilot GA-MCTS outcome: 25 / 36 roots exhausted the domain and 11 stopped on budget.
- **Implication for R11:** the PoC's "MCTS never stops early" and its late-search stagnation were largely this idle spin. Any continuation / futility estimator must be fit on fixed-code trajectories only, so PoC trajectories after the spin onset are artefacts.

## 5. Exploratory verified distributions (pilot; exposed / VAL-exposed roots)

**Final verified success** (X = Y = replay = 1):

| Arm | Corrective (32) | DEV L4 / L5 (10 / 10) | VAL K1 / K2 / K3 (4 each) | VAL K0 (4) |
|---|---|---|---|---|
| GA-MCTS | 23 | 5 / 6 | 4 / 4 / 4 | NOOP 4 / 4 (correct) |
| REC-A1 | 21 | 6 / 3 | 4 / 4 / 4 | NOOP 4 / 4 (correct) |
| REC-PERM | 20 | 5 / 3 | 4 / 4 / 4 | NOOP 4 / 4 (correct) |

- **Paired** (corrective roots):
  - GA-MCTS vs REC-A1: 5 wins, 3 losses;
  - REC-PERM vs REC-A1: 2 wins, 3 losses;
  - **the oracle union of the three arms solves 27 / 32**, so the arms are complementary.
- **Outcome classes** among non-successes: CERTIFIED_INFEASIBLE, BUDGET_NO_PLAN, Y_ variants, and 1 UNVERIFIABLE_CONTRACT_GT6 per arm (REC-A1 and GA-MCTS). No UNKNOWN or error.

**Physical success along ONE trajectory is not monotone.**

| Arm | Success at checkpoints t1 / t2 / t5 / t10 / t20 / t30 / t60 / t120–300 |
|---|---|
| GA-MCTS | 21 / 23 / 23 / **19** / 22 / 21 / 22 / 23 |
| REC-A1 | 17 / 19 / 20 / 20 / **22** / 21 / 21 / 21 |
| REC-PERM | 17 / 16 / 18 / 21 / 20 / 20 / 20 / 20 |

- Consecutive-checkpoint transitions for GA-MCTS: S→F (harm) **5**, F→S (rescue) **7**, S→S 215, F→F 88.
- **Now vs final** (continuation to 300 s):

| Checkpoint | Arm | Rescue F→S | Harm S→F |
|---|---|---|---|
| t1 | GA-MCTS | 4 | 2 |
| t1 | REC-A1 | 5 (+1 from no incumbent) | 2 |
| t1 | REC-PERM | 6 | 3 |
| t10 | GA-MCTS | 4 | 0 |
| t20 | GA-MCTS | 2 | 1 |
| t30 | GA-MCTS | 2 | 0 |
| t60 | GA-MCTS | 1 | 0 |
| ≥ t120 | GA-MCTS | 0 | 0 |

  After 60 s, nothing changed on any root for any arm. **Rescue is concentrated in the first ~30 s**, and harm also occurs.
- **REC seed continuation** (REC-A1, seed-prefix → final): seed0 F→S 5; seed2 S→F 1. Later seeds rescue 1–3 roots.
- **GA-MCTS incumbent dynamics:** median 4 incumbent changes per root (p90 11). Last change at median 5.7 s, p90 110 s, max 289 s, so late improvements in *learned energy* happen without physical change.
- **Energy vs physical** (existing evidence, MCTS PoC 99 roots): among budget-to-budget transitions where E improved, S→F 5 (GA) / 8 (MCTS) vs F→S 45 / 25. When E was unchanged, success never changed.

**Energy reliability is length-dependent.** 276 distinct verified incumbents on 32 roots; pooled AUROC of −E = .855.

| m | AUROC | Success |
|---|---|---|
| 3 | .92 | 15 / 52 |
| 4 | .77 | 61 / 119 |
| 5 | .76 | 24 / 53 |
| 6 | **.27** | **1 / 23** |

| exp(−E) | ≥ .95 | .90–.95 | .8–.9 | < .8 |
|---|---|---|---|---|
| Success | 77 / 102 | 19 / 54 | 8 / 37 | 9 / 83 |

- **Length-6 incumbents (H_eff ≥ 6 roots) almost always fail physically despite competitive energies.** This is the cumulative-energy length bias the plan warns about. A pooled g(exp(−E)) calibrator would be badly miscalibrated by length; the length-aware form is necessary.
- Existing evidence agrees: MCTS PoC AUROC .862 (by length .90 / .81 / .81 for m = 3 / 4 / 5); R8C finals .79–.83.

**REC local temporary-task evidence** (matched physical labels; 188 temporary tasks, 334 groups; `PILOT_RESULTS.json` → `local`):
- **Y0 (physical, parent alone):** 154 / 188 feasible. Model y0 AUROC .82 but strongly **under-confident** on hypothetical pre-action scenes:

| y0 bin | < .1 | .1–.3 | .3–.5 | .9–1 |
|---|---|---|---|---|
| Physically feasible | 10 / 25 | 23 / 32 | 26 / 30 | 58 / 60 |

  **113 of 146 A1-admitted groups were added for parents that were already physically feasible** (unnecessary prerequisites).
- **Transitions Y0 → (X, Y_C)**:

| Groups | 1→1 | 1→X-fail | 0→1 (enabled) | 0→0 | 0→X-fail | 1→0 (newly obstructed) |
|---|---|---|---|---|---|---|
| Admitted | 72 | 41 | **9** | 4 | 15 | 5 |
| Rejected (top non-admitted by p11) | 98 | 51 | **7** | 7 | 20 | 5 |

  - Enabling groups exist among *rejected* candidates. Two had model ΔY ≤ 0 (−.06, −.01), and admitted enablers include ΔY .00 / .01 (permissive arm). **A fixed ΔY margin both admits non-enablers and rejects enablers.**
  - Group X (local executability): pX AUROC .80 (admitted) / .75 (rejected). X fails for 38 % of sampled groups.
  - Existing R5.3 evidence (193 interventions, earlier X): at m = .10, A1 rejects 17 / 62 useful and admits 24 / 105 non-useful; AUROC ΔY .81, p11 .84, y0 .59.
- **REC-PERM vs A1** (no ΔY gate + low-Δ sampling): 2.0× temporary tasks (5,885 vs 2,993), 167 low-Δ groups added, and 196 readout-cap hits. Final verified success 20 vs 21. Permissive breadth did not convert into more successes under the same internal caps.

**What this supports (exploratory):**
- Stopping must be length-aware.
- Local REC sufficiency needs a calibrated y0 (the raw temporary pY is under-confident).
- ΔY is informative but not a safe threshold.
- GA-MCTS continuation value is front-loaded (nearly all physical changes before 30–60 s).
- None of these is yet a validated rule.

## 6. Measured rates (Blackwell; `reports/pilot/sealed/STRATIFIED_RATES.json`)

**Planning wall per root** (= GPU-process-s = CPU-s; one process per root):

| Arm | Short (VAL K ≤ 3) | Long (DEV L 4/5) |
|---|---|---|
| REC-A1 | 0.8 s | 8.3 s |
| REC-PERM | 1.2 s | 6.0 s |
| GA-MCTS | 17.3 s (most exhaust the domain) | 198 s (cap 300 s) |

**Plans per hour per process:**
- short: about 190 for the 3-arm bundle;
- long: about 17 for the 3-arm bundle (GA-MCTS-bound);
- 4 processes shared one GPU at ≤ 271 MB each; GPU utilisation was not systematically logged during planning (`hostlog.jsonl` has start / end samples only), so more concurrent processes per GPU is plausible but unmeasured.

**Verification:**

| Item | Short | Long |
|---|---|---|
| Distinct checkpoint jobs per root (all distinct incumbents, ≤ 24 per arm) | 2.25 | 12.0 |
| Final-only jobs per root | 1.44 | 2.65 |
| CPU-s per job | 13.0 (length 1: 11 s) | 26.2 (length 6: 37 s) |

- Overall: 24.4 CPU-s per job (median 21.5, p90 42).
- Local jobs: Y0 6.9 CPU-s, group X + Y_C 17.6 CPU-s; 15.4 jobs per REC-traced root.
- **Disk:** trace 0.27 MB per short root and 1.44 MB per long root (3 arms); 36 MB raw / 7 MB gzipped for the pilot.

**Resources used by the pilot** (`RESOURCE_LEDGER.jsonl`, consolidated from the acct ledger + per-job physics CPU + generation ledger):
- **GPU-process-h: 2.46 of 6.**
- **CPU-core-h: ≤ 20.3 of 40 (upper bound).** This is planning / tests / profiling 2.46 + physics 4.17 (incl. about 0.3 lost in-flight) + generation 5.63 at the 21:55Z snapshot + ≤ 8 for the 4 attempts still draining (hard stop 23:42Z).
- Hosts: Blackwell only; gvlab not used; gvlab2 read-only copies; laptop tests / analysis.

## 7. Generation cost (directive 3)

**Fresh measurement (interim, still draining):**
- Unchanged SHELF66V3 generator + V3.4 slot driver (sha `7a813e8b…`), fresh namespace `r11p`, 40 slots, 4 workers, dispatch 20:12–21:42 UTC.
- So far: **7 attempts, 0 accepted K3 parents** (1 accepted K = 1, 6 rejected `ROUTE_TIME_CAP` / `ROUTE_BLOCKING_NOT_FOUND`); 42–56 min per attempt.
- At R8B's Blackwell K3 rate (56 / 152 = .37), 0 / 7 has probability ≈ .04: the fresh yield is at least as low.
- Derivation (stage D: K45 `generate_a4`) was not re-run. Its code lives in the gvlab2 / gvlab K45 workspaces, not in the repo, and porting it was out of scope for the pilot.

**Measured rates used for the forecast:**

| Quantity | Rate |
|---|---|
| Blackwell stage P (R8B ledger, 152 attempts) | 0.56 CPU-h per attempt, **1.52 CPU-h per accepted K3 parent** |
| K3 → roster yield | 99 / 205 |
| Derivation | 86.0 CPU-h / 99 roots (2.6 CPU-min per attempt) |
| Per long root, Blackwell rate | **≈ 4.0 CPU-h** |
| Per long root, R8B cross-host average | **5.9 CPU-h** |

If the fresh K3 yield is really lower, cost per root rises proportionally.

**Template exposure:** all 25 V3.4 3D K3 factor templates the slot driver uses are **VAL templates**: 9 in the STOP_DEV bucket, 12 in CAL_SELECT, 4 in CAL_AUDIT. Fresh long families are geometry- and seed-new but template-shared with VAL, exactly like R8B.

**Statistical precision bought by n independent families** (`reports/PRECISION_TABLE.json`):

| Target | Requirement |
|---|---|
| Success-rate 95 % CI half-width | ±14.8 pp at n = 40, ±12.3 at 60, ±9.6 at 100, ±6.9 at 200 (p = .5) |
| One-sided 95 % risk bound with 0 failures among accepted stops | 59 accepted for 5 %, 29 for 10 %, 149 for 2 %; with stop coverage c, divide by c for roots |
| Paired sign-test minimum detectable net loss at 80 % power | 100 roots: 9 pp (10 % discordance) / 12.8 pp (20 %); 200: 6.6 / 9.2 pp; 40–60 roots: only > 16 pp |

## 8. Cost forecast and alternative envelopes (`reports/FORECAST.json`)

**Inputs:** the measured rates above, a 1.3× contingency, analytical baselines at their native 300 CPU-s cap (an upper bound), and 2 adaptive-policy online reruns. Every envelope includes:
- STOP_DEV tracing (VAL bucket 148 + long 119 = DEV 20 + exposed 99);
- CAL short on the VAL SELECT + AUDIT buckets (254; model-selection-exposed);
- MIXED_FIXED_3D (469) with all baselines.

| Envelope | Fresh roots | CPU-core-h total (generation) | GPU-process-h | Wall estimate | Precision / claims |
|---|---|---|---|---|---|
| **C**: existing data only | 0 | **292** (0) | **54** | GPU ≈ 7 h at 8 processes | Policy fit + audit on VAL-derived, model-selection-exposed partitions + exposed long roots. Fixed-benchmark follow-up only. **No independence claim.** |
| **A1**: C + small fresh TEST | 30 long + 60 short | **518** (171 at the Blackwell rate; 244 cross-host) | 65 | generation ≈ 11 h at 16 workers | Fresh long ±17 pp, descriptive. No long-specific risk certificate. |
| **A2**: C + fresh long AUDIT 40 + fresh TEST 60 long / 100 short | 100 long + 100 short | **952** (546; 788 cross-host) | 80 | ≈ 34 h generation | Long ±12 pp. Long-risk bound about 10–15 % at realistic coverage. |
| **B**: larger fresh cohorts | 200 long + 150 short | **1,567** (1,080; 1,565 cross-host) | 101 | ≈ 68 h generation | Long-specific 5 % bound feasible if coverage ≥ .6; MDL ~9–13 pp. |

- **The cost driver is fresh LONG generation** (≈ 4–6 CPU-h per root). Planning, tracing and verification are cheap: about 0.07 CPU-h per short root and 0.21 per long root traced; 0.005 / 0.059 GPU-h.
- **Recommended staging:**
  1. **Stage 1 now (C-scope, ≤ 120 CPU-h / 25 GPU-h):** STOP_DEV traces on all 148 VAL-bucket + 20 DEV roots, with matched local labels; the distribution report; policy candidates on development data.
  2. **Stage 2 in parallel:** fresh long generation, a 30–40 root TEST cohort (A1), on Blackwell (≤ 4 workers, thermal) + gvlab CPU lanes (≤ 12) if the user approves gvlab use. Sample size frozen before opening any outcome.
  3. **Stage 3:** the CAL audit on the VAL AUDIT bucket + MIXED_FIXED_3D + baselines.
- Envelope A2 or B only if the user wants long-specific risk certification.

## 9. Gates and blockers

| Gate | Status |
|---|---|
| R11.0 preflight | **PASS** (`R11_PREFLIGHT.md`) |
| R11.1 split / exposure | **DRAFT PASS** (`reports/R11_SPLIT_AUDIT.json`, `reports/R11_MANIFEST_PLAN.json`). VAL buckets are model-selection-exposed; POOL_TEST_UNUSED is not independent; STOP_TEST_FRESH must be generated; 50 / 135 STOP_DEV-bucket VAL roots (incl. all K_legacy NONE) lack a located canonical root file on the mirror |
| R11.2 instrumentation | **PASS** (flag parity, historical parity, isolation, beam validation, PW fix) |
| Pilot | **COMPLETE** within ceilings. Generation measurement interim (draining) |
| Blocker 1 | Teacher `MAX_ACTIONS = 7`: no verification above 6 relocations. Decide: evaluation-only contract change, or a global verified cap of 6 |
| Blocker 2 | No scene in the current pools has > 8 movers, so "H = 12" is unexercised. 6+ stress needs new generation (not the current slot templates) |
| Blocker 3 | Derivation (stage D) code is not in the repo; the fresh long cohort needs it ported to Blackwell / gvlab (K45 `gen_a4`) |
| Decision needed | Envelope (C / A1 / A2 / B); gvlab CPU use for generation; contract decision for > 6; whether the 99 exposed long roots may be used for long-aware policy development (flagged as exposed) |
