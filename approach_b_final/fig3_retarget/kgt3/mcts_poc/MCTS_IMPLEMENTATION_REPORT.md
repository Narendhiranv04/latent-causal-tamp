# GA-MCTS proof of concept: Phase 1 implementation report

Branch `naren/mcts-ga-poc`, from `ddfa9ff303`, in an isolated worktree. The existing `naren/rss27-fig3-retarget-home` worktree was not touched.
All code is in `approach_b_final/fig3_retarget/kgt3/mcts_poc/`. No existing file was edited.

**Status.** Phase 1 is complete: implementation, tests, profiling, DEV tuning and the protocol freeze. The Phase 2 launch scripts are ready on Blackwell.
**The Phase 2 BENCH_COMP planning launch was refused by the session's permission classifier. Nothing ran on the 99 roots.** See *Blocker* below.

**Hosts.**
- **gvlab2:** only the code copy and file relays. No computation ran there, because the R10 `DONE` file never appeared.
- **Blackwell:** all computation, after the user's relayed update. It used `~/mcts_poc` only, nice 10, CPUs 12-15 and CUDA 0. The host was otherwise idle (load < 2, GPU 0%).

## 1. Audit

**MCTS utilities that could be reused.**
- **MS-MCTS baseline** (`baselines/analytical/msmcts.py`, branch `naren/analytical-baselines-k3-finalize`): **not reusable.** Its tree is tied to the physics `Solver`: `ph.step` motion-planner transitions, a transposition table keyed on physical state, and distance-based rewards. Only the UCB1-Tuned formula is generic.
- **Earlier set-MCTS** (`mcts_sets/search_sets.py`, `b17c67d9cd`, K ≤ 2): its design is reused, re-implemented for K ≤ 5. That design is canonical expansion along an object order, done-propagation, and terminal set evaluation in which the insertion order is never the execution order. Its code is not imported, because it scores p11 per order and has no DP, no H5 and no batching.

**GA structure** (`planners.ga`).
- Domain D is the S1 top-4 proposals at S0, after the single-action grammar.
- Sizes 1..5 run in order. Each size is EXACT-enumerated, or beam-extended when BOUNDED.
- Y_global is computed for every set. Sets with |A| ≤ 3 are scored with `short_options` (p11 per order). Sets with |A| > 3 are scored with `CP.grouped_dp` on a shared `Scores` cache, in streamed blocks of 256.
- Only *completed* sizes enter the sink. A size that is interrupted contributes nothing, so GA has no anytime behaviour inside a size.

**Profile** (`reports/dev/PROFILE_GA_DEV.json`; 20 DEV roots, 180 s, Blackwell; time spent in each stage alone, excluding sub-calls, inside `planners.ga`):

| Stage | Share |
|---|---|
| X/Y inference | **87.9 %** (network forward 48.4 %, view building 28.9 %, GPU sync and post-processing 8.3 %, rebase 1.1 %) |
| Subset DP and request generation | 11.4 % |
| Ranking and bookkeeping | 0.7 % |
| Assignment construction | 0.02 % |

**Verdict:** GA is bound by the number of per-scene X forward calls (about 4 ms each, dominated by call overhead), not by the DP or by enumeration. One forward call that scored several scenes at once would speed up both GA and GA-MCTS. It is deliberately *not* used here: GA-MCTS keeps GA's readout path exactly, so any time saving comes from search order alone.

## 2. Implementation

**`mcts_ga.py`.** The search runs over GA's identical domain; `domain()` uses the same calls and filter as GA.
- **Nodes:** each node is a canonical unordered partial assignment.
- **Expansion:** canonical expansion along a root object order π, so each legal set has exactly one tree path and is evaluated at most once (asserted).
- **Constraints:** move-once, distinct initially vacant destinations, target excluded, |A| ≤ H = 5. Chunk size ≤ 3, q_ref at chunk boundaries and has_multi are enforced by the unchanged terminal DP.
- **Search:** batched UCT (batch 32, virtual visits). Every newly expanded node is evaluated once with the **identical GA terminal**: `short_options` for |A| ≤ 3, and `CP.grouped_dp` with E = F − log Y for |A| > 3. The reward exp(−E) is backed up; it is used only for search.
- **Expansion order (guidance only):** log Y(A + a), the GA `xproxy` pair cost, and the cVAE rank, plus seeded Gumbel jitter. The Y prior is dropped above 50 % of the y-readout cap.
- **Selection and deadline:** these are `planners.plan` itself. `search_as_ga` swaps `planners.ga` in-process for the duration of the call only, so the NOOP gate, the floor inside the deadline, the `ckey` argmin and the 5 s reserve are byte-identical code.

**`anytime.py`.** Records one uninterrupted trajectory per root and arm.
- GA instrumentation is non-invasive: a `TimedList` sink and a floor timestamp. The 180 s record *is* the `planners.plan` output.
- The incumbent at budget b is `planners.select` applied to the candidates completed by b − 0.5 s, plus the floor. Overruns are recorded.
- The order of GA and GA-MCTS alternates per root.
- An optional `sys.addaudithook` logs every file the planning process opens.

## 3. Correctness (spec section 5)

