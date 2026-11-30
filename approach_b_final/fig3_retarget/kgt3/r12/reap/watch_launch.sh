#!/usr/bin/env bash
# Start one REAP run when Tctl < TMAX_START; relaunch ONLY if the guard stopped it before the first trainer iteration ("q_loss:"
# absent from the log); at most 5 relaunches.  bash watch_launch.sh O SEED DATA MODEL CORES WALL GPU
O=$1; SEED=$2; DATA=$3; MODEL=$4; CORES=$5; WALL=$6; GPU=$7; TMAX_START=${TMAX_START:-80}; W=$O/logs/watch_$MODEL.log
tctl() { for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = k10temp ] && { echo $(( $(cat $h/temp1_input) / 1000 )); return; }; done
         cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -n | tail -1 | awk '{print int($1/1000)}'; }
for try in 0 1 2 3 4 5; do
  until [ "$(tctl)" -lt "$TMAX_START" ]; do sleep 30; done
  rm -f $O/STOP; echo "$(date -u +%FT%TZ) try $try start Tctl=$(tctl)" >> $W
  [ $try -gt 0 ] && mv $O/logs/$MODEL.log $O/logs/$MODEL.try$((try-1)).log 2>/dev/null
  bash $O/r12_launch.sh $O $SEED $DATA $MODEL $CORES $WALL $GPU
  if grep -q "q_loss:" $O/logs/$MODEL.log 2>/dev/null; then echo "$(date -u +%FT%TZ) training ran; done (STOP=$( [ -f $O/STOP ] && echo yes || echo no))" >> $W; exit 0; fi
  echo "$(date -u +%FT%TZ) try $try ended before first iteration (STOP=$( [ -f $O/STOP ] && echo yes || echo no)); guard: $(tail -1 $O/guard.log)" >> $W
  [ -f $O/STOP ] || exit 1
  sleep 300
done
echo "$(date -u +%FT%TZ) 5 relaunches exhausted" >> $W
