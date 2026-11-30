#!/bin/bash
# run_trees_g2.sh ROOTS_TXT OUT TAG ITERS CALLS WORKERS CPUS PRIOR_ARGS...   (gvlab2; resumable; log OUT/run_TAG.log)
W=/home/projects/long-horizon/naren_workspace/r12/disco; source $W/hosts/env_gvlab2.sh; mkdir -p $TMPDIR $2
cd $W && exec /usr/bin/time -f "%e %U %S %M" -o $2/time_$3.txt nice -n 10 $PY r12_trees.py $1 $2 --tag $3 --iters $4 --calls $5 --workers $6 --cpus $7 "${@:8}" >> $2/run_$3.log 2>&1
