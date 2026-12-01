#!/bin/bash
# Laptop relay for DISCO cross-host work (gvlab <-> Blackwell; no direct ssh). Every 3 min:
# (1) copy finished Blackwell R2B trees (only if Blackwell tree parity PASS) into gvlab trees/R2B, then release the gvlab claim;
#     when all 40 are back, kill the claim-holder sleep.  (2) when gvlab fits/B_P2 is COMPLETE: copy it to Blackwell and submit the
#     odd-half B_P2 dev-VAL per-root jobs (prio 1); (3) copy Blackwell B_P2 dev preds back to gvlab devval/B_P2_s0/pred_bw.jsonl.
BW=user1@10.4.25.63; G=gvlab; L=/home/naren/kgt3_runs/r12/disco/sync.log; log(){ echo "$(date -u +%FT%TZ) $*" >> $L; }
while true; do
  par=$(ssh $BW 'cat ~/r12/dsync/parity/PARITY_tree.txt 2>/dev/null' | cut -c1-4)
  if [ "$par" = PASS ]; then
    for r in $(ssh $BW 'cd ~/r12/dsync/disco/trees/R2B 2>/dev/null && ls */driver_summary.json 2>/dev/null | cut -d/ -f1'); do
      ssh $G "test -f /home/nav/r12/disco/trees/R2B/$r/driver_summary.json" && continue
      ssh $BW "tar cf - -C ~/r12/dsync/disco/trees/R2B $r" | ssh $G "cd /home/nav/r12/disco/trees/R2B && tar xf - && rm -f .claim_$r" && log "R2B $r back"
    done
    ssh $G 'cd /home/nav/r12/disco; n=0; while read k r; do test -f trees/R2B/$r/driver_summary.json && n=$((n+1)); done < bw_r2b.txt; [ $n -ge 40 ] && [ -f bw_holder.pid ] && kill $(cat bw_holder.pid) && mv bw_holder.pid bw_holder.pid.done && echo HOLDER_RELEASED' | grep -q HOLDER && log "all 40 back, holder released"
  elif [ "$par" = FAIL ]; then log "TREE PARITY FAIL - not importing"; fi
  if ssh $G 'test -f /home/nav/r12/disco/fits/B_P2/COMPLETE.json -a -f /home/nav/r12/disco/devval/bw_half.txt' && ! ssh $BW 'test -f ~/r12/dsync/disco/fits/B_P2/COMPLETE.json'; then
    ssh $G 'cd /home/nav/r12/disco; tar cf - fits/B_P2 devval/bw_half.txt' | ssh $BW 'cd ~/r12/dsync/disco && tar xf -' && log "B_P2 copied to BW"
    ssh $BW 'cd ~/r12/dsync/jobs; export GQ=/home/user1/r12/gqp/q; for r in $(cat ~/r12/dsync/disco/devval/bw_half.txt); do f=dvB2_$r.sh; printf "%s\n" "#!/bin/bash" "# B_P2 s0 dev-VAL (odd half), one VAL root" "W=/home/user1/r12/dsync/disco; source \$W/hosts/env_bw.sh; cd \$W; echo $r > \$GQ_OUT/roots.txt" "\$PY r12_closed_loop.py --model-dir fits/B_P2/s0 --public devval/public_dev.jsonl --raw-paths devval/raw_dev.json --out devval/B_P2_s0/pred_bw_$r.jsonl --roots \$GQ_OUT/roots.txt --seed 0 --method DISCO-R12-B_P2-s0 --witness \$GQ_OUT/wit > \$GQ_OUT/log.txt 2>&1" > $f; mkdir -p ~/r12/dsync/disco/devval/B_P2_s0; bash $GQ/submit.sh $f 1 disco dvB2_$r > /dev/null; done' && log "B_P2 dev jobs submitted on BW"
  fi
  if ssh $BW 'test -f ~/r12/dsync/disco/fits/B_P2/COMPLETE.json'; then
    ssh $BW 'cat ~/r12/dsync/disco/devval/B_P2_s0/pred_bw_*.jsonl 2>/dev/null' | ssh $G 'cat > /home/nav/r12/disco/devval/B_P2_s0/pred_bw.jsonl.tmp && mv /home/nav/r12/disco/devval/B_P2_s0/pred_bw.jsonl.tmp /home/nav/r12/disco/devval/B_P2_s0/pred_bw.jsonl'
  fi
  sleep 180
done
