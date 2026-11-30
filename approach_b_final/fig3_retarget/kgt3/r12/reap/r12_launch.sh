#!/usr/bin/env bash
# R12 REAP run launcher (from-scratch native schedule).  bash r12_launch.sh O SEED DATA_NAME MODEL_NAME CORES WALL GPU
#   O = host REAP bundle (own copy), DATA_NAME = reap_shelf/<dir> problem set, CORES = taskset list (12 workers + trainer + validator)
set -uo pipefail
O=$1; SEED=$2; DATA=$3; MODEL=$4; CORES=$5; WALL=$6; GPU=${7:-0}
PY=$O/reap/.venv/bin/python; SD=$O/snapshots/$MODEL; mkdir -p $SD $O/logs
L=/dev/null; [ -n "${LEDGER:-}" ] && L=$LEDGER
echo "{\"utc\":\"$(date -u +%FT%TZ)\",\"event\":\"start\",\"host\":\"$(hostname)\",\"model\":\"$MODEL\",\"seed\":$SEED,\"data\":\"$DATA\",\"cores\":\"$CORES\",\"wall\":\"$WALL\",\"gpu\":\"$GPU\"}" >> $O/r12_runs.jsonl
nohup $PY $O/snap.py $O/logs/$MODEL.log $SD 7200 > $SD/snap.log 2>&1 &
SNAP=$!
export B=$O DATA_NAME=$DATA CHECKER_MODE=lib YADU_LIB_DIR=$O/lib66v2 MODEL_NAME=$MODEL CUDA_VISIBLE_DEVICES=$GPU
/usr/bin/time -f "%e %U %S %M" -o $O/logs/$MODEL.time taskset -c $CORES bash $O/run_train66_r12.sh $SEED 12 $WALL \
  --search_batching 64 --worker_time_limit_s 60 --env YADU_LIB_FREE=ignore --env YADU_LIB_TOL=0.02 > $O/logs/$MODEL.out 2>&1
RC=$?
kill $SNAP 2>/dev/null; sleep 2
mkdir -p $SD/final && touch $SD/final/FINAL && $PY $O/snap.py $O/logs/$MODEL.log $SD/final 1 >> $SD/snap.log 2>&1
echo "{\"utc\":\"$(date -u +%FT%TZ)\",\"event\":\"end\",\"host\":\"$(hostname)\",\"model\":\"$MODEL\",\"rc\":$RC,\"time\":\"$(cat $O/logs/$MODEL.time 2>/dev/null | tail -1)\"}" >> $O/r12_runs.jsonl
