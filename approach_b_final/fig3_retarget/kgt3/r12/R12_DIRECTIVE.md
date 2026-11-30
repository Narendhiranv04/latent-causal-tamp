# R12 — Faithful Baseline Reconstruction, Complete Retraining and Final Evaluation

## 0. Objective

The R11 experiments are complete. However, the additional long-horizon training experiments for REAP, DISCO and NOR are not sufficiently convincing because of incomplete training, implementation adaptations and remaining fidelity concerns.

R12 must resolve these issues comprehensively.

The objective is NOT to preserve LEGOLAS's current performance advantage. The objective is to obtain the strongest scientifically defensible implementations of all competing methods under the shared benchmark formulation, even if their performance substantially improves and approaches or exceeds ours.

Correctness, faithfulness, reproducibility and fair comparison take priority over favorable results.

Additional training, data generation and evaluation are authorized. Training and physical training-data collection can be distributed across any available authorized servers. All physical development validation and final benchmark evaluation must be performed on gvlab2.

Do not impose another arbitrary overnight deadline that leaves models partially trained.

## 1. Repository and experiment isolation

Repository: `Narendhiranv04/latent-causal-tamp`

Inspect:

- `naren/r11-adaptive-termination`, including commit `ec11c86288` and subsequent report consolidation if available.
- `naren/r11-baseline-audit`.
- All original baseline implementation branches.
- The original REAP adaptation and its training repository.

Read, at minimum:

- `approach_b_final/fig3_retarget/kgt3/r11/R11_FINAL_REPORT.md`
- `approach_b_final/fig3_retarget/kgt3/r11/BASELINE_AUDIT_REPORT.md`
- `approach_b_final/fig3_retarget/kgt3/r11/baseline_audit/BASELINE_RERUN_PROTOCOL.md`
- `approach_b_final/fig3_retarget/kgt3/r11/reports/a3_tables/TABLE_I_b_117.md`
- Original baseline ADAPTATIONS.md files.
- Original training configurations, checkpoint selection rules, data manifests and physical verification implementations.

Create a new isolated branch, preferably `naren/r12-faithful-baselines`, containing the relevant corrected R11 implementation.

Create a minimal R12 artifact directory. Avoid unnecessary duplication of existing code and datasets.

Preserve every historical result and checkpoint. Do not overwrite or retrospectively redefine R11.

Do not merge branches.

The LEGOLAS architecture, trained core checkpoints, search objective and frozen adaptive stopping model must remain unchanged. No tuning of LEGOLAS against R12 outcomes is permitted.

## 2. Phase R12.0 — Original-method fidelity audit

Before launching expensive retraining, thoroughly inspect the original papers and official implementations of:

1. E-M4M.
2. MO-SeGMan.
3. MS-MCTS.
4. REAP.
5. DISCO.
6. Neural Object Retrieval (NOR).

Record official source URLs, paper versions, repository commits and relevant implementation references.

For each method, map the original methodology onto our adaptation:

- Input representation.
- Object selection.
- Placement generation.
- Physical motion planning.
- Training supervision.
- Policy and value models.
- Loss functions.
- State transitions.
- Search algorithm.
- Search depth and horizon handling.
- Termination.
- Failure recovery.
- Use of physical feedback during inference.
- Final plan generation.

Classify each difference as:

A. Necessary adaptation to the common benchmark.

B. Harmless implementation difference.

C. Potentially performance-affecting deviation.

D. Confirmed implementation defect.

Resolve all material C and D differences wherever compatible with the benchmark. Preserve original methodological mechanisms wherever possible.

Do not introduce our cVAE, XY model, compositional energy, learned action pool, reference witnesses or other LEGOLAS-specific advantages into a baseline.

Do not invent additional baseline algorithms and present them under the names of the original methods.

If multiple legitimate interpretations exist, document them and select the primary interpretation using original-method fidelity and independent development evidence only.

