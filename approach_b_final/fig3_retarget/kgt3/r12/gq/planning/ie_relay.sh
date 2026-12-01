#!/bin/bash
# R12 INVENTORY+EVAL relay (laptop): planning-host outputs -> gvlab2 (verification host), every 15 min. Only small result files
# (predictions/stats jsonl, REAP csv, queue job records). Idempotent; resumable. Stop: touch /home/naren/kgt3_runs/r12/ie_relay.STOP
L=/home/naren/kgt3_runs/r12/ie_relay.log; M=/home/nav/r12/gqp/m
while [ ! -f /home/naren/kgt3_runs/r12/ie_relay.STOP ]; do
  timeout 600 bash -c "ssh gvlab 'cd $M && find home/projects/long-horizon/naren_workspace/r12/ie/analytical home/projects/long-horizon/naren_workspace/r12/ie/nor_out -type f \( -name \"predictions*.jsonl\" -o -name \"stats*.jsonl\" -o -name \".t.*\" \) 2>/dev/null | tar cf - -T - ' | ssh gvlab2.iiit.ac.in 'cd / && tar xf -'" && echo "$(date -u +%FT%TZ) gvlab ok" >> $L || echo "$(date -u +%FT%TZ) gvlab FAIL" >> $L
  timeout 600 bash -c "ssh user1@10.4.25.63 'cd ~/r12/gqp/w && find r12/ie/reap/out_orig12h -type f \( -name \"*.csv\" -o -name \"*rusage*\" \) 2>/dev/null | tar cf - -T -' | ssh gvlab2.iiit.ac.in 'cd /home/projects/long-horizon/naren_workspace && tar xf -'" && echo "$(date -u +%FT%TZ) bw ok" >> $L || echo "$(date -u +%FT%TZ) bw FAIL" >> $L
  for h in gvlab:/home/nav/r12/gqp/q user1@10.4.25.63:r12/gqp/q; do n=${h%%:*}; timeout 120 bash -c "ssh $n 'cat ${h#*:}/jobs.jsonl 2>/dev/null' | ssh gvlab2.iiit.ac.in 'cat > /home/projects/long-horizon/naren_workspace/r12/ie/planning_jobs_${n//[^a-z0-9]/_}.jsonl'"; done
  sleep 900
done
