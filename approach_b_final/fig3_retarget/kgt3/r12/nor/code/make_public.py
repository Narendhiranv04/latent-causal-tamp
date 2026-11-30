#!/usr/bin/env python3
"""Public rows (contracts.view3d: the learner-visible inputs, no labels) + raw-path map for a directory of 3D root jsons.
    make_public.py ROOTS_DIR OUT_PUBLIC.jsonl OUT_RAW_PATHS.json      (cwd = <wt>/analytical-baselines)"""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), "approach_b_final"))
import contracts as CT  # noqa: E402

src, outp, outr = sys.argv[1:4]
P = {}
with open(outp, "w") as f:
    for p in sorted(glob.glob(os.path.join(src, "*.json"))):
        rec = json.load(open(p))
        rid = rec["ids"]["root_id"] if isinstance(rec.get("ids"), dict) and "root_id" in rec["ids"] else os.path.basename(p)[:-5]
        f.write(json.dumps({"root_id": rid, "domain": "3d", "inputs": CT.view3d(rec)}) + "\n")
        P[rid] = os.path.abspath(p)
json.dump(P, open(outr, "w"))
print(len(P))