Distinguish faithful method implementations from restricted-grid adaptations. Where a native capability cannot be represented in our benchmark, explicitly disclose it.

Produce `R12_FIDELITY_AUDIT.md` with source-level evidence.

## 3. Phase R12.1 — Common horizon and physical contract

Use a common maximum global rearrangement horizon H_max = 12 for both short and long test scenes.

The maximum horizon is an upper bound, not a requested solution length.

No method receives ground-truth K, reference repair length, blocker identities, successful witness actions or evaluation labels.

Audit every location where a horizon restriction may exist:

- Data generation.
- Legal action enumeration.
- Sequence validation.
- Model input features.
- Environment transitions.
- Training rollouts.
- MCTS depth.
- Distillation targets.
- Replay.
- Inference.
- Candidate retention.
- Result conversion.
- Physical verification.

Specifically recheck the R11 defects involving:

- `disco_grid/data.py`
- `disco_grid/env.py`
- `disco_grid/evaluate.py`
- `disco_grid/policy.py`
- `disco_grid/distill.py`
- NOR policy and graph legality checks.
- REAP result conversion and output handling.

Search systematically for hardcoded three-action restrictions and training/inference horizon mismatches.

Do not indiscriminately remove every occurrence of the number three. Distinguish genuine architectural dimensions and intended local training restrictions from accidental global limits.

Retain the shared monotone benchmark contract for the primary comparison.

Audit whether the current common action grammar unnecessarily prevents methods from using essential native mechanisms. If unavoidable, identify the resulting methods as restricted-grid adaptations rather than claiming unrestricted native performance.

Do not introduce method-specific physical success criteria.

Review the chunk-boundary reference configuration distinction: LEGOLAS may return chunked plans, whereas baselines may return continuous carried-state plans. Verify that both are checked under a physically valid common execution and success contract without imposing unnecessary LEGOLAS-specific resets on baselines.

## 4. Mandatory implementation gates

Before expensive training, each baseline must pass development-only correctness checks.

Use independent DEV examples with reference lengths 1, 2, 3, 4 and 5, and longer examples if available.

Verify:

- The environment accepts valid sequences beyond three relocations.
- The model can represent and emit variable-length plans.
- Valid actions remain available at depths four and five.
- All relevant checkpoint and observation representations support the declared horizon.
- Positive physical control sequences survive the complete adapter and verifier.
- Deliberately invalid actions are correctly rejected.
- Every baseline's predictions are converted without dropping or overwriting scenes.
- Root identifiers, object identifiers, cell indices and world coordinates are consistent.
- Terminal success and failure correspond to the intended physical conditions.
- No method receives oracle information.

Reference witnesses may be used only in explicit environment, representation and verifier positive-control tests. They must never be supplied to the planner during normal inference.

For learned methods, additionally test that the training implementation can fit a small independent debugging dataset and that intended trainable parameters actually receive gradients.

Do not demand that a learned model solve every DEV scene as an implementation correctness condition. Distinguish modeling limitations from actual code defects.

Maintain automated regression tests for every repaired defect.

## 5. Phase R12.2 — Training and validation dataset construction

Retain the eligible original K <= 3 training data for each learned baseline.

Construct a shared additional K = 4 and K = 5 training corpus, initially targeting:

- Approximately 100 independent K = 4 training roots.
- Approximately 100 independent K = 5 training roots.
- Approximately 60 independent long-horizon validation roots, balanced across K = 4 and K = 5 where practical.

These are initial targets, not rigid stopping rules. Increase data collection in reasonable stages if development learning curves or experience coverage justify it.

First inventory and reuse existing eligible artifacts:

- The previous 79 Experiment B training roots.
- The 41 roots excluded by the previous cutoff.
- Other existing physically verified long-horizon training scenes.

The previous cutoff remains binding for R11. R12 is a separate experiment and may reuse later-generated scenes only after freezing a new inclusion rule and completing provenance checks.

Avoid generating duplicate data unnecessarily.

