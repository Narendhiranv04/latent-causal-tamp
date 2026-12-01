#!/bin/bash
# submit a job file atomically: bash submit.sh <local_job.sh> <prio 1-3> <stream> <name>
Q=${GQ:-/home/projects/long-horizon/naren_workspace/r12/gq}; f=$Q/pending/$2_$3_$4.sh
cp "$1" $Q/pending/.tmp.$$ && chmod +x $Q/pending/.tmp.$$ && mv $Q/pending/.tmp.$$ $f && echo "submitted $f"
