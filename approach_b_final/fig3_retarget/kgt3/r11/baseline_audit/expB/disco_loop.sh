#!/bin/bash
# Exp B: DISCO depth-6 trees on newly accepted K>=4 derivation children of this host (ledger ~/r11x/der), batch by batch.
# Worker count / first CPU from files (LOOP_WORKERS, LOOP_CPU) so lanes can grow when generation stops.  Stops when LOOP_STOP exists.
#   disco_loop.sh PY MODEL [extra env via caller]
cd ~/r11x/expB; PY=$1; MODEL=$2
while [ ! -f LOOP_STOP ]; do
  python3 - <<'P' > loop_roots.txt
import json, os
L = [json.loads(l) for l in open(os.path.expanduser("~/r11x/der/ledger_r8b.jsonl")) if l.strip()]
for r in L:
    if r.get("accepted") and r.get("step") in ("K4", "K5") and r.get("child_path") and os.path.exists(r["child_path"]):
        if not os.path.exists(os.path.expanduser(f"~/r11x/expB/trees/{r['root_id']}")):
            print(r["child_path"])
P
  n=$(wc -l < loop_roots.txt)
  if [ "$n" -gt 0 ]; then
    W=$(cat LOOP_WORKERS); C=$(cat LOOP_CPU); [ "$W" -gt "$n" ] && W=$n
    nice -n 10 $PY disco_trees.py loop_roots.txt trees --H 6 --calls 64 --iters 48 --workers $W --cpu-lo $C --model $MODEL >> loop.log 2>&1
  else sleep 300; fi
done
