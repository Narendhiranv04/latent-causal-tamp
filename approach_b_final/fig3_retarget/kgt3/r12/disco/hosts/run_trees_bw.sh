#!/bin/bash
# run_trees_gvlab.sh ROOTS_TXT OUT TAG ITERS CALLS WORKERS CPUS PRIOR_ARGS...   (gvlab; resumable; log OUT/run_TAG.log)
W=/home/user1/r12/disco; source $W/hosts/env_blackwell.sh; mkdir -p $2
cd $W && exec /usr/bin/time -f "%e %U %S %M" -o $2/time_$3.txt nice -n 10 $PY r12_trees.py $1 $2 --tag $3 --iters $4 --calls $5 --workers $6 --cpus $7 "${@:8}" >> $2/run_$3.log 2>&1
