#!/usr/bin/env python3
"""Baseline-audit verification jobs (evaluator side, gvlab2): same rule as baselines/bjobs.py (every REPAIR -> one X_CHUNKED R11_EXT_12
job, bounds [L], exact (root, ordered moves) dedup) for the corrected / Exp A prediction files.  Only the raw `path` field of the private
indices is read.  Jobs whose exact key was already verified in the original R11 baseline ledgers are not re-queued (exact-key reuse).
    python3 bjobs_audit.py OUT.json method=glob [method=glob ...]"""
import glob, json, sys
W = "/home/projects/long-horizon/naren_workspace"
P = {json.loads(l)["root_id"]: json.loads(l)["path"] for l in open(f"{W}/r10/comp/PRIVATE_bench_comp_3d.jsonl")}
P.update({r: v["path"] for r, v in json.load(open(f"{W}/r11/fresh/PRIVATE_fresh_g2.json")).items()})
done = set()
for f in (f"{W}/r11/baselines/phys_b.jsonl", f"{W}/r11/baselines/phys_fresh.jsonl"):
    for l in open(f):
        r = json.loads(l)
        if not r.get("censored"):
            done.add(r["key"])
jobs, sel, seen = [], [], set()
for spec in sys.argv[2:]:
    m, g = spec.split("=", 1)
    for f in sorted(glob.glob(g)):
        for l in open(f):
            r = json.loads(l); rid = r["root_id"]
            base = {"method": m, "root_id": rid, "decision": r["decision"], "src": f}
            if r["decision"] != "REPAIR" or not r.get("moves"):
                sel.append({**base, "status": "NO_REPAIR", "m": 0}); continue
            order = [[mv["object_id"], [int(mv["destination_cell"]) // 6, int(mv["destination_cell"]) % 6]] for mv in r["moves"]]
            key = f"R11B|{rid}|{json.dumps(order)}"
            sel.append({**base, "status": "QUEUED", "job": key, "m": len(order)})
            if key in seen or key in done:
                continue
            seen.add(key); rec = json.load(open(P[rid]))
            jobs.append({"key": key, "root_id": rid, "path": P[rid], "kind": "X_CHUNKED", "order": order, "bounds": [len(order)], "y": {"target": "t0", "goal": rec["goal"]}})
json.dump(jobs, open(sys.argv[1], "w")); json.dump(sel, open(sys.argv[1].replace(".json", "_selection.json"), "w"))
print(len(jobs), "new jobs;", len(sel), "selections")