Ensure disjointness by parent family, scene geometry signature, derivation lineage and relevant scene identifiers.

Exclude every historical benchmark, fresh AUDIT/TEST and reserved R12 evaluation family from training and checkpoint selection.

Separate TRAIN and VAL before collecting method-specific training labels.

Do not incorrectly treat reference repair length as certified minimum repair length unless minimality has actually been established.

Retain known infeasible, no-operation and partially observed training examples where appropriate for the respective original method.

Do not treat a planning timeout as certified physical infeasibility unless justified by the specific label semantics.

Use shared root scenes for additional training, while allowing each method to generate its own method-appropriate supervision.

Produce:

- `R12_DATASET_MANIFEST.json`
- Family-disjointness report.
- K-wise distributions.
- Data provenance and generation-cost summary.
- Physical supervision acceptance and rejection counts.

Freeze the inclusion and split rules before further model selection.

## 6. Matched learned-baseline configurations

For each learned method, maintain two primary arms:

### Arm A — Short-trained variable-horizon inference

Train on K <= 3 data only.

Use variable-horizon inference with H_max = 12.

### Arm B — Extended-training variable-horizon inference

Train on the same eligible short-horizon corpus plus the shared K = 4/5 training corpus.

Use the same inference procedure and H_max = 12.

Where architecture, horizon encoding or observation representations are corrected, regenerate both arms using the corrected architecture.

Preserve existing checkpoints as historical controls, but do not compare a newly redesigned extended-training model against an incompatible old model and attribute all differences to additional long-horizon training.

Include matched short-only continued-training controls where necessary to distinguish the effects of additional optimization from additional long-horizon data.

Use seeds 0, 1 and 2 for each primary learned arm wherever computationally practical. If REAP's training cost prevents three full seeds, prioritize a complete valid training run over three incomplete runs and explicitly report the limitation.

Select checkpoints using independent validation, never benchmark outcomes.

## 7. Phase R12.3A — REAP

REAP is the highest-priority learned baseline.

R11 showed:

- Original model: 29/117.
- Original model under the matched fine-tuning evaluation harness: 28/117.
- Partial fine-tuning: 8/117.
- Policy GNN and policy readout remained byte-identical.
- Only Q-network parameters changed.

Do not use the degraded partial checkpoint as the starting point for the primary retraining experiment.

Inspect the original REAP training schedule and implementation. Determine why the previous validation-selected checkpoint contained unchanged policy weights.

Verify:

- Optimizer parameter groups.
- Trainable and frozen modules.
- Gradient presence and magnitude.
- Policy and Q-network loss computation.
- Actual parameter updates.
- Alternating or staged training, if required by the original method.
- Checkpoint saving and validation selection.
- Resume behavior, optimizer state and scheduler state.

Complete the original intended training schedule so that all required policy and Q-network training phases occur.

Do not modify the original training objective merely to improve benchmark performance.

Retain short-horizon replay while adding long-horizon training supervision.

Initially allocate a training budget comparable to the original complete training run, approximately 12 hours on its historical hardware configuration, adjusted according to measured throughput and the actual native training schedule.

This is a resource-planning estimate, not a mandatory termination time.

Use resumable checkpoints and extend training if independent development learning curves indicate incomplete optimization.

Record policy and Q-network parameter hashes and parameter-difference statistics at every major checkpoint.

Evaluate both short and long development performance. Diagnose catastrophic forgetting and incomplete training.

Where useful, compare the original model, matched short-only continuation and mixed-horizon continuation.

Only use a fully completed, valid training checkpoint as the primary extended-training REAP result.

If a valid full training run performs worse than the original model, retain the result honestly.

## 8. Phase R12.3B — DISCO

The previous long-horizon experiment used only one experience-collection round.

Of 79 new training scenes, only 29 yielded verified solutions, producing 53 successful terminal nodes.

The horizon input remained saturated at three even after long-horizon training.

First establish the faithful mapping from the original DISCO methodology to our grid benchmark.

Inspect:

