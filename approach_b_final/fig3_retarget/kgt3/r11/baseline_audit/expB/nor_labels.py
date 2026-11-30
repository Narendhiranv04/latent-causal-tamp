#!/usr/bin/env python3
"""Exp B NOR-Grid labels for new TRAIN roots: public view (contracts.view3d) + collision-ignorant reference paths (NOR homotopy via the
analytical layer's RealPhys.ref_paths: n_ref 6 / n_try 12, identical to the NOR labeller settings) + the root's verified witness
(k45 witness order, or labels.B minimal sequence).  Run from <wt>/analytical-baselines.   nor_labels.py ROOTS_DIR OUT.jsonl"""
import glob, json, os, sys
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "approach_b_final"))
from baselines.analytical import envs
from baselines.analytical.phys import RealPhys
import contracts as CT
src, out = sys.argv[1:3]
done = {json.loads(l)["root_id"] for l in open(out)} if os.path.exists(out) else set()
E = envs.make_env("3d", os.path.join(os.path.dirname(os.path.abspath(out)), "nor_wit"))
with open(out, "a") as f:
    for p in sorted(glob.glob(os.path.join(src, "*.json"))):
        rec = json.load(open(p)); rid = rec["ids"]["root_id"]
        if rid in done:
            continue
        inp = CT.view3d(rec); row = {"root_id": rid, "domain": "3d", "inputs": inp}
        w = ((rec.get("k45") or {}).get("witness") or {}).get("order")
        if not w:
            w = next((b["sequence"] for b in (rec.get("labels") or {}).get("B", []) if b.get("role") == "minimal"), None)
        ids = inp["ids"]
        wit = [[ids.index(o), int(c[0]) * 6 + int(c[1])] for o, c in w] if w else None
        envs.load_root(E, row, p)
        ph = RealPhys(E, row, n_ref=6, n_ref_try=12, ref_cap_s=120.0)
        P = ph.ref_paths()
        f.write(json.dumps({"root_id": rid, "inputs": inp, "witness": wit, "src": p,
                            "paths": [{"status": "VERIFIED", "sweep": sorted(x["sweep"]), "blockers": [ids[i] for i in sorted(x["hits"])]} for x in P]}) + "\n")
        f.flush(); print(rid, len(P), len(wit or []), flush=True)
