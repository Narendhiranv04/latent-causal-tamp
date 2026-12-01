#!/bin/bash
# devlane2.sh CPU I N: replaces devlane.sh (killed 2026-12-02 04:4x IST so that B_P2 dev-VAL can be split gvlab/Blackwell).
# Finishes A_P1/A_P2/B_P1 part I/N (resumable; waits for the orphaned child of the old lane on the same out file first).
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh
for M in A_P1 A_P2 B_P1; do
  O=devval/${M}_s0; mkdir -p $O
  while ps -eo args | grep -q "[r]12_closed_loop.py .*--out $O/pred_$2.jsonl"; do sleep 30; done
  taskset -c $1 nice -n 10 $PY r12_closed_loop.py --model-dir fits/$M/s0 --public devval/public_dev.jsonl --raw-paths devval/raw_dev.json \
    --out $O/pred_$2.jsonl --part $2/$3 --seed 0 --method DISCO-R12-$M-s0 --witness $O/wit_$2 >> $O/log_$2.txt 2>&1
  echo "$(date -u +%FT%TZ) lane2 $2 $M exit $?" >> devval/lanes.log
done
