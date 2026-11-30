#!/bin/bash
# DISCO thermal pause (any host; never raises a guard): every 15 s read the hottest CPU sensor (k10temp Tctl / coretemp package /
# thermal zones); >= 85 C -> SIGSTOP DISCO R12 drivers + pool children (this workspace); < 80 C -> SIGCONT.  Stop: touch W/THERMAL_GUARD_STOP.
W=$1; cd $W; st=run; rm -f THERMAL_GUARD_STOP
while [ ! -f THERMAL_GUARD_STOP ]; do
  t=$( (for h in /sys/class/hwmon/hwmon*; do case "$(cat $h/name 2>/dev/null)" in coretemp|k10temp|zenpower) cat $h/temp*_input;; esac; done; cat /sys/class/thermal/thermal_zone*/temp) 2>/dev/null | sort -n | tail -1); t=$(( ${t:-0} / 1000 ))
  drv=$(ps -u $(id -u) -o pid=,args= | awk '/r12_trees\.py|r12_closed_loop\.py/ && !/time -f/ {print $1}'); all="$drv $(for p in $drv; do pgrep -P $p; done)"
  if [ $t -ge ${HI:-85} ] && [ "$st" = run ]; then st=paused; echo "$(date +%FT%T) T=$t PAUSE" >> thermal_pause.log
  elif [ $t -lt ${LO:-80} ] && [ "$st" = paused ]; then st=run; [ -n "${all// }" ] && kill -CONT $all; echo "$(date +%FT%T) T=$t RESUME" >> thermal_pause.log; fi
  [ "$st" = paused ] && [ -n "${all// }" ] && kill -STOP $all 2>/dev/null
  sleep 15
done
drv=$(ps -u $(id -u) -o pid=,args= | awk '/r12_trees\.py|r12_closed_loop\.py/ && !/time -f/ {print $1}'); for p in $drv; do kill -CONT $p $(pgrep -P $p) 2>/dev/null; done
