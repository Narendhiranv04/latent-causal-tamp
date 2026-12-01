#!/bin/bash
# Post-planning step (called every minute by bw_release.sh; idempotent): for each run dir runs/<cohort>_s<seed> whose queue jobs are all
# finished (none in hold_ova / pending / running / failed, at least one in done), seal it (ova.py seal: PLANS + CHECKPOINTS + SEAL files)
# and export every checkpoint incumbent to the verification inbox (export_pred.py).  Marker: <run>/EXPORTED.
source ~/r12/ova/code/approach_b_final/fig3_retarget/kgt3/r12/ordered_vs_assign/bwenv.sh
Q=~/r12/gqp/q; INBOX=/home/user1/r12/gqp/m/home/projects/long-horizon/naren_workspace/r12/ie/pred_extra; cd $P
for d in $W/runs/*_s[0-9]; do
  [ -e $d/EXPORTED ] && continue
  c=${d##*/}; coh=${c%_s*}; sd=${c##*_s}
  pat="_mcts_ova_s${sd}_[a-e]${coh}_c"
  ls $Q/hold_ova $Q/pending $Q/running $Q/failed 2>/dev/null | grep -q -- "$pat" && continue
  ls $Q/done 2>/dev/null | grep -q -- "$pat" || continue
  case $coh in fresh*) pub=$W/inputs/PUBLIC_fresh118.jsonl;; *) pub=$W/inputs/PUBLIC_$coh.jsonl;; esac
  cp $pub $d/PUBLIC.jsonl
  if $PYG ova.py seal $d >> $d/post.log 2>&1 && $PYG export_pred.py $d $pub $INBOX >> $d/post.log 2>&1; then
    date -u +%FT%TZ > $d/EXPORTED; echo "$(date -u +%FT%TZ) sealed+exported $c" >> $W/release.log
  else echo "$(date -u +%FT%TZ) post FAILED $c (see $d/post.log)" >> $W/release.log; fi
done
