#!/usr/bin/env python3
"""Prediction lines -> unchanged R11_EXT_12 verifier jobs (same rule as bjobs_audit.py: every REPAIR -> one X_CHUNKED job, bounds [L],
endpoint Y for t0).  mkjobs.py PRED.jsonl RAW_PATHS.json JOBS.json [TAG]"""
import json, sys
pred, rawp, out = sys.argv[1:4]; tag = sys.argv[4] if len(sys.argv) > 4 else "R12D"
P = json.load(open(rawp)); jobs, seen = [], set()
for l in open(pred):
    r = json.loads(l)
    if r["decision"] != "REPAIR" or not r.get("moves"):
        continue
    order = [[m["object_id"], [int(m["destination_cell"]) // 6, int(m["destination_cell"]) % 6]] for m in r["moves"]]
    key = f"{tag}|{r['root_id']}|{json.dumps(order)}"
    if key in seen:
        continue
    seen.add(key); rec = json.load(open(P[r["root_id"]]))
    jobs.append({"key": key, "root_id": r["root_id"], "path": P[r["root_id"]], "kind": "X_CHUNKED", "order": order, "bounds": [len(order)], "y": {"target": "t0", "goal": rec["goal"]}})
json.dump(jobs, open(out, "w")); print(len(jobs), "jobs")
