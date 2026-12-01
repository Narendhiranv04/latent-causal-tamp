#!/bin/bash
# devlane.sh CPU I N: VAL-only dev validation lane (closed loop, seed 0, B 32, 300 CPU-s, H 12) for checkpoint/round selection.
# Dev set = devval/public_dev.jsonl (40 short VAL snapshot roots + 63 R12 long VAL roots; built by devval_gvlab.sh; no TEST/benchmark).
# Lane I processes part I/N of each model in order (waits for each fit's COMPLETE.json).  Resumable (r12_closed_loop skips done roots).
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh
for M in A_P1 A_P2 B_P1 B_P2; do
  until [ -f fits/$M/COMPLETE.json ]; do sleep 60; done
  O=devval/${M}_s0; mkdir -p $O
  taskset -c $1 nice -n 10 $PY r12_closed_loop.py --model-dir fits/$M/s0 --public devval/public_dev.jsonl --raw-paths devval/raw_dev.json \
    --out $O/pred_$2.jsonl --part $2/$3 --seed 0 --method DISCO-R12-$M-s0 --witness $O/wit_$2 > $O/log_$2.txt 2>&1
  echo "$(date -u +%FT%TZ) lane $2 $M exit $?" >> devval/lanes.log
done
