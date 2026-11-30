#!/bin/bash
# verify.sh JOBS OUT WORKERS CPU_LO   (unchanged phys_ext.py R11_EXT_12 evaluator; resumable)
W=/home/projects/long-horizon/naren_workspace/r11
export FIG3_STORE=$W/bl_audit/store FIN3D_CODE=/home/projects/long-horizon/approachb_final_gen/final3d_v4/code FIN3D_SRC=/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass OMP_NUM_THREADS=1 MUJOCO_GL=disable PYTHONDONTWRITEBYTECODE=1
mkdir -p $FIG3_STORE; cd $W/code/approach_b_final/fig3_retarget/kgt3/r11
/usr/bin/time -f "%e %U %S" -o $2.t nice -n 10 /home/projects/long-horizon/abf_v2/env3d/bin/python phys_ext.py work $1 $2 $3 $4 50000 30.0 >> $2.log 2>&1
