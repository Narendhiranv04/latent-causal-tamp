#!/bin/bash
# PARITY: NOR closed loop, shakedown model, 10 DEV roots -> compare with gvlab2 r12/nor/runs/gate_model
N=/home/nav/r12/gqp/m/home/projects/long-horizon/naren_workspace/r12/nor; . $N/env.sh; cd $N/wt/analytical-baselines
$PY3D $N/code/closed.py run $N/input/public_gate_model.jsonl $N/input/raw_paths_val.json $N/runs/SHAKEDOWN_A_s0 $N/runs/gate_model_par