- Original action representation and generative components.
- MCTS collection.
- Reward and value targets.
- Policy distillation.
- Selection of successful or feasible edges.
- Inference procedure.
- Any native online search, feedback or recovery mechanism.

Correct the remaining horizon representation for newly trained models. Use a consistent representation across training and inference, based on the original method where possible.

Do not supply the reference required K.

Train both short-only and mixed-horizon arms using the corrected representation.

Complete at least two MCTS experience-collection and distillation rounds for the extended-training model, unless the original method specifies a different schedule that is more faithful.

Use the newly trained policy and value models for subsequent collection as appropriate.

Retain both positive and negative experience according to the original training methodology.

Do not assume successful-only distillation is the correct primary formulation without checking the original method.

Measure:

- Number of independent training roots.
- Number of completed search trees.
- Verified successful paths.
- Successful path-length distribution.
- Per-depth supervision coverage.
- Unique states and action diversity.
- Policy and value loss.
- Development physical success.
- Physical failure phase.
- Inference rollout lengths.

Use collection budgets sufficient to obtain meaningful long-horizon supervision. Do not terminate after a fixed number of trees if the resulting data contains almost no usable positive experience.

Use independent validation and learning curves to determine whether additional collection rounds are beneficial.

Restore the original inference procedure wherever compatible. Preserve its original use or non-use of online simulation.

If an additional search-enabled or physically validated inference variant is introduced, label it separately rather than silently replacing the original method.

Do not constrain DISCO to our learned proposal pool.

## 9. Phase R12.3C — Neural Object Retrieval

The R11 results suggest major failure in candidate generation and termination.

The previous adaptation introduced a learned STOP head and used collision-ignorant reference-path supervision.

Verify the original Ren and Qureshi methodology and implementation.

Audit whether our OSNet and RPNet architectures, labels and rollout mechanism faithfully implement the original method.

In particular:

- Restore appropriate reference-trajectory and obstacle-selection supervision.
- Restore appropriate relocation-region supervision.
- Verify relative geometry and coordinate conventions.
- Verify physical reachability checks.
- Verify execution-state updates.
- Verify native termination when the target becomes retrievable.
- Preserve any original recovery or retry mechanism compatible with the benchmark.

Do not require a learned STOP head if the original method uses physical reachability-based termination.

The primary NOR implementation should follow the original retrieval procedure as closely as the common benchmark allows.

Retain the previous learned-STOP open-loop implementation as a separately named diagnostic, not necessarily as the primary baseline.

Count every inference-time reachability check and relocation planning call toward its total planning cost.

For any retained learned-STOP diagnostic, obtain independently verified initial, intermediate and terminal labels. Do not fabricate negative labels for unresolved intermediate states.

Resolve the discrepancy between the R11 frozen STOP-label protocol and the actual report.

Retrain OSNet and RPNet on both short-only and extended-training data using corrected supervision.

Evaluate seeds 0, 1 and 2.

Track object-selection accuracy, destination validity, reachable relocation rate, target reachability, abstention and termination reasons.

Distinguish failures caused by the original method from failures introduced by our grid adaptation.

## 10. Phase R12.3D — Analytical baselines

Audit E-M4M, MO-SeGMan and MS-MCTS against their original algorithms.

Verify that the previous shared validator correction is active throughout the actual physical execution path.

Inspect all differences involving pushing versus pick-and-place, continuous versus discrete placement, search-state representation, blocker estimation and termination.

Correct unintended restrictions.

Run every analytical method using the same H_max = 12 on both short and long evaluation scenes.

Do not supply reference K or artificially reduce the horizon for short-reference scenes.

Retain the previous 300 CPU-second planning cap as a reference operating point, subject to the final resource-comparison protocol.

Where useful, use common anytime wall-time checkpoints to expose performance under varying compute budgets.

Analytical methods are not trained, so extended-training columns are not applicable.

## 11. Resource allocation and parallel execution

Training and training-data generation may be distributed across any available authorized servers.