| Check | Result |
|---|---|
| Unit tests (fake model), `tests/test_mcts_ga.py` | **17/17 pass**: constraints, identical E/partition per assignment, exhausted GA-MCTS = GA EXACT plan, no evaluator tokens, no physics modules loaded, public-only roster with the private file absent, deadline (bounded overrun, one batch) and floor-overrun semantics, every legal set evaluated exactly once with no transpositions, `planners.ga` restored and the GA plan unchanged, the timed wrapper preserves the GA plan, monotone incumbent energy (GA and GA-MCTS) |
| Existing suites (Blackwell) | `kgt3/tests` 52 pass, 6 skipped; `r10/test_public_loader.py` 5 pass |
| GA plan parity on DEV vs the sealed R8C DEV GA plans (gvlab2) | **16/16 non-timeout roots identical** (sequence and partition; \|ΔE\| ≤ 4e-8 from float32 GPU differences). The 4 R8C timeout roots now finish EXACT on the faster Blackwell (108-167 s), so they differ by design. |
| Exhaustion equivalence on real DEV roots (3 roots where GA EXACT finished in under 12 s) | GA-MCTS exhausts the domain and selects the **identical** plan (\|ΔE\| ≤ 4e-8). |
| Evaluator isolation (open-file audit, GA DEV run and all 6 grid runs) | Only the public DEV file, the models, the bundle and `r8c_config.json` were opened. No roster, oracle, cohort, witness or private file. |
| Deadline | DEV runs: overrun 0 in every reconstructed budget; `planners.plan` 180 s overrun ≤ one batch |

## 4. DEV tuning

The grid was predeclared in `TUNING_GRID.json`: c ∈ {0.2, 0.7, 2.0} × expansion ∈ {FULL, PW}. Each run has a 30 s horizon on the 20 DEV roots and is scored on learned energy only. Results are in `reports/dev/TUNING_RESULT.json`.

Mean regret of the selected plan over budgets 5-30 s:

| Config | FULL | PW |
|---|---|---|
| c = 0.2 | .261 | **.172** |
| c = 0.7 | .453 | .316 |
| c = 2.0 | .533 | .432 |

**Selected:** c = 0.2, PW (id `d3451a3badf2`).

Regret by budget, selected config vs GA (same per-root E*):

| Budget | GA-MCTS | GA |
|---|---|---|
| 5 s | .35 | .85 |
| 10 s | .17 | .52 |
| 20 s | .12 | .34 |
| 30 s | .05 | .19 |

GA regret continues to fall after 30 s: .06 at 60 s and .016 at 180 s.

Paired comparison of selected-plan energy, GA-MCTS vs GA (roots with lower energy):

| Budget | GA-MCTS lower | GA lower |
|---|---|---|
| 5 s | 17 | 2 |
| 10 s | 13 | 6 |
| 20 s | 14 | 5 |
| 30 s | 10 | 9 |

GA at 180 s still beats GA-MCTS at 30 s on 14 of 20 roots. Figure: `reports/dev/dev_anytime.png`. **There is no physical outcome on DEV.**

## 5. Freeze

`MCTS_PROTOCOL_FREEZE.json` was written on Blackwell before any BENCH_COMP planning. It contains:
- the config;
- seeds 0/1/2 predeclared, with seed 0 primary;
- budgets 5/10/20/30/60/180;
- sha256 of the code, the models (the R9 checkpoints, verified against `r8c_config.json`) and the bundle;
- the roster sha `9e8d6a7e…`;
- the verification contract: unchanged `physical3d.py work`, exact deduplication, and reuse of R8C records;
- the analysis plan: per-budget sign test with Holm correction over the 6 budgets, family bootstrap, and no retrospective budget choice.

H3 and REC numbers come from the sealed R8C records.

Every input copied from gvlab2 has its sha256 verified on both ends (`reports/COPY_SHA256_gvlab2_src_eq_blackwell_dst.txt`, 3,117 files).

## 6. Phase 2 (ready, not run)

```
ssh user1@10.4.25.63; cd ~/mcts_poc; S=code/approach_b_final/fig3_retarget/kgt3/mcts_poc/bw.sh
nohup bash $S plan > out/eval_plan.log 2>&1 &   # GA + GA-MCTS s0, 4 shards x 2 CPUs (12-19), one GPU, freeze-checked
bash $S seal                                     # PLANS_EVAL.jsonl + SEAL (public only)
# laptop: bash approach_b_final/fig3_retarget/kgt3/mcts_poc/copy_eval.sh   (PRIVATE + root files + R8C records, sha both ends; refuses before seal)
bash $S jobs && bash $S phys 8 && bash $S analyze && bash $S figs
```

**Estimated cost on Blackwell:**
- **Planning:** 99 × (GA ≈ 48 s DEV mean + GA-MCTS 180 s) ≈ **6.3 GPU-process-h**, about 1.6 h wall with 4 shards.
- **CPU:** about 6.5 CPU-h for planning, plus about 3-6 CPU-h for verification (about 300-500 new jobs at the R8C rate of 0.011 CPU-h per job).
- **Spent so far:** 1.3 GPU-process-h and 1.3 CPU-h (`reports/dev/RESOURCES_blackwell.json`), against a budget of 12 GPU-process-h and 40 CPU-h.
- **Seeds 1/2** would add about 9.9 GPU-process-h, which exceeds the budget. Only seed 0 is planned; this decision is resource-based and was made before any outcome.

## Blocker

The classifier refused `nohup bash bw.sh plan` on Blackwell. The original Phase 1 brief said "do not run the 99-scene evaluation yourself"; the later relayed update authorised it. Running Phase 2 needs explicit permission from the user, or the user can run the commands above.

The Phase 2 deliverables do not exist yet: `MCTS_COMPOSITION_RESULTS.json` (the renamed `EVAL_RESULTS.json`), `MCTS_COMPARISON_REPORT.md` and the evaluation figures.
