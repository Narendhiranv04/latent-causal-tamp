#!/bin/bash
# R11 A3: 469-scene MIXED_FIXED_3D evaluation on Blackwell (public rows only; no oracle K).  Budget-only reference arms REC-A1, REC-PERM,
# GA-MCTS (corrected, exact DP <= 8, H_max 12, 300 s) with full traces; adaptive GA-MCTS stop rules are applied later as same-path truncation
# (search path identical up to the stop) and REC admission policies are run ONLINE separately (they change the search path).
#   mixed_bw.sh plan NSHARD CPU_LO | seal | jobs | phys W CPU_LO CAPH
M=~/r11; P=$M/code/approach_b_final/fig3_retarget/kgt3/r11; O=${OUT:-$M/out/mixed}; mkdir -p $O
source <(sed -n "/^export PYG/,/^unset/p" $P/bw.sh); export FIG3_STORE=$M/store_mixed R11_EXT=1 FIN3D_CODE=$M/teacher/code FIN3D_SRC=$M/teacher/src/dataset_bd_classquota_without_home_position_no_overpass; mkdir -p $FIG3_STORE
CFG=$M/code/approach_b_final/fig3_retarget/kgt3/reports/r10/comp_configs/main.json; ROS=${ROS:-$M/inputs/PUBLIC_mixed469.jsonl}; ARMS=${ARMS:-REC-A1,REC-PERM,GA-MCTS}
acct() { local lab=$1 g=$2; shift 2; local t0=$(date +%s.%N); /usr/bin/time -f "%e %U %S %M" -o $O/.t_$lab nice -n 10 "$@"; read e u s mx < <(tail -1 $O/.t_$lab)
  echo "{\"label\": \"$(basename $O)_$lab\", \"gpu\": $g, \"wall_s\": $e, \"cpu_s\": $(printf "%.2f" $(echo "$u + $s" | bc)), \"start\": $t0, \"host\": \"blackwell\", \"stage\": \"A3\"}" >> $M/out/resources_a3.jsonl; }
cd $P
case $1 in
plan) N=$2; C=$3; for i in $(seq 0 $((N-1))); do acct plan_$i 1 taskset -c $((C+i)) $PYG pilot.py plan $ROS $CFG $O/trace_$i.jsonl --arms $ARMS --H 12 --horizon 300 --mexact 8 --pwfix 1 --shard $i/$N --audit-open $O/OPEN_AUDIT_$i.json --tag $(basename $O) > $O/plan_$i.log 2>&1 & done; wait ;;
seal) cp $ROS $O/PUBLIC.jsonl; $PYG pilot.py seal $O ;;
jobs) $PY3D pilot.py jobs $O ${PRIV:-$M/eval_inputs/PRIVATE_mixed469.json} ;;
phys) acct phys 0 $PY3D phys_ext.py work $O/jobs.json $O/phys.jsonl $2 $3 50000 $4 > $O/phys.log 2>&1 ;;
esac
