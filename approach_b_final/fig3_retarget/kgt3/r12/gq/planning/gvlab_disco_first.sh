#!/bin/bash
# gvlab: DISCO prio-1 eval jobs (table cells) launch before verification sweeps: while any 1_disco_* job is pending, idle/new
# 0_vs_* sweep files are parked in hold_vs/; afterwards they are released (resumable, nothing lost). MAIN 2026-12-02 07:50.
Q=/home/nav/r12/gqp/q; mkdir -p $Q/hold_vs
while ls $Q/pending | grep -q '^1_disco_'; do
  for f in $Q/pending/0_vs_*.sh; do [ -e "$f" ] && mv "$f" $Q/hold_vs/; done; sleep 5; done
for f in $Q/hold_vs/*.sh; do [ -e "$f" ] && mv "$f" $Q/pending/; done
echo "$(date -u +%FT%TZ) DISCO prio-1 all launched -> verification sweeps released" >> $Q/runner.log
