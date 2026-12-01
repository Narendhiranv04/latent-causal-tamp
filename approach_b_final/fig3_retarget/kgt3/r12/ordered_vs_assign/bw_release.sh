#!/bin/bash
# Auto-release of the ordered-vs-assignment planning jobs on the Blackwell planning queue: wait until the REAP training process group exits,
# set max_lanes=L (default 14; the remaining CPUs go to the inventory stream), move hold_ova -> pending (seed 0 prio 2, seeds 1/2 prio 3),
# then guard GPU memory: every 60 s, if a ova job log shows CUDA OOM or GPU free memory < 3 GB, step max_lanes down by 2 (min 4) and requeue
# the OOM-failed job (resumable).  Runs until no ova job is pending / running / held.
#   setsid nohup bash bw_release.sh PGID LANES &
Q=~/r12/gqp/q; PG=${1:-1487001}; L=${2:-14}; LOG=~/r12/ova/release.log
echo "$(date -u +%FT%TZ) waiting for pgid $PG (lanes $L)" >> $LOG
while kill -0 -- -$PG 2>/dev/null; do sleep 60; done
echo "$(date -u +%FT%TZ) pgid $PG gone; gpu $(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader)" >> $LOG
echo $L > $Q/ctl/max_lanes
n=0; for f in $Q/hold_ova/*.sh; do [ -e "$f" ] && mv "$f" $Q/pending/ && n=$((n+1)); done
echo "$(date -u +%FT%TZ) released $n jobs, max_lanes=$L" >> $LOG
while ls $Q/pending $Q/running 2>/dev/null | grep -q mcts_ova; do
  sleep 60
  free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
  oom=""; for f in $(ls $Q/failed 2>/dev/null | grep mcts_ova); do
    pl=$(grep -o "> [^ ]*plan_c[0-9]*.log" $Q/failed/$f | cut -c3-); if grep -qs "out of memory" $Q/logs/${f%.sh}.log $pl; then oom="$oom $f"; fi; done
  if [ -n "$oom" ] || [ "${free:-99999}" -lt 3000 ]; then
    cur=$(cat $Q/ctl/max_lanes); new=$(( cur > 5 ? cur - 2 : 4 )); echo $new > $Q/ctl/max_lanes
    for f in $oom; do mv $Q/failed/$f $Q/pending/$f; done
    echo "$(date -u +%FT%TZ) GPU guard: free=${free}MiB oom=[$oom] max_lanes $cur -> $new" >> $LOG
  fi
done
echo "$(date -u +%FT%TZ) no ova job left; guard exits" >> $LOG
