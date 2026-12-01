#!/bin/bash
# REAP original 12h on bs395 chunk_00
echo "start $(date -u +%FT%TZ) cpu=$GQ_CPU"
bash /home/user1/r12/gqp/w/r12/reap/run_eval_r12.sh /home/user1/r12/reap /home/user1/r12/gqp/w/r12/ie/reap/data/bs395 chunk_00 /home/user1/r12/reap/models/orig_12h reap12h $GQ_CPU 1 /home/user1/r12/gqp/w/r12/ie/reap/out_orig12h/bs395
n=$(ls /home/user1/r12/gqp/w/r12/ie/reap/out_orig12h/bs395/chunk_00/chunk_00__chunk_00.csv 2>/dev/null | wc -l); echo "end $(date -u +%FT%TZ) csv=$n"; [ $n = 1 ]
