#!/bin/bash
# Laptop feeder: after laptop parity PASS, atomically claims BENCH_SHORT/fresh NOR+analytical planning jobs from the gvlab queue
# (ssh mv pending -> claimed_laptop: only one claimer can win), rewrites paths to the laptop mirror, wraps them so that results
# (*.jsonl, .t.*) stream back to the gvlab mirror and the claim is closed (done_laptop / back to pending on failure).
LQ=/home/naren/kgt3_runs/r12/lq; LM=/home/naren/kgt3_runs/r12/lm; GM=/home/nav/r12/gqp/m; GQ=/home/nav/r12/gqp/q
while [ ! -f $LQ/PARITY_OK ]; do [ -f $LQ/PARITY_FAILED ] && exit 1; sleep 60; done
ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab "mkdir -p $GQ/claimed_laptop $GQ/done_laptop"
while [ ! -f $LQ/ctl/STOP ]; do
  np=$(ls $LQ/pending | grep -vc "^0_vs_"); lanes=$(cat $LQ/ctl/max_lanes 2>/dev/null || echo 20); av=$(df --output=avail -k /home | tail -1)
  if [ $np -lt 3 ] && [ $av -gt 400000 ]; then
    for f in $(ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab "cd $GQ && for f in \$(ls pending | grep -E '^(2_ie_(2bs|3fr)_(an|nor)_|3_ie_.*_nor_)' | sort -r | head -6); do mv pending/\$f claimed_laptop/\$f 2>/dev/null && echo \$f; done"); do
      n=${f%.sh}; ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab "cat $GQ/claimed_laptop/$f" | sed -e "s#$GM/#$LM/#g" -e "s#/usr/bin/time #$LQ/timeshim #g"  > $LQ/jobsrc/$f
      cat > $LQ/pending/.t_$n <<JOB
#!/bin/bash
# laptop-run (timing host = laptop, co-loaded) of gvlab job $f
touch \$GQ_OUT/.start; bash $LQ/jobsrc/$f; rc=\$?
cd $LM && find home/projects/long-horizon/naren_workspace/r12/ie -newer \$GQ_OUT/.start -type f \( -name '*.jsonl' -o -name '.t.*' \) | tar cf - -T - | ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab 'cd $GM && tar xf -' || rc=9
if [ \$rc = 0 ]; then ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab "mv $GQ/claimed_laptop/$f $GQ/done_laptop/$f"; else ssh -o HostName=10.4.25.26 -o ConnectTimeout=30 gvlab "mv $GQ/claimed_laptop/$f $GQ/pending/$f"; fi
exit \$rc
JOB
      chmod +x $LQ/pending/.t_$n; mv $LQ/pending/.t_$n $LQ/pending/$f
    done
  fi
  scp -q $LQ/jobs.jsonl gvlab2.iiit.ac.in:/home/projects/long-horizon/naren_workspace/r12/ie/planning_jobs_laptop.jsonl 2>/dev/null
  sleep 30
done
