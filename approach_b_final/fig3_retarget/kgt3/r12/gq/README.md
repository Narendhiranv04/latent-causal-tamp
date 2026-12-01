# gvlab2 evaluation queue (R12)
Q=/home/projects/long-horizon/naren_workspace/r12/gq on gvlab2. Owner: INVENTORY+EVAL stream. Code: runner.py (docstring = contract), start.sh, submit.sh.
- Submit: write `pending/<prio>_<stream>_<name>.sh` via temp name + mv (or `bash $Q/submit.sh job.sh 1 nor nor_s0_117`). prio 1..3, lexicographic.
- Job env: GQ_LANE, GQ_CPU, GQ_JOB, GQ_OUT (cwd, = $Q/out/<name>), GQ_CONC; threads forced to 1; pinned to one physical core. Must be idempotent/resumable.
- `#GQ exclusive` line in the job = run alone (timing-clean). Records: $Q/jobs.jsonl (lane/cpu/concurrency/wall/CPU-s/Tctl/paused_s). Live: $Q/state/status.json, $Q/state/tctl.log, $Q/runner.log.
- Control: touch $Q/ctl/STOP (drain), echo 3 > $Q/ctl/max_lanes, echo 2 > $Q/ctl/lanes_fixed.
- Stop: kill the loop pgid (ps for 'until /usr/bin/python3'), or touch ctl/STOP to drain.
## Planning hosts (user decision 2026-12-01: plan elsewhere, verify on gvlab2)
- gvlab: Q=/home/nav/r12/gqp/q, lanes 20-23,0-3 (8; grows to +8-19 when DISCO python exits, grow.sh), thresholds 85/90/97 C (coretemp max). Mirror of the gvlab2 paths under /home/nav/r12/gqp/m (job files = gvlab2 jobs with the /home/projects/long-horizon/ prefix rewritten; env3d -> approachb3d_mock/env py3.10 MuJoCo 3.16 numpy 2.2.6; NOR torch 2.5.1 site). Held jobs in hold/ are released by the parity job (planning/gvlab_parity_release.sh) only on PASS.
- Blackwell: Q=~/r12/gqp/q, lanes 20-23 (grows to 0-23 when REAP pgid 1487001 exits), thresholds 95/99/103 C (REAP keeps the package ~90-100 C). REAP-orig jobs released on REAP parity PASS; LEGOLAS BS395 jobs stay in hold/ (GPU shared with REAP training).
- Relay: laptop ie_relay.sh (15 min) copies predictions/stats/CSV + jobs.jsonl to gvlab2 for the verify sweep.
## Verification on planning hosts (user decision 2026-12-01, speed)
- Same R11_EXT_12 phys_ext.py, same job rule/keys. Gate: vparity.py re-verifies 20 gvlab2-verified plans (mixed outcomes, r12/ie/vparity) and requires identical (X, Y, REPLAY) labels; only then hold/0_vs_* sweeps are released.
- Sweeps: verify_sweep.py (VS_SHARD k/n per lane, VS_MIRROR, VS_REVERSE on gvlab2); ledgers r12/ie/verify/phys_<host>_s<k>.jsonl with "host" per row; idle sweeps re-submit with `#GQ after=` (runner skips until then). Ledgers cross-synced by ie_relay.sh.
- Runner: adopts still-running jobs on restart (no kill); memory guard GQ_MEMMIN (GB MemAvailable) before launches.
