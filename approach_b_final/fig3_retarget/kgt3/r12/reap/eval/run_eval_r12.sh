#!/bin/bash
# R12 REAP evaluation = the R10/R11 harness (r10/reap/run_reap.sh: eval loop of learned_reap run_test.sh; tl 300 s, budget 16,384,
# FILTER_TIMEOUT_S 180, CONFINED_CHECKER=yadu plain teacher, CPU-only GNN, 3 tries per chunk) on OUR bundle copy, with set-namespaced
# outputs OUT/<SET>/<SET>__<chunk>.csv (D3 fix) and per-chunk rusage.
#   bash run_eval_r12.sh O EVAL_DATA SET MODEL LABEL CPUS WORKERS OUT
set -uo pipefail
O=$1; ED=$2; SET=$3; MODEL=$4; LABEL=$5; CPUS=$6; NW=$7; OUT=$8; TL=${TL:-300}; BUDGET=${BUDGET:-16384}; TRIES=3
mkdir -p "$OUT/$SET"
export CONFINED_CHECKER=yadu MUJOCO_GL=egl REAP_SHELF_DIR=$O/reap_shelf EVAL_DATA=$ED DATASET66=$O/dataset66
export SHELF66_V3_DIR=$O/bd_samples/shelf66_v3 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 FILTER_TIMEOUT_S=180
unset YADU_LIB YADU_TABLE
export CUDA_VISIBLE_DEVICES= PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 WANDB_MODE=disabled
PY=$O/reap/.venv/bin/python; RU=$(dirname "$0")/rusage.py
log() { echo "$(date +%FT%T) $*" | tee -a "$OUT/$SET/run.log"; }
log "start set=$SET model=$MODEL label=$LABEL cpus=$CPUS workers=$NW tl=$TL budget=$BUDGET pid=$$"
CH=$(ls -d $ED/$SET/chunk_* 2>/dev/null | sort); [ -z "$CH" ] && CH=$ED/$SET
cd $O/reap
for c in $CH; do
  n=$(basename $c); sub=${c#$ED/}; f="$OUT/$SET/${SET}__$n.csv"
  [ -f "$f" ] && continue
  for t in $(seq 1 $TRIES); do
    [ -f "$OUT/STOP" ] && { log "STOP file: exit"; exit 1; }
    log "eval $n (try $t)"
    python3 $RU "$OUT/$SET/$n.rusage.try$t.json" taskset -c $CPUS nice -n 10 $PY -m reap.eval.eval_protocol \
      --domain confined-shelf --set ID --subdir $sub --model_path $MODEL --snapshot live --label $LABEL \
      --output_dir "$OUT/$SET/tmp_$n" --time_limit_s $TL --max_budget $BUDGET --workers $NW > "$OUT/$SET/$n.eval.try$t.log" 2>&1 \
      && mv "$OUT/$SET/tmp_$n/${LABEL}__confined-shelf__ID.csv" "$f" && rm -rf "$OUT/$SET/tmp_$n" && { log "done $n"; break; }
    log "eval $n failed (try $t); cooling down 600 s"; sleep 600
  done
done
log "chunks with results: $(ls $OUT/$SET/${SET}__*.csv 2>/dev/null | wc -l)"; log RUN_END
