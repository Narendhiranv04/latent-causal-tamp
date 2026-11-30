#!/usr/bin/env python3
"""R12 NOR labels on gvlab2/any host with the 3D teacher env: collision-ignorant reference paths of each root (NOR homotopy via the
analytical layer's RealPhys.ref_paths = homotopy.root_paths3d, n_ref 6 / n_try 12: identical to the TRAIN labeller and to R11 Exp B).
Rows come from a public jsonl (+ raw paths json); for R12 long roots (--extra) the raw record also supplies the verified witness order
and the generator's DECIDED endpoint-Y evidence (initial target query y, witness endpoint y; only if resolution EVALUATED, never assumed).
Output lines: {root_id, inputs, paths, [witness, initial_y, witness_y, src]}.  Resumable.
    labels.py PUBLIC.jsonl RAW_PATHS.json OUT.jsonl [--extra] [--part i/k]     (cwd = <wt>/analytical-baselines, R11_KMAX=12)"""
import hashlib, json, os, sys, time
sys.path.insert(0, os.getcwd())
from baselines.analytical import envs  # noqa: E402
from baselines.analytical.phys import RealPhys  # noqa: E402

pub, rawp, out = sys.argv[1:4]
extra = "--extra" in sys.argv
part = next((sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--part"), None)
rows = [json.loads(l) for l in open(pub)]
if part:
    i, k = map(int, part.split("/"))
    rows = [r for r in rows if int(hashlib.sha256(r["root_id"].encode()).hexdigest(), 16) % k == i]
paths = json.load(open(rawp))
done = {json.loads(l)["root_id"] for l in open(out)} if os.path.exists(out) else set()
E = envs.make_env("3d", os.path.join(os.path.dirname(os.path.abspath(out)), "lab_wit"))
E.backend.boot()


def decided(d):
    return int(d["y"]) if isinstance(d, dict) and d.get("y") in (0, 1) and d.get("resolution", "EVALUATED") == "EVALUATED" else None


with open(out, "a") as f:
    for r in rows:
        rid = r["root_id"]
        if rid in done:
            continue
        row = {"root_id": rid, "domain": "3d", "inputs": r["inputs"]}
        t0 = time.process_time()
        envs.load_root(E, row, paths[rid])
        ph = RealPhys(E, row, n_ref=6, n_ref_try=12, ref_cap_s=120.0)
        P = ph.ref_paths()
        ids = r["inputs"]["ids"]
        rec = {"root_id": rid, "inputs": r["inputs"], "cpu_s": round(time.process_time() - t0, 2),
               "paths": [{"status": "VERIFIED", "sweep": sorted(x["sweep"]), "blockers": [ids[i] for i in sorted(x["hits"])]} for x in P]}
        if extra:
            raw = json.load(open(paths[rid]))                     # evaluator-side provenance read (training labels only, never at inference)
            k45 = raw.get("k45") or {}
            w = (k45.get("witness") or {}).get("order") or raw.get("witness_order")
            if not w:
                w = next((b["sequence"] for b in (raw.get("labels") or {}).get("B", []) if b.get("role") == "minimal"), None)
            rec["witness"] = [[ids.index(o), int(c[0]) * 6 + int(c[1])] for o, c in w] if w else None
            rec["initial_y"] = decided(k45.get("initial"))
            wy = (k45.get("witness") or {}).get("y_witnesses")
            rec["witness_y"] = 1 if (rec["witness"] and wy and str(k45.get("label", "")).startswith("WITNESS_LEN")) else None
            rec["probes"] = []                                   # shorter-repair probes: decided endpoint Y of (K-1)-subsets
            if rec["witness"]:
                for pr in k45.get("shorter_probe") or []:
                    y = decided(pr)
                    if y is None or pr.get("omit") not in ids:
                        continue
                    om = ids.index(pr["omit"])
                    rec["probes"].append([sorted([m for m in rec["witness"] if m[0] != om]), y])
            rec["src"] = paths[rid]
        f.write(json.dumps(rec) + "\n"); f.flush()
        print(time.strftime("%H:%M:%S"), rid, len(P), rec["cpu_s"], flush=True)
