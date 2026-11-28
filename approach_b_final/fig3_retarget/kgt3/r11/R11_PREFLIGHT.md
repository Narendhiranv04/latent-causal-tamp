# R11.0 preflight: resources, R10 status, code audit, existing evidence

Branch `naren/r11-adaptive-termination`, from R10 `c2d8c3c58e` (latest on `naren/rss27-fig3-retarget-home`) plus a `--no-ff` merge of `naren/mcts-ga-poc` (`f44a663a4f`; it only adds `kgt3/mcts_poc/`).
Worktree `.claude/worktrees/r11` (sparse: `approach_b_final/{*.py,config,scripts,compose3d_k45,full_domain_sets,mcts_sets,repair_ranking,fig3_retarget,ablations_k3}`).
The R10 and MCTS branches and worktrees were not modified. All R11 code is in `approach_b_final/fig3_retarget/kgt3/r11/`.

Inventory taken read-only on 2026-11-29, about 01:19–01:45 IST.

## 1. Hosts

| Host | CPUs / RAM | Disk free | GPU | Other load | Usable for R11 now |
|---|---|---|---|---|---|
| **Blackwell** (`user1@10.4.25.63`) | 24 / 125 GB (121 GB available) | `/` 51 GB (89 % used) | RTX PRO 5000 Blackwell, 48.9 GB, idle (2 MiB, 0 %, 25 °C) | load 0.3; another user's idle tmux runner (`yadu3d`); `htop` / `watch nvidia-smi` sessions | **Yes, the primary lane.** Planning on CPUs 12–15 with one shared GPU; physics on CPUs 4–11; generation-cost run on CPUs 18–21; ≥ 8 logical CPUs left free at all times. Thermal: the R8B run hit 96 °C with 12 workers, so the generator guard is 85 °C with ≤ 4 workers. |
| **gvlab** (`nav`) | 24 / 62 GB (46 GB available) | `/` 37 GB (92 %); `/scratch` **0 B (100 %)** | 2× RTX 4090, both 22.9 / 24.6 GB used at 82 % by another user (`furqan`, mask2former training) | load 7.6 from that user | **CPU only, not used in the pilot.** GPUs are unavailable and `/scratch` is full. CPU lanes (≤ 12) are a candidate for later physics or generation. |
| **gvlab2** (`long-horizon`) | 48 / 125 GB | `/home` **31 GB (99 %)** | RTX 5090, R10 NETS prediction running | R10: 2D NETS on the GPU, 2D teaching on CPUs 0–33, R10 composition queued (needs the GPU exclusively) | **No R11 compute.** Read-only inspection and sha-verified copies only. |
| **Laptop** (`pop-os`) | 32 / 30 GB (13 GB available) | `/home` **1.5 GB free at start** (4.0 GB after making the R11 worktree sparse) | none (no `nvidia-smi`) | VS Code / this session | Auditing, tests, light analysis only. Disk is critical: large artefacts stay on the servers. |

**Software on Blackwell:**
- torch 2.11.0+cu128 (CUDA 12.8), Python 3.12.3, driver 595.99.02;
- MuJoCo 3.16.0 (`venv_phys`);
- teacher: `~/mcts_poc/teacher` (SHELF66V3, used read-only through a symlink);
- generator: `~/legolas_r8b/shelf_6x6_open_sides/.../code`, tree sha `c1fe38a7…` (hash of the sorted `*.py` hashes); driver `v34_gen.py` sha `7a813e8b…`, identical to the repo copy.

**Isolation:**
- All R11 work is under `~/r11` on Blackwell. `~/mcts_poc/{bundle,teacher}` are used read-only through symlinks.
- New store: `~/r11/store`. New generator output: `~/r11/gen`.
- The R10 3D models were copied from gvlab2 with sha256 checked on both ends, and they match `R10_MODEL_FREEZE.json`:
  - X: `d601b07d…`
  - base: `d9f482ef…`
  - cVAE: `4ea33f79…`
  - scalers: `b08ee372…`
- The loader runs under `R10_STRICT=1`, so these hashes are asserted at load time.

## 2. R10 status (read-only)

