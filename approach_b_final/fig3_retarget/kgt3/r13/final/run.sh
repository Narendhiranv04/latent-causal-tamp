#!/bin/bash
# R13 FINAL (directive 2026-12-02 15:40): 340 paper scenes, arms GA-MCTS-ADAPT (online S1, tau .8, frozen R11 G-CAL), GA-MCTS (full budget),
# REC-PERM (panel e recursive row, algorithm unchanged), all with batched X scoring; R10 models (sha), H 12, m_exact 8, pwfix, floor, 300 s;
# 4 fixed planners on Blackwell GPU (CPUs 20-23); arm order rotated per root (pilot.py); resumable.
M=~/r11; K=$M/code/approach_b_final/fig3_retarget/kgt3; source <(sed -n "/^export PYG/,/^unset/p" $K/r11/bw.sh)
export R13_KG=$K R13_BSCORE=1 R11_POLICY=$M/out/R11_POLICY_FREEZE.json FIG3_STORE=$HOME/r13/store_final R11_EXT=1; mkdir -p $FIG3_STORE
O=$HOME/r13/final/run; CFG=$K/reports/r10/comp_configs/main.json
( while [ ! -f $O/ALL_DONE ]; do echo "$(date -u +%FT%TZ) gpu_procs=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | wc -l) gpu_util=$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader) load=$(cut -d" " -f1-3 /proc/loadavg)" >> $O/monitor.log; sleep 60; done ) &
for i in 0 1 2 3; do c=$((20+i)); ( echo "start shard=$i/4 cpu=$c utc=$(date -u +%FT%TZ) gpu_procs=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | wc -l) load=$(cut -d" " -f1 /proc/loadavg)" >> $O/lanes.txt
  cd $HOME/r13 && taskset -c $c $PYG plan_r13.py plan $O/PUBLIC.jsonl $CFG $O/trace_$i.jsonl --arms GA-MCTS-ADAPT,GA-MCTS,REC-PERM --H 12 --horizon 300 --mexact 8 --pwfix 1 --shard $i/4 --audit-open $O/OPEN_AUDIT_$i.json --tag r13_final_batched >> $O/plan_$i.log 2>&1
  echo "end shard=$i rc=$? utc=$(date -u +%FT%TZ)" >> $O/lanes.txt ) &
done; wait; touch $O/ALL_DONE
