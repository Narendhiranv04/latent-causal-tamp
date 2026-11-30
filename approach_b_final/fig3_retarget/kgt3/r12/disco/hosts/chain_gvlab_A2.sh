#!/bin/bash
# Arm-A round-2 fit after all 86 R2A trees exist (warm start from Arm-A P1/Q1 of the same seed).
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh
until [ $(ls trees/R2A/*/driver_summary.json 2>/dev/null | wc -l) -ge 86 ] && ! ps -eo args | grep -q "[r]12_trees.py .*R2A"; do sleep 60; done
taskset -c 19 nice -n 10 $PY r12_fit.py $W/fits/A_P2 --streams $W/trees/R1,$W/trees/R2A --roots $W/r1_short_roots.txt --round 2 --seeds 0,1,2 --prev $W/fits/A_P1 > fits_A_P2.log 2>&1
echo "$(date -u +%FT%TZ) A_P2 exit $?" >> chain_A.log
