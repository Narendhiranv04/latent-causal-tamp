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
