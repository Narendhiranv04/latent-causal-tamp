#!/bin/bash
# DISCO R12 dev validation (closed loop, H 12, B 32, 300 CPU-s) of one model dir on the dev sets (short VAL 40 + R12 long VAL),
# split over the given CPUs (one process per CPU).  devval_gvlab.sh MODEL_DIR TAG CPU_LIST(comma)   -> devval/TAG/pred_*.jsonl
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh; O=$W/devval/$2; mkdir -p $O
[ -f devval/public_dev.jsonl ] || $PY - <<'P'
import json, os, sys
sys.path.append(os.environ["ABF_CODE"]); import contracts as CT
W = "/home/nav/r12/disco"; out = open(f"{W}/devval/public_dev.jsonl", "w"); raw = {}
for l in open(f"{W}/bundle_sval/public_sval.jsonl"):
    r = json.loads(l); r["dev_set"] = "shortVAL"; out.write(json.dumps(r) + "\n"); raw[r["root_id"]] = f"{W}/bundle_sval/roots/{r['root_id']}.json"
m = json.load(open("/home/nav/r12/data/R12_DATASET_MANIFEST.json"))
for r in m["roots"]:
    if r["split"] == "VAL":
        p = f"/home/nav/r12/data/roots/val/{r['root_id']}.json"
        if not os.path.exists(p): print("MISSING", p, file=sys.stderr); continue
        rec = json.load(open(p)); out.write(json.dumps({"domain": "3d", "root_id": r["root_id"], "inputs": CT.view3d(rec), "K_legacy": f"L{r['L']}", "dev_set": "longVAL"}) + "\n"); raw[r["root_id"]] = p
json.dump(raw, open(f"{W}/devval/raw_dev.json", "w")); print(len(raw), "dev roots")
P
IFS=, read -ra C <<< "$3"; n=${#C[@]}
for i in $(seq 0 $((n-1))); do
  taskset -c ${C[$i]} nice -n 10 $PY r12_closed_loop.py --model-dir $1 --public devval/public_dev.jsonl --raw-paths devval/raw_dev.json --out $O/pred_$i.jsonl --part $i/$n --method DISCO-R12-$2 --witness $O/wit > $O/log_$i.txt 2>&1 &
done; wait; echo DEVVAL_DONE > $O/DONE
