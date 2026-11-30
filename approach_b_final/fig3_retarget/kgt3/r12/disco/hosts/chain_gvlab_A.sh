#!/bin/bash
# gvlab chain after short R1: (1) long R1 (gvlab share) on CPUs 16-18; (2) Arm A P1/Q1 fits s0-2 on CPU 19; (3) Arm A R2 (86 short
# roots, Arm-A P1/Q1 s0 prior, 24 iters / 32 calls) on CPU 19.  More lanes join later via extra drivers on the same lists (claims).
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh
until [ $(ls trees/R1/*/driver_summary.json 2>/dev/null | wc -l) -ge 86 ] && ! ps -eo args | grep -q "[r]12_trees.py .*R1short"; do sleep 60; done
echo "$(date -u +%FT%TZ) short R1 done" >> chain_A.log
ls $W/long_roots/*.json > r1_long_gv.txt
(setsid nohup bash hosts/run_trees_gvlab.sh $W/r1_long_gv.txt $W/trees/R1 R1long_gv 96 32 3 16,17,18 --p0 /scratch/nav/disco_grid/runs/p0/3d/s0/model.pt > /dev/null 2>&1 < /dev/null &)
taskset -c 19 nice -n 10 $PY r12_fit.py $W/fits/A_P1 --streams $W/trees/R1 --roots $W/r1_short_roots.txt --round 1 --seeds 0,1,2 --p0-tmpl '/scratch/nav/disco_grid/runs/p0/3d/s{seed}/model.pt' > fits_A_P1.log 2>&1
echo "$(date -u +%FT%TZ) A_P1 fit exit $?" >> chain_A.log
[ -f fits/A_P1/COMPLETE.json ] || exit 1
bash hosts/run_trees_gvlab.sh $W/r1_short_roots.txt $W/trees/R2A R2A 24 32 1 19 --model $W/fits/A_P1/s0
echo "$(date -u +%FT%TZ) R2A driver exit" >> chain_A.log
