#!/usr/bin/env bash
# R12 REAP Blackwell thermal guard (replaces gvlab2 thermo2.py). Adaptive active-worker count A in [AMIN, NW]: every 30 s it averages the
# CPU package temperature (coretemp temp1) over 5 s and reads the GPU temperature; CPU >= HI (95 C) or GPU >= 87 C -> A -= 2; three
# consecutive readings with CPU < LO (85 C) and GPU < 80 C -> A += 1. Workers with rank >= A are paused at their next episode boundary
# (ctrl/off_<rank>, the patched worker's native pause point; no SIGSTOP, so no episode is corrupted). Logs every change + every 10 min.
# Stop: touch ctrl/STOP_GUARD (workers it paused stay paused until their off_ files are removed).
#   setsid nohup bash thermo_bw.sh CTRL_DIR NW [A0] [HI] [LO] [AMIN] > thermo_bw.log 2>&1 &
# R12 Blackwell run uses: thermo_bw.sh ctrl/r12_reapB_s0_bw 18 12 100 90 8 (285K TjMax 105 C; 95 C left only 6 workers active)
C=$1; NW=$2; A=${3:-$2}; HI=${4:-95}; LO=${5:-85}; AMIN=${6:-6}; cool=0; n=0
apply() { for r in $(seq 0 $((NW-1))); do if [ $r -lt $A ]; then rm -f $C/off_$r; else touch $C/off_$r; fi; done; }
apply
while [ ! -e $C/STOP_GUARD ]; do
  s=0; for k in 1 2 3 4 5; do s=$((s + $(cat /sys/class/hwmon/hwmon3/temp1_input))); sleep 1; done; t=$((s / 5000))
  g=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | head -1)
  if { [ $t -ge $HI ] || [ $g -ge 87 ]; } && [ $A -gt $AMIN ]; then
    A=$((A-2)); [ $A -lt $AMIN ] && A=$AMIN; cool=0; apply; echo "$(date -u +%FT%TZ) DOWN A=$A cpu=$t gpu=$g"
  elif [ $t -lt $LO ] && [ $g -lt 80 ] && [ $A -lt $NW ]; then
    cool=$((cool+1)); if [ $cool -ge 3 ]; then A=$((A+1)); cool=0; apply; echo "$(date -u +%FT%TZ) UP A=$A cpu=$t gpu=$g"; fi
  else cool=0; fi
  [ $((n % 20)) = 0 ] && echo "$(date -u +%FT%TZ) A=$A cpu=$t gpu=$g load=$(cut -d' ' -f1 /proc/loadavg) mem_avail_GB=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)"
  n=$((n+1)); sleep 25
done
echo "$(date -u +%FT%TZ) STOP_GUARD A=$A"