All physical development validation and final benchmark inference and verification must occur on gvlab2.

Before launching jobs:

- Inventory available CPU cores, GPUs, RAM and storage.
- Check competing workloads and thermal limits.
- Measure physical collection and training throughput.
- Estimate resource requirements separately for each phase.
- Record the worker allocation and expected bottlenecks.

Parallelize independent pipelines.

Run REAP training concurrently with DISCO experience collection and NOR supervision generation.

Use GPU resources for neural training where supported.

Use available CPU servers for physical data collection and label generation.

Use deterministic sharding, shared immutable manifests and collision-free output namespaces.

Cache valid physical outcomes only when scene, action, configuration, chunk-boundary and verification semantics match exactly.

Do not reuse stale results when the underlying physical contract has changed.

Use resumable checkpoints, atomic writes, heartbeat logs and reliable failure recovery.

Avoid CPU oversubscription, thermal throttling, duplicated generation and unnecessary data transfers.

Reserve sufficient gvlab2 resources for development validation and final evaluation.

Do not silently terminate a training pipeline because a previously estimated completion time has elapsed.

If a material resource constraint prevents completion, report the exact blocker, actual completed training phases and remaining requirements. Never describe incomplete training as fully completed retraining.

## 12. Phase R12.4 — Development validation and checkpoint freezing

Before final testing, evaluate each learned method on independent short- and long-horizon development scenes.

Report:

- Physical corrective success.
- X and Y failure counts.
- Abstention and timeout.
- Returned plan lengths.
- Training and validation losses.
- Per-seed performance.
- Compute consumption.
- Learning curves.
- Evidence of convergence or training instability.
- Evidence of catastrophic forgetting.
- Correctness of termination and state transitions.

Do not require the baseline to exceed a predetermined benchmark success rate before allowing evaluation.

Scientific readiness is determined by implementation correctness, completion of the intended training procedure, valid checkpoints and a reasonable independent validation process.

Poor but valid performance is an acceptable experimental outcome.

Where development evidence reveals a genuine implementation defect, fix it and repeat the affected development checks.

Do not tune using historical benchmark or fresh-test outcomes.

Freeze architecture, configuration, checkpoints, seeds, inference settings and evaluation protocol before running the final test.

Produce `R12_FREEZE.json` containing hashes and complete provenance.

## 13. Phase R12.5 — Final evaluation on gvlab2

Evaluate:

- The existing short benchmark, retaining exact corrective and non-corrective denominators.
- The existing 99 reference-long benchmark roots.
- The existing 18 additional long roots.
- A new independently generated and sealed long-horizon test cohort, initially targeting 40–60 roots if resources permit.

The existing 117 long roots are now outcome-exposed relative to R12. Preserve their historical exposure categories but do not describe them as completely blind to this redesign.

Keep the new sealed cohort separate from all training and validation.

Include both frozen LEGOLAS fixed-budget MCTS and adaptive MCTS. Retain the frozen recursive results as additional comparisons if required, but do not modify their methodology.

If gvlab2 cannot support the original LEGOLAS hardware configuration, explicitly document the issue and preserve appropriate historical comparisons rather than silently changing the meaning of runtime measurements.

All methods must receive the same public scene and task information.

Methods may use their native physical feedback during inference, where appropriate. Such feedback is part of planning and must count toward the planning budget.

After each method completes its planning procedure, seal its selected plan and relevant planning trace before running the independent final verifier.

Do not allow independent verification results to influence candidate selection, checkpoint selection or test-scene reruns.

Use the common physical success verifier with appropriate execution semantics.

Record physical planning failures, endpoint feasibility failures, replay failures, timeouts, abstentions, contract failures and unresolved outcomes separately.

Treat unresolved evaluation jobs explicitly. Do not silently omit them from denominators.

## 14. Runtime and computational fairness

Instrument:

- End-to-end corrective planning wall time.
- CPU process time and CPU-core seconds, including child workers.
- GPU device, usage and process wall time.
- Physical planning calls.
- Physical simulator calls.
- Neural inference calls.
- Search nodes.
- Candidate evaluations.
- Peak RAM and VRAM.
- Returned action count.
- Independent verification time.

Separate corrective planning time from final robot execution duration and independent evaluation overhead.

For methods that use physical planning internally, include those internal calls in their planning time.

Report anytime success at common wall-time checkpoints where the algorithms support meaningful checkpointing.

Do not claim equal compute merely because methods have the same nominal timeout.

Distinguish CPU-only and GPU-assisted configurations.

Retain method-native evaluation budgets where necessary, and provide matched resource comparisons where practical.

## 15. Phase R12.6 — Final tables and statistical analysis

Produce the final Table I(b) with:

- Short-reference performance, K <= 3.
- Reference K = 4 performance without long-horizon training.
- Reference K = 5 performance without long-horizon training.
- Reference K = 4 performance after extended training.
- Reference K = 5 performance after extended training.
- Aggregate performance over the 117 historical long roots.
- Results on the new independent sealed cohort.

Report analytical methods as non-learning-based comparisons. Do not call them OOD models.

For every learned method report:

- All individual seed results.
- Mean and standard deviation across seeds.
- Exact denominators.
- Confidence intervals.
- Paired comparisons where supported.
- Performance before and after additional training.
- Short-horizon retention.
- Training cost and supervision volume.

Use scene-family-aware uncertainty estimates where appropriate.

Do not treat multiple seeds evaluated on identical scenes as independent test scenes.

Include the distinction between LEGOLAS's locally trained core models and its separately trained long-aware stopping estimator.

Keep the best defensible original baseline configuration visible even if extended training performs worse.

Never omit a valid stronger baseline merely because it weakens the relative advantage of LEGOLAS.

Retain the previous incomplete and invalid R11 results in a clearly identified historical appendix.

If improvements occur, explain them using actual implementation changes, training evidence and failure diagnostics.

If retrained methods remain unsuccessful, distinguish confirmed methodological limitations from plausible but unverified explanations.

## 16. Required artifacts

Produce:

- `R12_PLAN.md`
- `R12_FIDELITY_AUDIT.md`
- `R12_DATASET_MANIFEST.json`
- `R12_RESOURCE_LEDGER.jsonl`
- `R12_IMPLEMENTATION_GATES.md`
- `R12_TRAINING_REPORT.md`
- `R12_FREEZE.json`
- `R12_FINAL_REPORT.md`
- `R12_MANUSCRIPT_TABLES.tex`
- Machine-readable per-scene results and complete aggregate tables.

Maintain visualizations throughout the work:

- Before/after adaptation behavior.
- Valid and invalid long-horizon rollout examples.
- Training curves.
- DISCO collection coverage.
- REAP parameter update and learning diagnostics.
- NOR object/destination and reachability diagnostics.
- Failure-phase distributions.
- Success versus computational budget.
- Returned length distributions.
- Final benchmark comparisons.

Keep the directory structure minimal and reuse existing implementation components where appropriate.

## 17. Execution instructions

Begin by inspecting the repositories, source papers, existing artifacts and available servers.

Commit the detailed R12 plan and initial fidelity audit.

Then proceed through the implementation gates, data preparation and parallel training pipelines. Do not stop after simply producing another plan.

Use the authorized servers efficiently. Continue independent pipelines while others are collecting data or training.

Provide periodic concise status reports containing actual completed work, running jobs, resource usage, current blockers and newly established evidence.

Do not provide speculative success forecasts.

Stop all R12 jobs after completion. Confirm no orphan workers or untracked processes remain.

Commit and push the completed work without merging.

The final response must provide the branch, commit hashes, final tables, all remaining limitations and a clear determination of whether each baseline is now a faithful and adequately trained implementation.

The success criterion of R12 is a trustworthy comparison, not a predetermined numerical advantage for LEGOLAS.
