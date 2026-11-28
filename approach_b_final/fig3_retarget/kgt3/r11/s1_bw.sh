#!/bin/bash
# R11 Stage 1 STOP_DEV traces on Blackwell (corrected search: pwfix, m_exact 8; R10 frozen models; H_max 12; 300 s; R11 evaluator extension).
#   s1_bw.sh plan | seal | jobs | phys | phys_local
M=~/r11; P=$M/code/approach_b_final/fig3_retarget/kgt3/r11; O=$M/out/s1; mkdir -p $O
source <(sed -n "/^export PYG/,/^unset/p" $P/bw.sh); export FIG3_STORE=$M/store_s1 R11_EXT=1; mkdir -p $FIG3_STORE
CFG=$M/code/approach_b_final/fig3_retarget/kgt3/reports/r10/comp_configs/main.json; ROS=$M/inputs/PUBLIC_stage1_val.jsonl
acct() { local lab=$1 g=$2; shift 2; local t0=$(date +%s.%N); /usr/bin/time -f "%e %U %S %M" -o $O/.t_$lab nice -n 10 "$@"; read e u s mx < <(tail -1 $O/.t_$lab)
  echo "{\"label\": \"s1_$lab\", \"gpu\": $g, \"wall_s\": $e, \"cpu_s\": $(printf "%.2f" $(echo "$u + $s" | bc)), \"start\": $t0, \"host\": \"blackwell\", \"stage\": \"stage1\"}" >> $M/out/resources_stage1.jsonl; }
cd $P
case $1 in
plan) for i in 0 1 2 3; do acct plan_$i 1 taskset -c $((12+i)) $PYG pilot.py plan $ROS $CFG $O/trace_$i.jsonl --H 12 --horizon 300 --mexact 8 --pwfix 1 --shard $i/4 --audit-open $O/OPEN_AUDIT_$i.json --tag stage1 > $O/plan_$i.log 2>&1 & done; wait ;;
seal) cp $ROS $O/PUBLIC.jsonl; $PYG pilot.py seal $O ;;
jobs) $PY3D pilot.py jobs $O $M/eval_inputs/PRIVATE_stage1.json ;;
phys) acct phys 0 $PY3D phys_ext.py work $O/jobs.json $O/phys.jsonl 4 4 5000 10.0 > $O/phys.log 2>&1 ;;
phys_local) acct phys_local_a 0 $PY3D phys_ext.py work $O/jobs_local.json $O/phys_local.jsonl 4 8 5000 6.0 > $O/phys_local.log 2>&1 ;;
esac
