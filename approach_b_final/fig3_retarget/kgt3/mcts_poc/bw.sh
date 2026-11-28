#!/bin/bash
# GA-MCTS on Blackwell (shared host; user-authorised 2026-11-28).  All work under ~/mcts_poc; nice 10; CPUs 12-19 (<= half of the free
# CPUs, >= 4 left free); CUDA 0 only when >= 8 GB free.  Stages are resumable (append + skip done roots).
#   bw.sh env-check | prep | tests | ga_dev | prof | grid | exh MCFG | freeze | plan | seal | copy_eval | jobs | phys | analyze | figs | acct
M=~/mcts_poc; C=$M/code/approach_b_final; P=$C/fig3_retarget/kgt3/mcts_poc; O=$M/out/dev; E=$M/out/eval; mkdir -p $O/grid $E
export PYG=~/approachb_3d_learning/venv/bin/python PY3D=~/approachb_3d_learning/venv_phys/bin/python
export MCTS_ROSTER=$M/inputs/PUBLIC_bench_comp_3d.jsonl FIG3_BUNDLE=$M/bundle R7_ROOT=$M/models R7_CVAE_3D=$M/models/r7_task/3d/q2init_all_s1/model.pt R6_FLOOR=final R2_NW=$M/nw
export FIN3D_CODE=$M/teacher/code FIN3D_SRC=$M/teacher/src/dataset_bd_classquota_without_home_position_no_overpass FIG3_STORE=$M/store
export CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MUJOCO_GL=disable PYTHONDONTWRITEBYTECODE=1
unset R10_PRIVATE R8B_ROSTER
CFG=$C/fig3_retarget/kgt3/reports/final/r8c_config.json; ROS=$O/PUBLIC_dev_3d.jsonl; BENCH=$M/inputs/PUBLIC_bench_comp_3d.jsonl
B0=${CPUSET_BASE:-12}
cd $P
hostlog() { echo "{\"utc\": \"$(date -u +%FT%TZ)\", \"tag\": \"$1\", \"load\": \"$(cut -d' ' -f1-3 /proc/loadavg)\", \"gpu\": \"$(nvidia-smi --query-gpu=memory.used,utilization.gpu,temperature.gpu --format=csv,noheader)\", \"procs\": \"$(nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader | tr '\n' ';')\", \"cpu_temp\": \"$(cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -n | tail -1)\"}" >> $M/out/hostlog.jsonl; }
acct() {  # acct LABEL GPU CMD...
  local lab=$1 g=$2; shift 2; local t0=$(date +%s.%N); hostlog start_$lab
  /usr/bin/time -f "%e %U %S" -o $M/out/.t_$lab.txt nice -n 10 "$@"; local rc=$?
  read e u s < $M/out/.t_$lab.txt; hostlog end_$lab
  echo "{\"label\": \"$lab\", \"gpu\": $g, \"wall_s\": $e, \"cpu_s\": $(printf "%.2f" $(echo "$u + $s" | bc)), \"rc\": $rc, \"start\": $t0, \"host\": \"blackwell\"}" >> $M/out/resources.jsonl
}
case $1 in
env-check) nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv; uptime; free -g | head -2; df -h ~ | tail -1 ;;
prep)   acct prep 0 taskset -c $B0 $PYG devtools.py prep_roster $M/inputs/roster_3d.jsonl $O ;;
tests)  acct tests 0 taskset -c $B0-$((B0+1)) $PYG devtools.py tests $O/TESTS.json ;;
smoke)  acct smoke 1 taskset -c $B0-$((B0+1)) $PYG anytime.py run $ROS $CFG $O/smoke.jsonl --arms GA,GA-MCTS --horizon 20 --budgets 5,10,20 --roots "$2" ;;
ga_dev) acct ga_dev 1 taskset -c $B0-$((B0+1)) $PYG anytime.py run $ROS $CFG $O/ga_dev.jsonl --arms GA --horizon 180 --audit-open $O/OPEN_AUDIT_ga.json > $O/ga_dev.log 2>&1
        $PYG devtools.py parity $O/ga_dev.jsonl $M/inputs/r8c_dev_plans_3d.jsonl $O/GA_PARITY_DEV.json ;;
