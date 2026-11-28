#!/bin/bash
# R11 courtesy thermal watchdog (Blackwell): pauses ONLY this user's R11 physics workers (SIGSTOP) while the CPU package is >= 92 C and resumes
# them (SIGCONT) below 85 C.  It never touches other users' processes, the generator's own guard or any system thermal setting.  Logs to out/thermal.jsonl.
Z=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type)" = x86_pkg_temp ] && echo $z; done | head -1)
paused=0
while true; do
  t=$(( $(cat $Z/temp) / 1000 ))
  P=$(pgrep -u $(id -u) -f "physical3d.py work"); K=""; for p in $P; do K="$K $p $(ps -o pid= --ppid $p)"; done
  if [ $t -ge 92 ] && [ $paused = 0 ] && [ -n "$K" ]; then kill -STOP $K 2>/dev/null; paused=1; echo "{\"utc\": \"$(date -u +%FT%TZ)\", \"temp\": $t, \"action\": \"pause\"}" >> ~/r11/out/thermal.jsonl; fi
  if [ $t -lt 85 ] && [ $paused = 1 ]; then kill -CONT $K 2>/dev/null; paused=0; echo "{\"utc\": \"$(date -u +%FT%TZ)\", \"temp\": $t, \"action\": \"resume\"}" >> ~/r11/out/thermal.jsonl; fi
  [ -f ~/r11/THERMAL_STOP ] && { [ $paused = 1 ] && kill -CONT $K 2>/dev/null; exit 0; }
  sleep 15
done
