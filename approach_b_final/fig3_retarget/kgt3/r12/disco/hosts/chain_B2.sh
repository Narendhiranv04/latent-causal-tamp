#!/bin/bash
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh; L() { echo "$(date -u +%FT%TZ) $*" >> chain_B.log; }
until python3 -c "import sys,os;sys.exit(0 if all(os.path.exists('trees/R1/'+os.path.basename(l.strip())[:-5]+'/driver_summary.json') for l in open('r1_long_all.txt') if l.strip()) else 1)" && ! ps -eo args | grep -q "[r]12_trees.py .*/trees/R1 "; do sleep 60; done; L "R1 complete"
OMP_NUM_THREADS=4 FIT_THREADS=4 taskset -c 8-11 nice -n 10 $PY r12_fit.py $W/fits/B_P1 --streams $W/trees/R1 --roots $W/armB_roots.txt --round 1 --seeds 0,1,2 --p0-tmpl '/scratch/nav/disco_grid/runs/p0/3d/s{seed}/model.pt' > fits_B_P1.log 2>&1; L "B_P1 exit $?"
[ -f fits/B_P1/COMPLETE.json ] || exit 1
(setsid nohup bash hosts/run_trees_gvlab.sh $W/r1_short_roots.txt $W/trees/R2A R2A_x 24 32 2 17,18 --model $W/fits/A_P1/s0 > /dev/null 2>&1 < /dev/null &)
bash hosts/run_trees_gvlab.sh $W/r2b_roots.txt $W/trees/R2B R2B 96 32 9 8,9,10,11,12,13,14,15,16 --model $W/fits/B_P1/s0; L "R2B driver exit"
OMP_NUM_THREADS=4 FIT_THREADS=4 taskset -c 8-11 nice -n 10 $PY r12_fit.py $W/fits/B_P2 --streams $W/trees/R1,$W/trees/R2B --roots $W/armB_roots.txt --round 2 --seeds 0,1,2 --prev $W/fits/B_P1 > fits_B_P2.log 2>&1; L "B_P2 exit $?"