prof)   acct prof_dev 1 taskset -c $((B0+2))-$((B0+3)) $PYG profile_ga.py $ROS $CFG $O/profile_dev.jsonl --horizon 180 > $O/prof.log 2>&1
        $PYG profile_ga.py summarize $O/PROFILE_GA_DEV.json $O/profile_dev.jsonl ;;
grid)   lane() { for m in "$@"; do id=$($PYG -c "import sys,json; sys.path.insert(0,'.'); import mcts_ga as M; print(M.canon_cfg({**json.loads('$m'), 'seed': 0}))")
                 acct grid_$id 1 taskset -c $CPUS $PYG anytime.py run $ROS $CFG $O/grid/grid_$id.jsonl --arms GA-MCTS --seed 0 --mcfg "$m" --horizon 30 --budgets 5,10,20,30 --audit-open $O/grid/OPEN_AUDIT_$id.json > $O/grid/grid_$id.log 2>&1; done; }
        CPUS=$B0-$((B0+1)) lane '{"c": 0.2, "expand": "FULL"}' '{"c": 0.7, "expand": "FULL"}' '{"c": 2.0, "expand": "FULL"}' &
        CPUS=$((B0+2))-$((B0+3)) lane '{"c": 0.2, "expand": "PW"}' '{"c": 0.7, "expand": "PW"}' '{"c": 2.0, "expand": "PW"}' &
        wait; $PYG tune.py $O/ga_dev.jsonl $O/grid $O/TUNING_RESULT.json ;;
exh)    R=$($PYG -c "import json; print(','.join(r['root_id'] for r in map(json.loads, open('$O/ga_dev.jsonl')) if r['final']['mode']=='EXACT' and r['final']['wall_s']<12))")
        acct exh_dev 1 taskset -c $B0-$((B0+1)) $PYG anytime.py run $ROS $CFG $O/exh_dev.jsonl --arms GA-MCTS --seed 0 --mcfg "$2" --horizon 900 --budgets 900 --roots $R > $O/exh_dev.log 2>&1 ;;
freeze) $PYG freeze.py write $O/TUNING_RESULT.json $P/MCTS_PROTOCOL_FREEZE.json ;;
plan)   # BENCH_COMP public-only planning: GA + GA-MCTS (frozen config, seed ${SEED:-0}) interleaved per root, 4 shards x 2 CPUs, one GPU
        $PYG freeze.py check $P/MCTS_PROTOCOL_FREEZE.json || { echo FREEZE MISMATCH; exit 1; }
        S=${SEED:-0}; A=GA,GA-MCTS; [ $S != 0 ] && A=GA-MCTS
        MC=$($PYG -c "import json; m=json.load(open('$P/MCTS_PROTOCOL_FREEZE.json'))['mcts_config']; m.pop('seed', None); print(json.dumps(m))")
        for i in 0 1 2 3; do c=$((B0+2*i)); acct plan_s${S}_$i 1 taskset -c $c-$((c+1)) $PYG anytime.py run $BENCH $CFG $E/any_s$S.part$i.jsonl --arms $A --seed $S --mcfg "$MC" --horizon 180 --shard $i/4 --audit-open $E/OPEN_AUDIT_s${S}_$i.json > $E/any_s$S.part$i.log 2>&1 & done; wait ;;
seal)   $PYG evaljobs.py merge $E ;;
jobs)   R10_PATH_MAP="${R10_PATH_MAP:-/home/projects/long-horizon/naren_workspace/fig3/final/r8b/der/roots=$M/eval_inputs/roots}" R10_PUBLIC=$BENCH R10_PRIVATE=$M/eval_inputs/PRIVATE_bench_comp_3d.jsonl R10_ARCHIVE_DIRS=$M/eval_inputs/r8c $PY3D evaljobs.py jobs $E ;;
phys)   cd $C/fig3_retarget; acct phys 0 $PY3D physical3d.py work $E/jobs_exec.json $E/phys_eval.jsonl ${2:-8} $B0 5000 ${3:-30.0} > $E/phys.log 2>&1 ;;
analyze) R8C_DIR=$M/eval_inputs/r8c R10_PUBLIC=$BENCH R10_PRIVATE=$M/eval_inputs/PRIVATE_bench_comp_3d.jsonl R10_ARCHIVE_DIRS=$M/eval_inputs/r8c $PY3D analyze.py $E ;;
figs)   $PYG figs.py eval $E $E/figures ;;
acct)   python3 resources.py $M ;;
esac