R10 is still running on gvlab2:
- `r10short.sh short_jobs2.txt`: the 2D NETS prediction pass on the GPU (PID 3216482, 7.5 h elapsed);
- `benchmark.py teach 2d` on the 2D union jobs (CPUs);
- 3D short results committed (`c2d8c3c58e`);
- the R10 composition runs (`r10comp.sh`) not yet started.

No R10 file, process, cache or budget was touched. No R10 TEST private label or outcome was read beyond registry metadata (partition, family, template, K_legacy, exposure). The release registry used here is the repo copy in `reports/r10/release/registry.jsonl`, sha recorded in `reports/R11_SPLIT_AUDIT.json`.

## 3. Code audit (actual behaviour vs reports)

| Item | Finding |
|---|---|
| **H handling** | `planners.CFG["H"] = {"2d": 5, "3d": 5}` is the only horizon source. `planners.ga`, `planners.rec` (passed down as `recursive` `m_max`), `planners.ypure` and `mcts_ga.Search` all read `cfg["H"][domain]`; `recursive.CFG["m_max"] = {"2d": 6, "3d": 5}` is overridden by `planners.rec`. Nothing else hard-codes 5 in the planner path. R11 sets `cfg["H"]` per root to H_eff = min(H_max, eligible movers, vacant legal non-goal cells) (`hcap.cfg_h`). |
| **Teacher horizon (blocks verification above 6)** | The unchanged SHELF66V3 teacher's `bd_core.check_sequence` enforces `MAX_ACTIONS = 7` (relocations + the final target move) inside `evaluate_k45.run_xb`. **Plans with > 6 relocations cannot be physically verified without changing the teacher contract.** R11 marks them `UNVERIFIABLE_CONTRACT_GT6`, never success or failure. Validating H > 6 needs a user decision (raise the constant for evaluation only, as a declared contract change, or keep a global verified cap of 6). |
| **Chunk length** | `compose.GMAX = 3` everywhere. Chunks stay ≤ 3 at any H. |
| **REC admission (A1, m = 0.10)** | `recursive.admits`: admit iff py > y0 and py ≥ y0 + m (and p11 ≥ eta if set). R8C and R10 configs set `admit_m = 0.1`, `admit_eta = null`, `prop_REC = ANC64`. The R5.3 evidence (`reports/r5/r53/admission_3d.json`) shows the targets were **not met** (`met_targets: false`). On VAL, m = 0.10 gives true-admit .68 and false-admit .21 (19 useful, 34 not useful); m was then chosen by minimising false + missed admissions. That evidence used an earlier X (`XL:3d_G1_hi_base_s0`) and local families, some derived from VAL scenes. |
| **REC internal caps** | These bound REC regardless of H: `depth = 3`, `repairs_per_action = 2` + `ylowx_extra = 1`, `repair_expansions = 96` (24 per seed), `temp_readouts = 256`, `n_seeds = 8` (+ the B0 seed), `variants_per_action = 4`, and wall = 0.6 × remaining budget for discovery. At H = 5, `no_room` is the dominant stop reason. At H = 12 room grows, and depth / readout caps start to bind (smoke trace: `no_room` 90, `depth_cap` 4; permissive arm: `readout_cap` 12). Every candidate group scored at a temporary task is the full local group set: e.g. 988 ordered groups exhaustively scored at one task, with ANC64 giving 8 destinations per object. |
| **REC ordering** | REC-ORDERED keeps the recursive order and optimises only chunk boundaries (`compose.fixed_order_dp`, 3m reads). Its cost stays linear in m, so H = 12 is cheap for REC. |
| **GA exact / bounded** | `planners.ga`: EXACT iff every size's assignment upper bound ≤ 150,000 and the estimated distinct X reads ≤ 1.2 M; otherwise BOUNDED (beam extension of the retained size k − 1 sets, retaining 96 by Y + 96 by X-proxy + 64 diversity). Only *completed* sizes enter the sink, so GA has no anytime incumbent within a size. At H = 12, GA becomes BOUNDED and is budget-bound inside the first long sizes. **Exhaustion means only "every retained set was scored"**, never global. |
| **DP cost growth** | The exact grouped DP needs N_X(m) = Σ_g g!·C(m,g)·2^(m−g) ordered-chunk reads on 2^m canonical scenes per assignment: 480 / 32 scenes at m = 5; 1,632 / 64 at m = 6; 5,152 / 128 at m = 7; 15,360 / 256 at m = 8; 835,584 / 4,096 at m = 12. GA and MCTS also prefetch `requests(A)` before the DP. Measured on Blackwell: see `R11_PILOT_REPORT.md`, section DP. R11 keeps the exact DP for m ≤ 6 and uses the declared `hcap.beam_dp` above it (beam 8, top-5 singletons; exact when unpruned, tested). |
| **GA-MCTS** | Same domain, terminal energies and selection as GA (verified again by tests). |
| **GA-MCTS dead-selection spin (new finding)** | `Search.select` increments visits only when it expands. Selections that find no live child return None; after 4 failures the batch is empty and `run()` loops. In the PoC phase-2 records (`~/mcts_poc/out/eval/any_s0.part*.jsonl`), **37 of the 49 GA-MCTS budget-stop roots spent > 50 % of their wall time in `select()`** (median 78 %; e.g. 166 s of 175 s with only 293 evaluations). Its "never stops early" behaviour and its 120.7 s mean time are therefore largely an **idle spin, not exploration**. Continued search after the spin begins cannot change the incumbent. R11 diagnosis and fix: `pwfix.py` and `R11_PILOT_REPORT.md`. |
| **Anytime instrumentation** | `anytime.py` only time-stamps the sink list. R11 `trace.py` extends this: every evaluated set, tree statistics, REC temporary tasks with all scored groups, and seed-indexed REC candidates. |
| **Floor / NOOP** | Every arm adds the production K ≤ 3 floor (H3 rule, final model under `R6_FLOOR=final`) inside the deadline, and applies the NOOP gate `p_noop ≥ 0.5` at selection. Offline checkpoint reconstruction re-applies both and reproduces the planner's own pick (`recon_final_ok`). |

