#!/bin/bash
# R12 INVENTORY+EVAL relay (laptop), every 10 min: (1) planning-host results -> gvlab2 (registry copy): predictions/stats, REAP csv,
# per-host verification ledgers + seals; (2) every host's verification ledgers -> every other host (exact-key dedup). Small files only.
# Stop: touch /home/naren/kgt3_runs/r12/ie_relay.STOP
L=/home/naren/kgt3_runs/r12/ie_relay.log; GV=/home/nav/r12/gqp/m; BW=/home/user1/r12/gqp/m; R=home/projects/long-horizon/naren_workspace/r12/ie
while [ ! -f /home/naren/kgt3_runs/r12/ie_relay.STOP ]; do
  timeout 600 bash -c "ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab 'cd $GV && find $R/analytical $R/nor_out $R/verify -type f \( -name \"predictions*.jsonl\" -o -name \"stats*.jsonl\" -o -name \".t.*\" -o -name \"phys_*.jsonl\" \) 2>/dev/null | grep -v phys_cstar | grep -v phys_r12 | grep -v SEALS_cstar | tar cf - -T -' | ssh gvlab2.iiit.ac.in 'cd / && tar xf -'" && echo "$(date -u +%FT%TZ) gvlab->g2 ok" >> $L || echo "$(date -u +%FT%TZ) gvlab->g2 FAIL" >> $L
  timeout 600 bash -c "ssh user1@10.4.25.63 'cd ~/r12/gqp/w && find r12/ie/reap/out_orig12h -type f \( -name \"*.csv\" -o -name \"*rusage*\" \) 2>/dev/null | tar cf - -T -' | ssh gvlab2.iiit.ac.in 'cd /home/projects/long-horizon/naren_workspace && tar xf -'" && echo "$(date -u +%FT%TZ) bw-reap->g2 ok" >> $L || echo "$(date -u +%FT%TZ) bw-reap->g2 FAIL" >> $L
  timeout 600 bash -c "ssh user1@10.4.25.63 'cd $BW && find $R/verify -type f \( -name \"phys_*.jsonl\" \) 2>/dev/null | grep -v phys_cstar | grep -v phys_r12 | grep -v phys_gvlab_ | tar cf - -T -' | ssh gvlab2.iiit.ac.in 'cd / && tar xf -'" && echo "$(date -u +%FT%TZ) bw-verify->g2 ok" >> $L || echo "$(date -u +%FT%TZ) bw-verify->g2 FAIL" >> $L
  timeout 600 bash -c "ssh user1@10.4.25.63 'cd $BW && find $R/pred_extra -type f 2>/dev/null | tar cf - -T -' | ssh gvlab2.iiit.ac.in 'cd / && tar xf -'" && echo "$(date -u +%FT%TZ) bw-inbox->g2 ok" >> $L
  timeout 600 bash -c "ssh user1@10.4.25.63 'cd $BW && find $R/pred_extra -type f 2>/dev/null | tar cf - -T -' | ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab 'cd $GV && tar xf -'" && echo "$(date -u +%FT%TZ) bw-inbox->gvlab ok" >> $L
  # laptop verifier: inputs from the gvlab mirror (predictions, inbox, all ledgers) -> laptop mirror; laptop ledgers -> every host
  LM=/home/naren/kgt3_runs/r12/lm
  timeout 600 bash -c "ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab 'cd $GV && find $R/analytical $R/nor_out $R/pred_extra $R/verify -type f \( -name \"predictions*.jsonl\" -o -name \"*.jsonl\" -o -name \"jobs*.json\" \) 2>/dev/null | grep -v phys_pop-os_ | grep -v SEALS | grep -v \"/verify/jobs_\" | tar cf - -T -' | (cd $LM && tar xf -)" && echo "$(date -u +%FT%TZ) gvlab->laptop ok" >> $L
  for H in gvlab:$GV user1@10.4.25.63:$BW gvlab2.iiit.ac.in:/; do h=${H%%:*}; d=${H#*:}; (cd $LM && ls $R/verify/phys_pop-os_*.jsonl 2>/dev/null | tar cf - -T -) | timeout 300 ssh $h "cd $d && tar xf -"; done
  timeout 600 bash -c "ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab 'cd $GV && find $R/analytical $R/nor_out -type f -name \"predictions*.jsonl\" 2>/dev/null | tar cf - -T -' | ssh user1@10.4.25.63 'cd $BW && tar xf -'" && echo "$(date -u +%FT%TZ) gvlab-preds->bw ok" >> $L
  timeout 600 bash -c "ssh user1@10.4.25.63 'cd ~/r12/reap/benchB/out 2>/dev/null && find . -name \"*__*.csv\" | tar cf - -T -' | ssh gvlab2.iiit.ac.in 'mkdir -p /home/projects/long-horizon/naren_workspace/r12/ie/reap/out_armB && cd /home/projects/long-horizon/naren_workspace/r12/ie/reap/out_armB && tar xf -'" && echo "$(date -u +%FT%TZ) reapB->g2 ok" >> $L
  timeout 600 bash -c "ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab 'cd $GV && find $R/pred_extra -type f -name \"*.jsonl\" 2>/dev/null | tar cf - -T -' | ssh gvlab2.iiit.ac.in 'cd / && tar xf -'" && echo "$(date -u +%FT%TZ) gvlab-inbox->g2 ok" >> $L
  # other hosts' ledgers -> each host (never its own files)
  timeout 600 bash -c "ssh gvlab2.iiit.ac.in 'cd / && ls $R/verify/phys_*.jsonl | grep -v phys_gvlab_ | tar cf - -T -' | ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab 'cd $GV && tar xf -'"
  timeout 600 bash -c "ssh gvlab2.iiit.ac.in 'cd / && ls $R/verify/phys_*.jsonl | grep -v phys_Server_ | tar cf - -T -' | ssh user1@10.4.25.63 'mkdir -p $BW && cd $BW && tar xf -'"
  for h in gvlab:/home/nav/r12/gqp/q user1@10.4.25.63:r12/gqp/q; do n=${h%%:*}; timeout 120 bash -c "ssh $n 'cat ${h#*:}/jobs.jsonl 2>/dev/null' | ssh gvlab2.iiit.ac.in 'cat > /home/projects/long-horizon/naren_workspace/r12/ie/planning_jobs_${n//[^a-z0-9]/_}.jsonl'"; done
  timeout 900 bash /home/naren/kgt3_runs/r12/r13_roots_sync.sh >> $L 2>&1
  sleep 600
done
