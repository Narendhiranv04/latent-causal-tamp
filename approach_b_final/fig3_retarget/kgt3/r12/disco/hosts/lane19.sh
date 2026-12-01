#!/bin/bash
W=/home/nav/r12/disco; cd $W
until [ -f /home/nav/r12/nor/LANE_19_RETURNED ]; do sleep 60; done
[ $(ls trees/R1/*/driver_summary.json 2>/dev/null | wc -l) -lt 80 ] && bash hosts/run_trees_gvlab.sh $W/r1_short_roots.txt $W/trees/R1 R1short_x 24 32 1 19 --p0 /scratch/nav/disco_grid/runs/p0/3d/s0/model.pt