**Parity of the R11 instrumentation (flag on vs off):**
- REC-A1 at H = 5 on the 20 DEV roots: **20/20 identical**, including readout counters (`out/parity/PARITY_REC_H5.json`).
- Historical: R9 checkpoints + R8C config, flag on, against the sealed R8C DEV REC-ORDERED plans: **20/20 identical** (`PARITY_HIST_REC_R9.json`).
- GA-MCTS and GA on the fake model: identical plans and energies, every evaluated set logged exactly once, and the offline reconstruction equals the pick (`tests/test_r11.py`, 13 tests; 35 including the MCTS and public-loader suites, all passing on Blackwell).

## 4. Existing traces and labels usable for stopping analysis

| Source | Content | Usable for | Exposure |
|---|---|---|---|
| R8C (`reports/final/r8c/r8c`) | 99 roots × {B0, H3, FLAT-INSERT, REC-ORDERED, GA}; REC trees with 8,592 temporary tasks (1,592 with admitted groups: y0, admitted p11 / pY only; **rejected candidates are not logged**); 449 physical records for the final plans only | final-plan reliability vs E / length; REC y0 distributions; no local labels | BENCH_COMP_3D, exposed (R9) |
| R8C controls (`r8c_ctrl`) | REC / GA controls, 194 physical records | same | exposed |
| MCTS PoC (`mcts_poc/reports/eval`) | 99 roots × GA / GA-MCTS × 6 sealed budgets (5–180 s), incumbent [t, E] trace; 156 new + 171 reused physical records (1,188 selections) | **anytime Z(t) transitions** (rescue / harm between budgets), time-to-incumbent; caveat: the select-spin artefact above | exposed (R9 99), seed 0 |
| R6 DEV (`reports/r5/r6`) | 20 DEV roots × 5 arms, 63 physical jobs | DEV final-plan labels | development, exposed |
| R5.3 admission (`reports/r5/r53/admission_3d.json`) | **193 matched local temporary-target interventions** (beneficial / irrelevant / harmful templates) with physical Y on the temporary task, plus model y0 / pY / p11 (earlier X) | local enabling (0→1) vs irrelevant / harmful; the evidence behind A1 | R5.1 TRAIN / VAL local families + R4.4 exposed |
| R4 / R5 d3d (`reports/r4/d3d`, `reports/r5/d3d`) | 626 + 887 jobs (X_CHUNKED + Y_TARGET incl. `TEMP_baseline` = Y0) | matched Y0 / YC with X of the group; re-scorable under the R10 model | local families (development) |
| R4 / R5 order3d | 205 + 46 physical order jobs | order sensitivity | development |
| R10 VAL rows (gvlab2 snapshot, 364 3D rows) | short ≤ 3 X / Y physical labels per scene | strict short-only calibration (by template bucket) | **used for R10 model selection** (section 5) |
| **NEW, R11 pilot** | full no-early-stop traces (REC temporary tasks with every scored group; GA-MCTS every evaluated set), sealed checkpoints, independent verification, matched local Y0 / X / YC | all of the above, on traces logged with online features only | DEV (exposed) + STOP_DEV VAL |

