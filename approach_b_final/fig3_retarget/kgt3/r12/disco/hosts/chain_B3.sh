#!/bin/bash
# R12 final directive (2026-12-01): replaces chain_B2.sh (06:00 deadline fallback, Arm-B R2 = 86 short + first 45 long).  Restores the
# pre-deadline Arm-B schedule (chain_gvlab_B.sh / DISCO_BUDGET_RULE.md): R2B on ALL 242 Arm-B roots (86 short + 156 long), with the
# budget rule's per-root budgets (short 24 iters / 32 calls, long 96 iters / 32 calls; chain_gvlab_B.sh had 96 iters for short too).
# Tree seeds depend only on the tag prefix "R2B" (r12_trees.py), so R2B / R2B_s / R2B_x* drivers share one seed stream + claims.
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh; L() { echo "$(date -u +%FT%TZ) $*" >> chain_B.log; }
P0='/scratch/nav/disco_grid/runs/p0/3d/s{seed}/model.pt'
until python3 -c "import sys,os;sys.exit(0 if all(os.path.exists('trees/R1/'+os.path.basename(l.strip())[:-5]+'/driver_summary.json') for l in open('r1_long_all.txt') if l.strip()) else 1)" && ! ps -eo args | grep -q "[r]12_trees.py .*/trees/R1 "; do sleep 60; done; L "R1 complete (B3)"
[ -f fits/B_P1/COMPLETE.json ] || { OMP_NUM_THREADS=4 FIT_THREADS=4 taskset -c 8-11 nice -n 10 $PY r12_fit.py $W/fits/B_P1 --streams $W/trees/R1 --roots $W/armB_roots.txt --round 1 --seeds 0,1,2 --p0-tmpl "$P0" > fits_B_P1.log 2>&1; L "B_P1 exit $?"; }
[ -f fits/B_P1/COMPLETE.json ] || exit 1
(setsid nohup bash hosts/run_trees_gvlab.sh $W/r1_short_roots.txt $W/trees/R2A R2A_x 24 32 2 17,18 --model $W/fits/A_P1/s0 > /dev/null 2>&1 < /dev/null &)
(setsid nohup bash hosts/join_A_to_R2B.sh > /dev/null 2>&1 < /dev/null &)
bash hosts/run_trees_gvlab.sh $W/r1_long_all.txt $W/trees/R2B R2B 96 32 9 8,9,10,11,12,13,14,15,16 --model $W/fits/B_P1/s0; L "R2B long driver exit"
bash hosts/run_trees_gvlab.sh $W/r1_short_roots.txt $W/trees/R2B R2B_s 24 32 9 8,9,10,11,12,13,14,15,16 --model $W/fits/B_P1/s0; L "R2B short driver exit"
until [ $(ls trees/R2B/*/driver_summary.json 2>/dev/null | wc -l) -ge 242 ] && ! ps -eo args | grep -q "[r]12_trees.py .*R2B"; do sleep 60; done; L "R2B complete 242"
(for i in $(seq 0 11); do setsid nohup bash hosts/devlane.sh $((8+i)) $i 12 > /dev/null 2>&1 < /dev/null & done)
OMP_NUM_THREADS=4 FIT_THREADS=4 taskset -c 8-11 nice -n 10 $PY r12_fit.py $W/fits/B_P2 --streams $W/trees/R1,$W/trees/R2B --roots $W/armB_roots.txt --round 2 --seeds 0,1,2 --prev $W/fits/B_P1 > fits_B_P2.log 2>&1; L "B_P2 exit $?"
