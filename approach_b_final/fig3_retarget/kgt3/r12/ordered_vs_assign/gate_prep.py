#!/usr/bin/env python3
"""EVALUATOR-SIDE gate root selection (DEV / VAL only; never a benchmark roster).  Reads the R11 private maps of the existing VAL_STOP_DEV
(stage1) and DEV_EXPOSED (dev) roots, keeps 3 roots per reference length K = 1..5 (deterministic sha order) and writes:
  OUT/PUBLIC_gate.jsonl   public rows only (planner input)
  OUT/PRIVATE_gate.json   {root_id: {path, goal, K, witness_order}}  (evaluator / positive controls only)
  OUT/jobs_witness.json   positive-control physical jobs: the existing verified witness order under BOTH reset contracts
                          (chained single chunk where m <= 3 or the witness's own chained execution, and q_ref after every relocation)
    python gate_prep.py R11_DIR OUT_DIR"""
import hashlib, json, sys
from pathlib import Path

R, O = Path(sys.argv[1]), Path(sys.argv[2])
O.mkdir(parents=True, exist_ok=True)
pub = {}
for f in ("PUBLIC_stage1_val.jsonl", "PUBLIC_dev.jsonl"):
    for l in open(R / "inputs" / f):
        r = json.loads(l); pub[r["root_id"]] = r
priv = {**json.loads((R / "eval_inputs/PRIVATE_stage1.json").read_text()), **json.loads((R / "eval_inputs/PRIVATE_pilot.json").read_text())}
cand = {}
for rid, pv in priv.items():
    if rid not in pub or not Path(pv["path"]).exists():
        continue
    d = json.loads(Path(pv["path"]).read_text())
    w = None
    if d.get("k45") and d["k45"].get("witness"):
        w = d["k45"]["witness"]["order"]
    elif d.get("verified_K") not in (None, "0", 0):
        mins = [b for b in d.get("labels", {}).get("B", []) if b.get("role") == "minimal" and b.get("reason") == "executed"]
        if mins:
            w = [[s["object"], s["dest"]] for s in mins[0]["steps"] if s["object"] != "t0"]
    if not w or not 1 <= len(w) <= 5:
        continue
    cand.setdefault(len(w), []).append((hashlib.sha256(f"R12OVA-GATE|{rid}".encode()).hexdigest(), rid, w, pv))
keep = {}
for K in range(1, 6):
    for _, rid, w, pv in sorted(cand.get(K, []))[:3]:
        keep[rid] = {"path": pv["path"], "goal": pv["goal"], "K": K, "witness_order": w, "track": pv.get("track")}
with open(O / "PUBLIC_gate.jsonl", "w") as f:
    for rid in sorted(keep):
        f.write(json.dumps(pub[rid]) + "\n")
(O / "PRIVATE_gate.json").write_text(json.dumps(keep, indent=1))
jobs = []
for rid, v in sorted(keep.items()):
    m = len(v["witness_order"])
    for tag, b in (("CHAINED", [m] if m <= 3 else None), ("SINGLETON", list(range(1, m + 1)))):
        if b is None:
            continue
        jobs.append({"key": f"R12OVA-PC|{tag}|{rid}", "root_id": rid, "arm": f"WITNESS_{tag}", "path": v["path"], "kind": "X_CHUNKED",
                     "order": v["witness_order"], "bounds": b, "y": {"target": "t0", "goal": v["goal"]}})
(O / "jobs_witness.json").write_text(json.dumps(jobs, indent=1))
print(json.dumps({"by_K": {K: len(cand.get(K, [])) for K in range(1, 6)}, "kept": len(keep), "jobs": len(jobs)}))
