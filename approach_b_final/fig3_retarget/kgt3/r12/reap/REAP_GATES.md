# R12 REAP implementation gates

Code: official `elicited-preconditions/reap` @ d2ba23d (unchanged `reap/rl/av_star/{worker,utils,agent,training}.py`) + teammate shelf66
checker patch (`reap/domains/checker_info.py`, `confined_shelf.py`, `reap/eval/eval_protocol.py` only). Own copies: gvlab2
`~/naren_workspace/r12/reap`, Blackwell `~/r12/reap` (rsync of the R11 own copy, itself from learned_reap); the Python venv is a
read-only symlink to `learned_reap/reap/.venv` (gvlab2) / `yadu_bd/reap/reap/.venv` (Blackwell) — nothing is written there.

## G1 module usage, optimizer groups, gradients, updates (`gate.py`, `gate_G1.json`, CPU, 8 K<=3 TRAIN initial states)
Trainer optimizers exactly as `worker.py:506-512`: Adam(q_readout + q_pooling, lr 3.7e-4), Adam(q_gnn, lr 1e-4); loss = MSE(Q) + 0.1 x
on-trace policy CE (`worker.py:674`), grad clip 1.0, 5 steps with synthetic targets.

| module | params | in an optimizer | grad after backward | L2 change after 5 steps |
|---|---|---|---|---|
| q_gnn | yes | yes | yes (9e4-4.5e5, synthetic targets) | 0.159 |
| q_readout | yes | yes | yes | 0.085 |
| q_pooling | 0 (mask pooling, no parameters) | — | — | — |
| policy_gnn | yes | **no** | **none (never in a forward pass)** | 0 |
| policy_readout | yes | **no** | yes (0.05-1.1) | 0 |
| policy_pooling | 0 | — | — | — |

Conclusion: in official REAP the aux policy CE trains only the shared `q_gnn` trunk through a frozen, randomly initialised
`policy_readout`; `policy_gnn` is dead weight. Byte-identical `policy_gnn.pt` / `policy_readout.pt` between any two checkpoints of a
run (R11 Exp B observation) is therefore NATIVE behaviour, not a defect. Search (training WA* and test GBFS) uses Q only
(`search.py` calls no policy output). Q loss decreased 27577 -> 69 within 5 steps on a fixed tiny batch (fits).

