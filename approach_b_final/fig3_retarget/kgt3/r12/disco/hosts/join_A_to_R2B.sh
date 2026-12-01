#!/bin/bash
# After Arm-A round 2 (R2A trees + A_P2 fit) the A lanes 17,18,19 join the shared R2B queues (claims; long list first, then short).
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh; L() { echo "$(date -u +%FT%TZ) $*" >> chain_B.log; }
until [ -f fits/A_P2/COMPLETE.json ] && [ -f fits/B_P1/COMPLETE.json ]; do sleep 60; done; L "A lanes 17-19 join R2B"
bash hosts/run_trees_gvlab.sh $W/r1_long_all.txt $W/trees/R2B R2B_x 96 32 3 17,18,19 --model $W/fits/B_P1/s0
bash hosts/run_trees_gvlab.sh $W/r1_short_roots.txt $W/trees/R2B R2B_xs 24 32 3 17,18,19 --model $W/fits/B_P1/s0; L "A-lane R2B drivers exit"
