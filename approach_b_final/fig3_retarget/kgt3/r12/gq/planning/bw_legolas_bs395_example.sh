#!/bin/bash
# LEGOLAS frozen production (R11 code/config unchanged: pilot.py plan, H 12, 300 s, exact DP<=8, pwfix 1) on BENCH_SHORT 395, arms REC-A1,REC-PERM,GA-MCTS, shard 0/40
M=~/r11; P=$M/code/approach_b_final/fig3_retarget/kgt3/r11; O=$M/out/r12_bs395_budget; mkdir -p $O
source <(sed -n "/^export PYG/,/^unset/p" $P/bw.sh); export FIG3_STORE=$M/store_mixed R11_EXT=1 FIN3D_CODE=$M/teacher/code FIN3D_SRC=$M/teacher/src/dataset_bd_classquota_without_home_position_no_overpass
CFG=$M/code/approach_b_final/fig3_retarget/kgt3/reports/r10/comp_configs/main.json; ROS=$HOME/r12/ova/inputs/PUBLIC_bench395.jsonl
cd $P; nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader > $O/gpu_at_start_0.txt
$PYG pilot.py plan $ROS $CFG $O/trace_0.jsonl --arms REC-A1,REC-PERM,GA-MCTS --H 12 --horizon 300 --mexact 8 --pwfix 1 --shard 0/40 --audit-open $O/OPEN_AUDIT_0.json --tag r12_bs395_budget > $O/plan_0.log 2>&1
