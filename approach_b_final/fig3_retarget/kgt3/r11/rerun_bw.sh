#!/bin/bash
# Amendment 1 item 2 on Blackwell: corrected GA-MCTS 99-scene rerun (R9 checkpoints, H5, original budgets).  ~/r11/mcts_rerun only;
# R9 models / bundle / roster used read-only from ~/mcts_poc.  rerun_bw.sh plan SEED  (seed 0: GA + GA-MCTS; seeds 1/2: GA-MCTS only)
M=~/r11; P=$M/code/approach_b_final/fig3_retarget/kgt3/r11; O=$M/mcts_rerun; mkdir -p $O
export PYG=~/approachb_3d_learning/venv/bin/python FIG3_BUNDLE=$M/bundle R7_ROOT=~/mcts_poc/models R7_CVAE_3D=~/mcts_poc/models/r7_task/3d/q2init_all_s1/model.pt R6_FLOOR=final R2_NW=$M/nw
export CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MUJOCO_GL=disable PYTHONDONTWRITEBYTECODE=1; unset R10_PRIVATE R8B_ROSTER R10_STRICT
CFG=$M/code/approach_b_final/fig3_retarget/kgt3/reports/final/r8c_config.json; BENCH=~/mcts_poc/inputs/PUBLIC_bench_comp_3d.jsonl
S=${2:-0}; A=GA,GA-MCTS; [ $S != 0 ] && A=GA-MCTS; cd $P
for i in 0 1 2 3; do c=$((12+i))
  ( t0=$(date +%s.%N); /usr/bin/time -f "%e %U %S %M" -o $O/.t_s${S}_$i.txt nice -n 10 taskset -c $c $PYG mcts_rerun.py run $BENCH $CFG $O/any_s$S.part$i.jsonl --arms $A --seed $S --mcfg '{"c": 0.2, "expand": "PW"}' --horizon 180 --shard $i/4 --audit-open $O/OPEN_AUDIT_s${S}_$i.json > $O/any_s$S.part$i.log 2>&1
    read e u s mx < <(tail -1 $O/.t_s${S}_$i.txt); echo "{\"label\": \"mcts_rerun_s${S}_$i\", \"gpu\": 1, \"wall_s\": $e, \"cpu_s\": $(printf "%.2f" $(echo "$u + $s" | bc)), \"start\": $t0, \"host\": \"blackwell\", \"stage\": \"stage1\"}" >> $M/out/resources_stage1.jsonl ) &
done; wait
