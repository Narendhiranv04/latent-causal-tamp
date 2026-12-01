#!/bin/bash
# Replaces the tail of chain_B3.sh (killed 2026-12-02 01:25 IST after it launched R2B): wait R2B 242, then B_P2 fit single-threaded
# (B_P1 seed 0 took 18,172 s with 4 threads vs ~60 s for seeds 1-2; 1 thread as A_P1/A_P2). Dev-VAL lanes run separately (CPUs 0-7).
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh; L() { echo "$(date -u +%FT%TZ) $*" >> chain_B.log; }
until [ $(ls trees/R2B/*/driver_summary.json 2>/dev/null | wc -l) -ge 242 ] && ! ps -eo args | grep -q "[r]12_trees.py .*R2B"; do sleep 60; done; L "R2B complete 242 (B4)"
FIT_THREADS=1 taskset -c 8 nice -n 10 $PY r12_fit.py $W/fits/B_P2 --streams $W/trees/R1,$W/trees/R2B --roots $W/armB_roots.txt --round 2 --seeds 0,1,2 --prev $W/fits/B_P1 > fits_B_P2.log 2>&1; L "B_P2 exit $?"
