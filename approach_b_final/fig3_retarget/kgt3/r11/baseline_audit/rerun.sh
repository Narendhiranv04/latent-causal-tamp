#!/bin/bash
# R11 baseline-audit CORRECTED analytical rerun (frozen protocol: BASELINE_RERUN_PROTOCOL.md).  E-M4M / MO-SeGMan / MS-MCTS, paper config,
# seed 0, 300 CPU-s, R11_KMAX=12, wt_fix (envs.py length-cap lift = only change).  Roots: 99 BENCH_COMP_3D + 18 fresh long (r11g/r11h ids,
# public rows only).  New namespace bl_audit/rerun; the original outputs are untouched.  21 parts on gvlab2 CPUs 22-28,30-43 (11/21/29 busy with the dev diagnostic), nice 10; resumable.
W=/home/projects/long-horizon/naren_workspace/r11/bl_audit; R=/home/projects/long-horizon/naren_workspace/r11/baselines; F=/home/projects/long-horizon/naren_workspace/r11/fresh
export ANALYTICAL_WORKTREES=$W/wt_fix ABF_ROOT=/home/projects/long-horizon/naren_workspace/r10/baselines/analytical/empty_abf_root FIN3D_CODE=/home/projects/long-horizon/approachb_final_gen/final3d_v4/code FIN3D_SRC=/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass AB_OUT=$W/rerun DISCO_ROOT=$W/rerun/disco_root MUJOCO_GL=disable CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 R11_KMAX=12
mkdir -p $W/rerun
if [ ! -f $W/rerun/public_rerun.jsonl ]; then
  python3 - <<PY
import json
out=open("$W/rerun/public_rerun.jsonl","w"); raw={}
cr=json.load(open("$R/input/raw_paths_comp_sanitized.json")); fr=json.load(open("$F/raw_paths_fresh_sanitized.json"))
for l in open("$R/input/public_comp.jsonl"):
    r=json.loads(l); out.write(l if l.endswith("\n") else l+"\n"); raw[r["root_id"]]=cr[r["root_id"]]
for l in open("$F/PUBLIC_fresh.jsonl"):
    r=json.loads(l)
    if r["root_id"].split("-")[1] in ("r11g","r11h"):
        out.write(l if l.endswith("\n") else l+"\n"); raw[r["root_id"]]=fr[r["root_id"]]
json.dump(raw,open("$W/rerun/raw_paths_rerun.json","w"),indent=1); print(len(raw))
PY
fi
cd $W/wt_fix/analytical-baselines
CPUS=(22 23 24 25 26 27 28 30 31 32 33 34 35 36 37 38 39 40 41 42 43)
for i in $(seq 0 20); do o=$W/rerun/part_$i; mkdir -p $o
  ( /usr/bin/time -f "%e %U %S" -o $o/.t taskset -c ${CPUS[$i]} nice -n 10 /home/projects/long-horizon/abf_v2/env3d/bin/python $W/diag_run.py run --domain 3d --public $W/rerun/public_rerun.jsonl --out $o --methods em4m,mosegman,msmcts --config paper --seeds 0 --budget 300 --part $i/21 --raw-paths $W/rerun/raw_paths_rerun.json > $o/run.log 2>&1 ) &
done; wait; echo DONE > $W/rerun/DONE
