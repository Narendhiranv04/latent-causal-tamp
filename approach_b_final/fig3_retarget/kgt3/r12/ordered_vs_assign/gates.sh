#!/bin/bash
# R12 ordered-vs-assignment IMPLEMENTATION GATES on Blackwell (dev / VAL roots only; CPUs 20-23 + small GPU share; never benchmark timing).
#   gates.sh tests | plan | cap | resume | pc | seal | jobs | phys | check
M=~/r11; G=~/r12/ova/gate; C=~/r12/ova/code/approach_b_final; K=$C/fig3_retarget/kgt3; P=$K/r12/ordered_vs_assign; mkdir -p $G
export PYG=~/approachb_3d_learning/venv/bin/python PY3D=~/approachb_3d_learning/venv_phys/bin/python
export FIG3_BUNDLE=$M/bundle R2_NW=$M/nw R6_FLOOR=final
export R7_ROOT=$M/models R7_CVAE_3D=$M/models/r7_task/3d/q2init_all_s1/model.pt R7_Q2_SCALERS_3D=$M/models/scalers_3d.json R10_STRICT=1
export R7_SHA_X_3D=d601b07de6aba9f1ad8a27bf87d7b159f30e13840b4c2f9e549a626beb23c4a6 R7_SHA_CVAE_3D=4ea33f79fde1b7c4170e2b00004975c2fe2bc4d7008c0ef8ee58fe192da72469
export R7_SHA_BASE_3D=d9f482ef2921a8eef0851f261f76953312aa466bd5843ea52a376d9af93a5059
export FIN3D_CODE=$M/teacher/code FIN3D_SRC=$M/teacher/src/dataset_bd_classquota_without_home_position_no_overpass FIG3_STORE=$G/store R11_EXT=1 R11_MAX_INC=0
export CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MUJOCO_GL=disable PYTHONDONTWRITEBYTECODE=1
unset R10_PRIVATE R8B_ROSTER R10_PUBLIC
CFG=$K/reports/r10/comp_configs/main.json; ROS=$G/PUBLIC_gate.jsonl; mkdir -p $FIG3_STORE
cd $P
case $1 in
tests)  taskset -c 20 $PYG -m pytest -q -p no:cacheprovider tests/test_ordered_mcts.py ../../mcts_poc/tests/test_mcts_ga.py ../../r11/tests/test_r11.py > $G/tests.log 2>&1; tail -3 $G/tests.log ;;
plan)   mkdir -p $G/plan; for i in 0 1 2; do taskset -c $((20+i)) nice -n 5 $PYG ova.py plan $ROS $CFG $G/plan/trace_$i.jsonl --seed 0 --H 12 --horizon ${2:-60} --shard $i/3 --audit-open $G/plan/OPEN_AUDIT_$i.json --tag gate > $G/plan/plan_$i.log 2>&1 & done; wait ;;
cap)    R1=3ds66-k45-b2c2-148; R2=3ds66-srv3-w0049-s022   # two non-NOOP gate roots (R1 also run on gvlab2 for cross-host parity)
        mkdir -p $G/cap; rm -f $G/cap/*.jsonl
        taskset -c 20 $PYG ova.py plan $ROS $CFG $G/cap/two.jsonl --roots $R1,$R2 --horizon 900 --xcap 3000 --tag cap > $G/cap/two.log 2>&1 &
        taskset -c 21 $PYG ova.py plan $ROS $CFG $G/cap/one.jsonl --roots $R2 --horizon 900 --xcap 3000 --tag cap > $G/cap/one.log 2>&1 & wait ;;
resume) mkdir -p $G/resume; rm -f $G/resume/r.jsonl; R1=$(sed -n 2p $ROS | python3 -c "import json,sys;print(json.load(sys.stdin)['root_id'])"); R2=$(sed -n 8p $ROS | python3 -c "import json,sys;print(json.load(sys.stdin)['root_id'])")
        taskset -c 20 $PYG ova.py plan $ROS $CFG $G/resume/r.jsonl --roots $R1,$R2 --horizon 8 --tag resume > $G/resume/r1.log 2>&1 & pid=$!
        while [ $(cat $G/resume/r.jsonl 2>/dev/null | wc -l) -lt 1 ]; do sleep 1; done; kill $pid; wait $pid; echo "killed after $(wc -l < $G/resume/r.jsonl) records" > $G/resume/state.txt
        taskset -c 20 $PYG ova.py plan $ROS $CFG $G/resume/r.jsonl --roots $R1,$R2 --horizon 8 --tag resume > $G/resume/r2.log 2>&1; echo "after resume $(wc -l < $G/resume/r.jsonl) records" >> $G/resume/state.txt; cat $G/resume/state.txt ;;
pc)     cd $K/r11; $PY3D phys_ext.py work $G/jobs_witness.json $G/phys_witness.jsonl ${2:-3} 21 500 3.0 > $G/phys_witness.log 2>&1 ;;
seal)   cp $ROS $G/plan/PUBLIC.jsonl; $PYG ova.py seal $G/plan ;;
jobs)   $PY3D ova.py jobs $G/plan $G/PRIVATE_gate.json ;;
phys)   cd $K/r11; $PY3D phys_ext.py work $G/plan/jobs.json $G/plan/phys.jsonl ${2:-3} 21 5000 6.0 > $G/plan/phys.log 2>&1 ;;
check)  $PYG gate_check.py $G $CFG > $G/GATES.json 2> $G/gate_check.log; tail -40 $G/GATES.json ;;
esac