## 5. Split, exposure and information barriers (R11.1 draft)

**VAL template split, frozen before any R11 outcome** (`split_audit.py`, `reports/R11_SPLIT_AUDIT.json`): bucket = sha256('R11-VALSPLIT|' + template_id) mod 3, so templates are disjoint across buckets.

| Bucket | 3D VAL roots | Templates |
|---|---|---|
| STOP_DEV | 148 | 58 |
| STOP_CAL_SELECT | 147 | 72 |
| STOP_CAL_AUDIT | 107 | 55 |

**Exposure of these partitions. They are NOT independent of historical model selection.** R10 canonical VAL (364 snapshot rows, registry exposure `learning`) was used for:
- R10 seed and representation selection (lowest local-family VAL NLL; G1 within 0.005);
- the temperature-adoption test (R5.3 rule);
- cVAE seed selection (lowest VAL ELBO; 3D s1);
- CR selection;
- the YONLY_CAL thresholds (frozen from VAL);
- earlier generations' development.

The R5.3 A1 margin and the S2 τ came from local-VAL families, some physically derived from canonical VAL scenes (`R10_DATASET_RELEASE_REPORT`: 241 local labels derived from VAL scenes moved to local VAL). VAL templates are also BENCH_SHORT_3D (181 shared templates) and R8B / BENCH_COMP_3D templates (template level only; geometry disjoint).

What is unexposed: R11 *stopping-policy* outcomes on these buckets (none exist yet). Nothing about network training or model selection is unexposed.

Consequences:
- **STOP_CAL_SELECT and STOP_CAL_AUDIT may be used for calibrating a stop layer on frozen networks, but must be described as "VAL-derived, model-selection-exposed" partitions.**
- Independence claims require STOP_TEST_FRESH.

**Other partitions:**
- **POOL_TEST_UNUSED (30):** shares geometry with TEST_SHORT_3D (30 / 30), so it is **not usable** as an independent cohort.
- **MIXED_FIXED_3D** = TEST_SHORT_3D 370 + BENCH_COMP_3D 99: no template, geometry or family overlap between the two. Both are exposed.
- **STOP_TEST_FRESH:** nothing exists yet; it must be generated. The unchanged generator's 3D K3 slots use VAL factor templates, so fresh long families can be assigned to an R11 bucket by their template id (`fam-` + sha of the factor tuple). The prospective test should use templates of a bucket held out of all R11 fitting, or report the template-level overlap.

**Information barrier:**
- The planner reads one public file through `r6.public_roots('r10comp')`, which asserts the public schema exactly. The pilot roster has 36 rows, sha `4baa795b…`, in randomised order.
- The private index (`eval_inputs/PRIVATE_pilot.json`: root path + goal) is read only by `pilot.py jobs` / `analyze.py`, after `seal`.
- Open-file audit hook on every planning process; `trace.scan_tokens` finds no evaluator key in the traces; an AST test confirms `trace.py` / `hcap.py` open no file, import no physics / evaluator module and reference no private token.
