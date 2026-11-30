#!/usr/bin/env python3
"""Verification jobs for sealed NOR predictions (evaluator side): every REPAIR -> one X_CHUNKED R11_EXT_12 job, bounds [L] (continuous
carried-state plan, no interim connector), exact (root, ordered moves) dedup; same rule as r11/baseline_audit/bjobs_audit.py.
    vjobs.py RAW_PATHS.json OUT_JOBS.json PRED.jsonl [PRED.jsonl ...]   -> OUT_JOBS.json + OUT_JOBS_selection.json"""
import json, sys

paths = json.load(open(sys.argv[1]))
out = sys.argv[2]
jobs, sel, seen = [], [], set()
for f in sys.argv[3:]:
    for l in open(f):
        r = json.loads(l)
        rid = r["root_id"]
        base = {"src": f, "root_id": rid, "decision": r["decision"], "termination": r.get("termination")}
        if r["decision"] != "REPAIR" or not r.get("moves"):
            sel.append({**base, "status": "NO_REPAIR", "m": 0})
            continue
        order = [[mv["object_id"], [int(mv["destination_cell"]) // 6, int(mv["destination_cell"]) % 6]] for mv in r["moves"]]
        key = f"R12NOR|{rid}|{json.dumps(order)}"
        sel.append({**base, "status": "QUEUED", "job": key, "m": len(order)})
        if key in seen:
            continue
        seen.add(key)
        rec = json.load(open(paths[rid]))
        jobs.append({"key": key, "root_id": rid, "path": paths[rid], "kind": "X_CHUNKED", "order": order, "bounds": [len(order)],
                     "y": {"target": "t0", "goal": rec["goal"]}})
json.dump(jobs, open(out, "w"))
json.dump(sel, open(out.replace(".json", "_selection.json"), "w"))
print(len(jobs), "jobs;", len(sel), "selections")
