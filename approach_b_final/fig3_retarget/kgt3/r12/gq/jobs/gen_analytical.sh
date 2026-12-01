#!/bin/bash
# Generate gvlab2 queue jobs: corrected analytical baselines (E-M4M / MO-SeGMan / MS-MCTS), the frozen R11-audit corrected
# configuration unchanged (wt_fix = length_gt_3 lift only, R11_KMAX=12, paper config, seed 0, 300 CPU-s, diag_run.py instrumentation),
# i.e. identical to the corrected 117-root rerun (BASELINE_RERUN_PROTOCOL.md).  One job = one method x one hash part (run.py --part i/K;
# run.py skips roots already in predictions -> resumable).  Usage (on gvlab2): gen_analytical.sh COHORT PUBLIC RAWPATHS K PRIO
set -e
C=$1 PUB=$2 RAW=$3 K=$4 PRIO=$5; Q=${GQJ:-/home/projects/long-horizon/naren_workspace/r12/gq}; O=/home/projects/long-horizon/naren_workspace/r12/ie/analytical/out_$C
for m in em4m mosegman msmcts; do for i in $(seq 0 $((K-1))); do
  f=$Q/pending/.tmp_an_$$; cat > $f <<JOB
#!/bin/bash
# analytical $m $C part $i/$K (corrected cap-12, seed 0, 300 CPU-s)
W=/home/projects/long-horizon/naren_workspace/r11/bl_audit; o=$O/$m/part_$i; mkdir -p \$o
export ANALYTICAL_WORKTREES=\$W/wt_fix ABF_ROOT=/home/projects/long-horizon/naren_workspace/r10/baselines/analytical/empty_abf_root FIN3D_CODE=/home/projects/long-horizon/approachb_final_gen/final3d_v4/code FIN3D_SRC=/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass AB_OUT=\$o DISCO_ROOT=\$o/disco_root MUJOCO_GL=disable CUDA_VISIBLE_DEVICES= PYTHONDONTWRITEBYTECODE=1 R11_KMAX=12
cd \$W/wt_fix/analytical-baselines
echo "start \$(date -u +%FT%TZ) cpu=\$GQ_CPU conc=\$GQ_CONC"
/usr/bin/time -f "%e %U %S" -o \$o/.t.\$(date +%s) /home/projects/long-horizon/abf_v2/env3d/bin/python \$W/diag_run.py run --domain 3d --public $PUB --out \$o --methods $m --config paper --seeds 0 --budget 300 --part $i/$K --raw-paths $RAW
rc=\$?; echo "end \$(date -u +%FT%TZ) rc=\$rc"; exit \$rc
JOB
  chmod +x $f; mv $f $Q/pending/${PRIO}_ie_an_${C}_${m}_p$(printf %02d $i).sh
done; done; ls $Q/pending | grep -c "_an_$C"