## G2 K4/K5 encodability (`gate_G1_k45.json`)
10 R11 Exp B K4/K5 TRAIN roots (incl. 2 K5) converted with `r10/reap/prep.py write_problem` (label-free; same PDDL as REAP's pipeline):
all parse against `domain.pddl`, encode (56 Q rows for 10 initial states), forward + backward + update identical to G1. REAP's goal is
symbolic (`occupied goal_cell cyl_t0`); there is no depth cap or horizon input anywhere in training or GBFS (budget only).

## G3 resume / checkpoints
- Warm start (`WARMSTART_CKPT`) loads module weights only; Adam state, the frozen target copy, the replay buffer and the problem
  sampler's per-problem budgets / outcome statistics restart. The historical 12h model was assembled from 4 such segments
  (v4 part* -> v4_s1 1.2 h -> seg1 4.3 h -> seg2 6.0 h). R12 decision: **one uninterrupted 12 h (43,200 s) run per seed and arm**, no
  resume, so optimizer state is never reset; a run killed early is reported as incomplete, never stitched silently.
- Save: the trainer saves the model to the run dir every ~10 trainer iterations (`saving model`); the validator saves
  `checkpoint/checkpoint_<pass>` on a new validation best (306 val problems x up to 300 s => very few passes in 12 h, as in the
  historical runs). Native confined-shelf rule = final weights (REAP App. B.3); R12 uses the final weights of each run.
- `snap.py` copies the run's module files every 2 h with sha256 + per-module L2 / max-abs / relative diff vs the previous and first
  snapshot (`snapshots/<model>/snapshots.jsonl`), plus a final snapshot at exit.

## G4 conversion (D3 regression) — see `eval/` (prepared for R12.5)

## G5 R12-final inspection of the paused Arm B run + Blackwell migration (2026-12-01, directive §8)
**Inspected run:** gvlab2 `r12_reapB_s0_p2` (pgid 3333870, SIGSTOPped 06:35 IST), log `logs/r12_reapB_s0_p2.log`.
- Objective: unchanged official REAP trainer (d2ba23d `worker.py`/`training.py` + env-gated `patch_r12.py`): loss = MSE(Q vs WA*-trace
  bounded target from the per-iteration target copy) + 0.1 x on-trace policy CE; Adam(q_readout+q_pooling, 3.7e-4) + Adam(q_gnn, 1e-4);
  grad clip 1.0; buffer 20 chunks; confined.yaml hyper-parameters; adaptive per-problem budget (4096 + 1024/failure past 5, cap 16384);
  random exploration 0.2; worker time limit 60 s; teacher checker `yadu-shelf-no-overpass` (log line identical on both hosts).
- Arm: **extended arm B** = continuation of the original 12 h model `orig_12h` (q_gnn b4205fbd…, q_readout 8e869974…) on
  `trainv4_r12B_final` = the original K<=3 TRAIN 1,478 roots (original short-horizon training distribution retained) + 156 R12 frozen-manifest
  TRAIN K4/K5 roots (124 L4 / 32 L5; 0 VAL/TEST roots; manifest SPLIT_FROZEN 0d75c698…). Stage 1 (chunks 0-187) ran on the 127-root
  pre-freeze TRAIN snapshot `trainv4_r12B_s1b` (all of them TRAIN in the frozen manifest too; disclosed).
- Stages: REAP has one native training stage (a single actor/learner loop; no pre-training or separate policy stage). Its "schedule" is the
  experience amount; native = 3,707 chunks at <= 0.654 trainer iterations per chunk (historic 12 h run). Policy + Q both update: q_loss and
  policy_loss are logged every iteration, the policy CE back-propagates into the shared q_gnn trunk (G1). `policy_gnn`/`policy_readout`
  byte-identical to the 12 h model is NATIVE (never in an optimizer, G1), so this is **not** the R11 Exp B "Q-only" condition.
  The R11 Exp B degradation (8/117) came from a walltime-killed 3 h segment whose *validation-best* checkpoint from the first validation
  pass (an early partial model) was copied — i.e. arbitrary cutoff + early checkpoint, not a different objective.
- Update ratio at pause: iter 135 / 208 chunks / ~2,480 updates, iters/chunk 0.652 (<= native 0.654), updates/chunk ~11.9.
- Optimizer/replay/resume semantics: the resume file stores model weights, both Adam states (step counts 2,311) and the counters
  (i, total_data, total_backprops); the target copy is re-synced from the live model at the start of every iteration (no loss); the 20-chunk
  replay buffer and the per-worker problem-sampler statistics/budgets are NOT stored and restart empty/at 4,096 on resume (as in every
  historical segment boundary; disclosed). Resume files every 20 iterations; the p2 run resumed at i0=121 and was paused at iter 135, so
  the newest complete resume state is still **iter 120 / 187 chunks** (`r12_resume.pt`, sha256 31a7b6e7…). Iterations 121-135 /
  chunks 188-208 of p2 (weights at iter 130 saved without optimizer state) are discarded: ~21 chunks, < 1 % of the schedule,
  ~4 min of Blackwell time. Producing a fresher resume file would have required restarting gvlab2 sampling (thermal fault, benchmark host),
  so it was not done.
- Verdict: valid faithful extended arm; no protocol defect to correct other than the obsolete 10:00 IST cutoff (directive §6), now killed
  (gvlab2 PID 3333943, Blackwell PID 1432833).

**Migration (Blackwell `~/r12/reap`).** Bundle copy identical to gvlab2 (sha256 tree hashes of reap code/scripts/configs,
trainv4_r12B_final, lib66v2, dataset66, bd_samples, stage1 resume all equal). Venv: re-used the existing Blackwell REAP venv
`~/yadu_bd/reap/reap/.venv` (uv, Python 3.12.3; dist-info set identical to gvlab2's `learned_reap/reap/.venv` except py-spy; torch
2.14.0+cu130); `reap/.venv` symlink re-pointed; the aborted partial copy `venv_src/.venv` is unused. `scripts/train.py` puts the repo first
on sys.path, so our patched `reap` package is used (log shows `R12 RESUME`/`R12 RESUMED` lines from the patch). `parity.py`: same
resume file, 8 fixed TRAIN initial states (51 Q rows): max |ΔQ| gvlab2 vs Blackwell 7e-7 (CPU) / 1e-6 (GPU), policy 1e-6, parameter
delta after one restored-Adam step equal to 1e-9 (norm) — weights, optimizer state and outputs match (`parity/*.json`).
Run: `r12_run.sh` with taskset 0-19 nice 10 (only difference to gvlab2), 18 workers, no thermo2 (Blackwell cooling normal);
`thermo_bw.sh` guard pauses 9 workers at episode boundaries at CPU pkg >= 95 C / GPU >= 87 C.
- **Exposure finding (stage 1):** 2 of the 127 stage-1 snapshot roots, `3ds66-lap3-w0151-s013-r8bk4j4` (L4) and `…-r8bk4j4-k5j2` (L5),
  family `3ds66-lap3-w0151-s013`, were moved to **VAL** by the frozen manifest (not in `trainv4_r12B_final`). The stage-1 run sampled the
  L5 root once (worker 10, 2026-11-30 23:03, solved, 9 actions) -> its experience is in the Arm B weights. Both roots of that family are
  therefore excluded from Arm B checkpoint selection (Arm B selection VAL = 61 of the 63 R12 VAL long roots) and must be flagged
  "Arm B training-exposed" in any VAL table. No TEST/benchmark root was ever in any Arm B training list.

## G6 Superseded / degraded REAP results (kept, not final)
- **R11 Exp B "REAP fine-tune" 8/117** (`naren/r11-baseline-audit` ac49437298, Table I(b) col. 3 ec11c86288): 3 h walltime-killed
  segment, validation-best checkpoint from the first validation pass copied (early partial model). SUPERSEDED as the extended-training
  comparison by R12 Arm B; it stays in the R11 artifacts as a disclosed degraded partial fine-tune, never as "REAP retrained on K4/K5".
- **R12 stage-1 / p2 partial Arm B weights** (gvlab2 `outputs/model/confined_s0_30-11_20-10-31_472882` = 187 chunks,
  `confined_s0_01-12_05-44-23_418878` = iter 130 weights of p2): intermediates of the same run at 5 % of the schedule, thermally limited
  (~21 chunks/h on gvlab2). Never evaluated; not results. Kept on gvlab2.
- **Arm A** = original fully trained 12 h model `orig_12h` (unchanged; evaluated by INVENTORY+EVAL). **Arm B** = the Blackwell
  continuation `r12_reapB_s0_bw` to 3,707 chunks. Matched short-only control (Arm C): not run (directive §8 asks for original + extended only).
