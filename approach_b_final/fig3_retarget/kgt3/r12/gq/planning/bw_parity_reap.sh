#!/bin/bash
# PARITY: REAP original 12h, unchanged harness, R10 sanity_val3 (3 REAP-VAL roots) on Blackwell vs gvlab2 R10 sanity_val3.csv
bash $HOME/r12/gqp/w/r12/reap/run_eval_r12.sh $HOME/r12/reap $HOME/r12/gqp/w/r10/reap/data sanity_val3 $HOME/r12/reap/models/orig_12h reap12h $GQ_CPU 1 $HOME/r12/gqp/w/par_reap
