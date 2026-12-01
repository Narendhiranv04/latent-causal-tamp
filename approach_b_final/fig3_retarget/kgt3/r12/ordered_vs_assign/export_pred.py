#!/usr/bin/env python3
"""Export SEALED ordered-vs-assignment checkpoint incumbents to the inventory stream's verification inbox (pred_extra/).
    python export_pred.py RUN_DIR PUBLIC.jsonl INBOX     (RUN_DIR = runs/<cohort>_s<seed>, already sealed by `ova.py seal`)
One file per run: INBOX/ova/<cohort>_s<seed>.jsonl, one line per (root, arm, checkpoint):
  {"root_id", "decision", "moves": [{"object_id", "destination_cell"}], "bounds", "method": "A@60s" | "B@final" ..., "seed", "wall_s", "partition", "cohort"}
bounds = cumulative chunk ends (Variant A: [1, 2, .., m], q_ref after every singleton; Variant B: its chunk-partition ends); wall_s = the
checkpoint budget (t points) or the plan's planning wall time (final)."""
import hashlib, json, sys
from pathlib import Path

run, pub, inbox = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
for p in ("PLANS.jsonl", "CHECKPOINTS.jsonl"):
    assert hashlib.sha256((run / p).read_bytes()).hexdigest() == (run / (p + ".SEAL")).read_text().strip(), f"{p} not sealed"
ids = {json.loads(l)["root_id"]: json.loads(l)["inputs"]["ids"] for l in open(pub)}
cohort, seed = run.name.rsplit("_s", 1)
plans = {(json.loads(l)["root_id"], json.loads(l)["arm"]): json.loads(l)["plan"] for l in open(run / "PLANS.jsonl")}
rows = []
for l in open(run / "CHECKPOINTS.jsonl"):
    c = json.loads(l)
    for p in c["points"]:
        rep = p["decision"] == "REPAIR" and p["seq"]
        tag = "final" if p["point"] == "final" else p["point"][1:] + "s"
        rows.append({"root_id": c["root_id"], "decision": p["decision"], "method": f"{c['arm'][0]}@{tag}", "seed": int(seed), "cohort": cohort,
                     "wall_s": plans[(c["root_id"], c["arm"])]["wall_s"] if p["point"] == "final" else float(p["point"][1:]),
                     "moves": [{"object_id": ids[c["root_id"]][o], "destination_cell": int(d)} for o, d in p["seq"]] if rep else [],
                     "bounds": [sum(p["partition"][:i + 1]) for i in range(len(p["partition"]))] if rep else None,
                     "partition": p["partition"] if rep else None})
d = inbox / "ova"
d.mkdir(parents=True, exist_ok=True)
tmp = d / f".{run.name}.tmp"
tmp.write_text("".join(json.dumps(r) + chr(10) for r in rows)); tmp.replace(d / f"{run.name}.jsonl")
print(run.name, len(rows), "rows")
