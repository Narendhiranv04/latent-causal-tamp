#!/usr/bin/env bash
# R12 REAP Blackwell thermal/resource guard (replaces gvlab2 thermo2.py; Blackwell cooling is normal). Every 30 s: reads the CPU package
# temperature (coretemp temp1) and GPU temperature; at CPU >= HI (default 95 C) or GPU >= 87 C it pauses the upper half of the workers at
# their next episode boundary (ctrl/off_<rank>, the patched worker's native pause point; no SIGSTOP, so no episode is corrupted); it
# re-enables them after 3 consecutive readings below LO (default 85 C). Logs one line per change + one line every 10 min. Stop: touch ctrl/STOP_GUARD.
#   setsid nohup bash thermo_bw.sh CTRL_DIR NW [HI] [LO] > guard.log 2>&1 &
C=$1; NW=$2; HI=${3:-95}; LO=${4:-85}; paused=0; cool=0; n=0
while [ ! -e $C/STOP_GUARD ]; do
  t=$(( $(cat /sys/class/hwmon/hwmon3/temp1_input) / 1000 )); g=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | head -1)
  if [ $paused = 0 ] && { [ $t -ge $HI ] || [ $g -ge 87 ]; }; then
    for r in $(seq $((NW/2)) $((NW-1))); do touch $C/off_$r; done; paused=1; cool=0; echo "$(date -u +%FT%TZ) PAUSE upper half cpu=$t gpu=$g"
  elif [ $paused = 1 ] && [ $t -lt $LO ] && [ $g -lt 80 ]; then
    cool=$((cool+1)); if [ $cool -ge 3 ]; then for r in $(seq $((NW/2)) $((NW-1))); do rm -f $C/off_$r; done; paused=0; echo "$(date -u +%FT%TZ) RESUME cpu=$t gpu=$g"; fi
  else cool=0; fi
  [ $((n % 20)) = 0 ] && echo "$(date -u +%FT%TZ) cpu=$t gpu=$g paused=$paused load=$(cut -d' ' -f1 /proc/loadavg)"
  n=$((n+1)); sleep 30
done
echo "$(date -u +%FT%TZ) STOP_GUARD"
