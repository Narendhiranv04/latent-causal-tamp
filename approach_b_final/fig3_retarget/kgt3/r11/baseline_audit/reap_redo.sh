cd /home/projects/long-horizon/naren_workspace/r11/bl_audit/reap && rm -f reap12h_3d_fresh_tmp.* phys_reap.jsonl* jobs_reap*
python3 /home/projects/long-horizon/naren_workspace/r11/reap/convert_fresh.py csv_long reap12h_3d_fresh_tmp.jsonl --allow-missing | tail -n 1
python3 - <<'PY'
import json,collections
o=open("reap12h_3d_fresh_long18.jsonl","w");c=collections.Counter()
for l in open("reap12h_3d_fresh_tmp.jsonl"):
  r=json.loads(l)
  if r["root_id"].split("-")[1] in ("r11g","r11h"): o.write(l);c[(r["decision"],len(r["moves"]))]+=1
print(sorted(c.items()))
PY
sha256sum reap12h_3d_fresh_long18.jsonl > SHA256SUMS
cd .. && python3 bjobs_audit.py reap/jobs_reap.json reap=reap/reap12h_3d_fresh_long18.jsonl
nohup bash verify.sh /home/projects/long-horizon/naren_workspace/r11/bl_audit/reap/jobs_reap.json /home/projects/long-horizon/naren_workspace/r11/bl_audit/reap/phys_reap.jsonl 1 12 > /dev/null 2>&1 &
