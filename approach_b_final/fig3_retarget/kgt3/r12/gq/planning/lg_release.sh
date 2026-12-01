#!/bin/bash
# Blackwell: when REAP training (pgid 1487001) exits, release the held LEGOLAS BS395 jobs (planning + finalize) into pending (8 lanes via grow.sh; MCTS takes 14 -> total 22)
Q=$HOME/r12/gqp/q
while kill -0 -1487001 2>/dev/null; do sleep 300; done
for f in $Q/hold/*_lg_* $Q/hold/*_lgz_*; do [ -e "$f" ] && mv "$f" $Q/pending/; done
echo "$(date -u +%FT%TZ) LG_RELEASE (REAP training exited)" >> $Q/runner.log
