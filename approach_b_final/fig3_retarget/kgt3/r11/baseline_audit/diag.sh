#!/bin/bash
# Dev K=1..5 diagnostic on gvlab2: 10 stage-1/pilot dev roots (STOP_DEV/VAL-template, never TEST/fresh), E-M4M/MO-SeGMan/MS-MCTS, paper, s0,
# 300 CPU-s, R11_KMAX=12; variant orig (unfixed wt) vs fixed (wt_fix: envs.py length-cap lift).  1 part per CPU, CPUs 8-27.
W=/home/projects/long-horizon/naren_workspace/r11/bl_audit; R=/home/projects/long-horizon/naren_workspace/r11/baselines
export ABF_ROOT=/home/projects/long-horizon/naren_workspace/r10/baselines/analytical/empty_abf_root FIN3D_CODE=/home/projects/long-horizon/approachb_final_gen/final3d_v4/code FIN3D_SRC=/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass MUJOCO_GL=disable CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 R11_KMAX=12
c=8
for v in orig fixed; do
  [ $v = orig ] && WT=$R/wt || WT=$W/wt_fix
  for i in $(seq 0 9); do o=$W/diag/$v/part_$i; mkdir -p $o
    ( cd $WT/analytical-baselines && ANALYTICAL_WORKTREES=$WT AB_OUT=$W/diag/$v DISCO_ROOT=$W/diag/$v/disco_root /usr/bin/time -f "%e %U %S" -o $o/.t taskset -c $c nice -n 10 /home/projects/long-horizon/abf_v2/env3d/bin/python $W/diag_run.py run --domain 3d --public $W/public_diag.jsonl --out $o --methods em4m,mosegman,msmcts --config paper --seeds 0 --budget 300 --part $i/10 --raw-paths $W/raw_paths_diag.json > $o/run.log 2>&1 ) &
    c=$((c+1)); done
done; wait; echo DONE > $W/diag/DONE
