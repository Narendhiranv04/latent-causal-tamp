#!/bin/bash
# G4 closed-loop mechanics smoke (DEV diag roots K3-K5 only): R11 frozen O0 model as a stand-in (its own horizon feature sat3; STOP never
# used), R12 closed loop at H_max 12, B 32, 300 CPU-s. Checks: variable-length emission > 3, goal test before every action, retry rule,
# budget accounting, conversion to verifier jobs. Not a performance number.
W=/home/projects/long-horizon/naren_workspace/r12/disco; A=/home/projects/long-horizon/naren_workspace/r11/bl_audit
source $W/hosts/env_gvlab2.sh; export DISCO_HFEAT=sat3; mkdir -p $TMPDIR $W/gates/smoke
M=/home/projects/long-horizon/naren_workspace/r10/baselines/learned/code/disco_grid/reports/final/frozen_models/3d_R1_ALL_succonly_s0
python3 -c "import json;S=json.load(open('$A/diag_sel.json'));print('\n'.join(r for k in ('3','4','5') for r in S[k]))" > $W/gates/smoke/roots.txt
cd $W; for i in 0 1; do taskset -c $((38+i)) nice -n 10 $PY r12_closed_loop.py --model-dir $M --public $A/public_diag.jsonl --raw-paths $A/raw_paths_diag.json --out $W/gates/smoke/pred_$i.jsonl --roots $W/gates/smoke/roots.txt --part $i/2 --method DISCO-R12-SMOKE > $W/gates/smoke/log_$i.txt 2>&1 & done; wait
cat $W/gates/smoke/pred_*.jsonl > $W/gates/smoke/pred.jsonl; $PY tests/mkjobs.py $W/gates/smoke/pred.jsonl $A/raw_paths_diag.json $W/gates/smoke/jobs.json SMOKE
export FIG3_STORE=$W/gates/vstore; cd /home/projects/long-horizon/naren_workspace/r11/code/approach_b_final/fig3_retarget/kgt3/r11
nice -n 10 $PY phys_ext.py work $W/gates/smoke/jobs.json $W/gates/smoke/verify.jsonl 2 38 50000 30.0 >> $W/gates/smoke/verify.log 2>&1
echo SMOKE_DONE >> $W/gates/smoke/log_0.txt
