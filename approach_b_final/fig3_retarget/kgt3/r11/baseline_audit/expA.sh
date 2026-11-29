#!/bin/bash
# Exp A learned inference: H in {3 (parity), 12}; input file; tag.   expA.sh H PUBLIC TAG
W=/home/projects/long-horizon/naren_workspace/r11/bl_audit; L=/home/projects/long-horizon/naren_workspace/r10/baselines/learned; H=$1; PUB=$2; T=$3; O=$W/expA/$T/H$H; mkdir -p $O
export PY=/home/projects/long-horizon/abf_v3/envgpu/bin/python DISCO_ROOT=$L/disco_root ABF_ROOT=$L/abf_root_unused OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MUJOCO_GL=disable TMPDIR=$W/tmp XDG_CACHE_HOME=$W/tmp CUDA_VISIBLE_DEVICES= DISCO_H=$H NOR_H=$H
mkdir -p $W/tmp; cd $L
for s in 0 1 2; do taskset -c 40 nice -n 10 $PY $W/learned_varH/disco_grid/predict.py --model-dir code/disco_grid/reports/final/frozen_models/3d_R1_ALL_succonly_s$s --input $PUB --output $O/disco_s$s.jsonl --variant policy_value --seed $s --device cpu > $O/disco_s$s.log 2>&1; done
taskset -c 40 nice -n 10 $PY -W ignore $W/learned_varH/neural_object_retrieval/policy.py predict $PUB models/nor/3d/full_s0 $O/nor_s0.jsonl full cpu > $O/nor.log 2>&1
