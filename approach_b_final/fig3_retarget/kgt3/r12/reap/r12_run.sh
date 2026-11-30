#!/usr/bin/env bash
# R12 REAP run: native schedule BY EXPERIENCE at thermally adaptive parallelism (user decision 2026-11-30). Start with setsid so this
# script leads its own process group (the thermal controller freezes/thaws that group only).
#   setsid bash r12_run.sh O SEED DATA MODEL MAX_CHUNKS ITERS_PER_CHUNK NW A0 [RESUME_FILE] [WARMSTART_DIR]
# The thermal controller (thermo2.py) is started separately for all concurrent runs; <ctrl>/max_chunks overrides MAX_CHUNKS live.
set -uo pipefail
O=$1; SEED=$2; DATA=$3; MODEL=$4; MAXC=$5; RATIO=$6; NW=$7; A0=$8; RES=${9:-}; WS=${10:-}
HERE=$O/reap_shelf; PY=$O/reap/.venv/bin/python; CTRL=$O/ctrl/$MODEL; SD=$O/snapshots/$MODEL; LOG=$O/logs/$MODEL.log
mkdir -p $CTRL $SD $O/logs $O/models; rm -f $CTRL/STOP_THERMO
for r in $(seq 0 $((NW-1))); do [ $r -ge $A0 ] && touch $CTRL/off_$r || rm -f $CTRL/off_$r; done
export CONFINED_CHECKER=yadu MUJOCO_GL=egl REAP_DATA=$HERE REAP_OUT=$O/outputs WANDB_MODE=disabled CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 FILTER_TIMEOUT_S=180 DATASET66=$O/dataset66 SHELF66_V3_DIR=$O/bd_samples/shelf66_v3
export R12_CTRL=$CTRL R12_MAX_CHUNKS=$MAXC R12_ITERS_PER_CHUNK=$RATIO R12_STAT_S=300 R12_RESUME_EVERY=20 R12_CKPT_CHUNKS=500
[ -n "$RES" ] && export R12_RESUME=$RES
[ -n "$WS" ] && export WARMSTART_CKPT=$WS
echo "{\"utc\":\"$(date -u +%FT%TZ)\",\"event\":\"start\",\"model\":\"$MODEL\",\"seed\":$SEED,\"data\":\"$DATA\",\"max_chunks\":$MAXC,\"iters_per_chunk\":$RATIO,\"workers\":$NW,\"a0\":$A0,\"resume\":\"$RES\",\"warmstart\":\"$WS\",\"pgid\":$(ps -o pgid= $$ | tr -d ' ')}" >> $O/r12_runs.jsonl
echo "$(date +%FT%T) R12 train seed=$SEED workers=$NW (thermal-adaptive) data=$DATA model=$MODEL max_chunks=$MAXC iters_per_chunk=$RATIO resume=${RES:-none} warmstart=${WS:-none}" >> $LOG
nohup $PY $O/snap.py $LOG $SD 7200 > $SD/snap.log 2>&1 &
SNAP=$!
cd $O/reap
/usr/bin/time -f "%e %U %S %M" -o $O/logs/$MODEL.time taskset -c 0-11 nice -n 15 $PY scripts/train.py --config configs/confined.yaml --seed $SEED \
  --data_path $DATA --num_workers $NW --walltime 30d --wandb_project reap_shelf66 --validation false \
  --env CONFINED_CHECKER=yadu --env YADU_LIB=1 --env YADU_LIB_DIR=$O/lib66v2 --env FILTER_TIMEOUT_S=20 --env REAP_SHELF_DIR=$HERE \
  --env DATASET66=$O/dataset66 --env SHELF66_V3_DIR=$O/bd_samples/shelf66_v3 \
  --search_batching 64 --worker_time_limit_s 60 --env YADU_LIB_FREE=ignore --env YADU_LIB_TOL=0.02 >> $LOG 2>&1
RC=$?
kill $SNAP 2>/dev/null
grep -q "checker=yadu-shelf-no-overpass" $LOG || echo "WRONG CHECKER in the log" >> $LOG
RUN=$(grep -o 'SAVE_PATH=[^ ]*' $LOG | tail -1 | cut -d= -f2)
DONE=$(grep -c "R12 EXPERIENCE TARGET REACHED" $LOG)
if [ -n "$RUN" ] && [ -d $O/outputs/model/$RUN ]; then
  M=$O/models/$MODEL; mkdir -p $M; cp -a $O/outputs/model/$RUN/. $M/
  mkdir -p $SD/final && touch $SD/final/FINAL && $PY $O/snap.py $LOG $SD/final 1 >> $SD/snap.log 2>&1
fi
echo "{\"utc\":\"$(date -u +%FT%TZ)\",\"event\":\"end\",\"model\":\"$MODEL\",\"rc\":$RC,\"experience_target_reached\":$DONE,\"run\":\"$RUN\",\"time\":\"$(tail -1 $O/logs/$MODEL.time 2>/dev/null)\"}" >> $O/r12_runs.jsonl
