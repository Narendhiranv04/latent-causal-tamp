# gvlab2 evaluation queue (R12)
Q=/home/projects/long-horizon/naren_workspace/r12/gq on gvlab2. Owner: INVENTORY+EVAL stream. Code: runner.py (docstring = contract), start.sh, submit.sh.
- Submit: write `pending/<prio>_<stream>_<name>.sh` via temp name + mv (or `bash $Q/submit.sh job.sh 1 nor nor_s0_117`). prio 1..3, lexicographic.
- Job env: GQ_LANE, GQ_CPU, GQ_JOB, GQ_OUT (cwd, = $Q/out/<name>), GQ_CONC; threads forced to 1; pinned to one physical core. Must be idempotent/resumable.
- `#GQ exclusive` line in the job = run alone (timing-clean). Records: $Q/jobs.jsonl (lane/cpu/concurrency/wall/CPU-s/Tctl/paused_s). Live: $Q/state/status.json, $Q/state/tctl.log, $Q/runner.log.
- Control: touch $Q/ctl/STOP (drain), echo 3 > $Q/ctl/max_lanes, echo 2 > $Q/ctl/lanes_fixed.
- Stop: kill the loop pgid (ps for 'until /usr/bin/python3'), or touch ctl/STOP to drain.
