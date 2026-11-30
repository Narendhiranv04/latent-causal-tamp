#!/bin/bash
# DISCO thermal pause on gvlab2 (never raises any guard): every 15 s read Tctl; if >= 85 C, SIGSTOP all DISCO R12 python processes
# (r12_trees.py / r12_closed_loop.py and their pool children, matched by this workspace path); resume (SIGCONT) when Tctl < 80 C.
# Paused work loses nothing (MCTS CPU accounting uses process_time). Log: thermal_pause.log. Stop: touch THERMAL_GUARD_STOP.
W=/home/projects/long-horizon/naren_workspace/r12/disco; cd $W; st=run
while [ ! -f THERMAL_GUARD_STOP ]; do
  t=0; for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = k10temp ] && t=$(( $(cat $h/temp1_input) / 1000 )); done
  pids=$(ps -u $(id -u) -o pid=,args= | awk -v w="$W" '($0 ~ /r12_trees\.py|r12_closed_loop\.py/ || ($0 ~ /multiprocessing/ && $0 ~ /env3d/)) {print $1}')
  # pool children carry no script path: include children of matched drivers only
  drv=$(ps -u $(id -u) -o pid=,args= | awk '/r12_trees\.py|r12_closed_loop\.py/ && !/time -f/ {print $1}')
  kids=$(for p in $drv; do pgrep -P $p; done)
  all="$drv $kids"
  if [ $t -ge 85 ] && [ "$st" = run ]; then [ -n "${all// }" ] && kill -STOP $all; st=paused; echo "$(date +%FT%T) Tctl=$t PAUSE $all" >> thermal_pause.log
  elif [ $t -lt 80 ] && [ "$st" = paused ]; then [ -n "${all// }" ] && kill -CONT $all; st=run; echo "$(date +%FT%T) Tctl=$t RESUME" >> thermal_pause.log; fi
  [ "$st" = paused ] && [ -n "${all// }" ] && kill -STOP $all 2>/dev/null
  sleep 15
done
for p in $(ps -u $(id -u) -o pid=,args= | awk '/r12_trees\.py|r12_closed_loop\.py/ && !/time -f/ {print $1}'); do kill -CONT $p $(pgrep -P $p) 2>/dev/null; done
