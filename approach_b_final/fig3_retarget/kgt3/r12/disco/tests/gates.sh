#!/bin/bash
# R12 DISCO physical gates on gvlab2 (cores 38-41). G1-G3 through the R12 env, then the unchanged R11_EXT_12 verifier on the emitted lines.
W=/home/projects/long-horizon/naren_workspace/r12/disco; A=/home/projects/long-horizon/naren_workspace/r11/bl_audit
source $W/hosts/env_gvlab2.sh; mkdir -p $TMPDIR $W/gates
cd $W && taskset -c 38 nice -n 10 $PY tests/gates_phys.py $A/public_diag.jsonl $A/raw_paths_diag.json $A/diag_sel.json $W/gates/phys > $W/gates/phys.log 2>&1
$PY tests/mkjobs.py $W/gates/phys/witness_preds.jsonl $A/raw_paths_diag.json $W/gates/phys/jobs.json
export FIG3_STORE=$W/gates/vstore; mkdir -p $FIG3_STORE; cd /home/projects/long-horizon/naren_workspace/r11/code/approach_b_final/fig3_retarget/kgt3/r11
nice -n 10 $PY phys_ext.py work $W/gates/phys/jobs.json $W/gates/phys/verify.jsonl 3 39 50000 30.0 >> $W/gates/phys/verify.log 2>&1
echo GATES_DONE >> $W/gates/phys.log
