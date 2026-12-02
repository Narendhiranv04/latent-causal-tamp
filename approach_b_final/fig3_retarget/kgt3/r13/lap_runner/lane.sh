#!/bin/bash
# R13 laptop CPU lane: pulls the next job line from jobs.txt (flock counter), runs it single-threaded on a fixed core; resumable
# (the planners skip finished roots; a job is marked done only on exit 0).  Memory guard: waits while MemAvailable < 2.5 GB.
L=/home/naren/kgt3_runs/r13/lap; CORE=$1; source $L/env.sh; export R13_BSCORE=1
while true; do
  while [ $(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo) -lt 2500 ]; do sleep 30; done
  [ -f $L/STOP ] && exit 0
  n=$(flock $L/.lock bash -c "n=\$(cat $L/next 2>/dev/null || echo 0); echo \$((n+1)) > $L/next; echo \$n")
  line=$(sed -n "$((n+1))p" $L/jobs.txt); [ -z "$line" ] && exit 0
  IFS='|' read EXP KIND RUN C ROOTS H <<< "$line"; O=$L/runs/$RUN; mkdir -p $O
  case $RUN in calsel*) ROS=$L/in/PUBLIC_calsel.jsonl;; calaud*) ROS=$L/in/PUBLIC_calaud.jsonl;; *) ROS=$L/in/PUBLIC_dev.jsonl;; esac
  [ -f $O/PUBLIC.jsonl ] || cp $ROS $O/PUBLIC.jsonl
  [ -f $O/DONE_$C ] && continue
  conc=$(pgrep -fc "kgt3_runs/r13/lap/runs/.*/trace_")
  echo "start job=$C host=$(hostname) lane_core=$CORE dev=cpu bscore=$R13_BSCORE conc_cpu_lanes=$conc utc=$(date -u +%FT%TZ) load=$(cut -d' ' -f1 /proc/loadavg) memavail_mb=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)" >> $O/lanes.txt
  t0=$(date +%s)
  cd $KG/r13
  if [ $KIND = plan_r13 ]; then
    taskset -c $CORE nice -n 5 $PY plan_r13.py plan $O/PUBLIC.jsonl $CFG $O/trace_$C.jsonl --arms GA-MCTS --H $H --horizon 300 --mexact 8 --pwfix 1 --roots $ROOTS --audit-open $O/OPEN_AUDIT_$C.json --tag r13_${EXP}_lapcpu >> $O/plan_$C.log 2>&1 && touch $O/DONE_$C
  else
    taskset -c $CORE nice -n 5 $PY ova_r13.py plan $O/PUBLIC.jsonl $CFG $O/trace_$C.jsonl --arms B-ASSIGN --seed 0 --H $H --horizon 300 --roots $ROOTS --audit-open $O/OPEN_AUDIT_$C.json --tag r13_${EXP}_lapcpu >> $O/plan_$C.log 2>&1 && touch $O/DONE_$C
  fi
  echo "end job=$C lane_core=$CORE rc=$? wall_s=$(( $(date +%s)-t0 )) utc=$(date -u +%FT%TZ) load=$(cut -d' ' -f1 /proc/loadavg)" >> $O/lanes.txt
done
