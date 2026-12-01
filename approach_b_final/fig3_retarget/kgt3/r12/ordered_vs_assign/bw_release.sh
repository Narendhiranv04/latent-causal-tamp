#!/bin/bash
# Auto-release of the ordered-vs-assignment seed-0 planning jobs on the Blackwell planning queue (MAIN decision): wait until the REAP training
# process group exits (free GPU + CPUs), cap lanes (GPU memory not oversubscribed: ~0.5-1 GB per planning process), then hold_ova -> pending.
#   setsid nohup bash bw_release.sh PGID LANES &   (8 lanes: leaves >= 8 of 24 CPUs for the inventory stream)
Q=~/r12/gqp/q; PG=${1:-1487001}; L=${2:-8}; LOG=~/r12/ova/release.log
echo "$(date -u +%FT%TZ) waiting for pgid $PG" >> $LOG
while kill -0 -- -$PG 2>/dev/null; do sleep 60; done
echo "$(date -u +%FT%TZ) pgid $PG gone; gpu $(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader)" >> $LOG
echo $L > $Q/ctl/max_lanes
n=0; for f in $Q/hold_ova/*.sh; do mv "$f" $Q/pending/ && n=$((n+1)); done
echo "$(date -u +%FT%TZ) released $n jobs, max_lanes=$L" >> $LOG
