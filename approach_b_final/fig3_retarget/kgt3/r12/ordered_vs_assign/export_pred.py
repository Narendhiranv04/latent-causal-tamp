#!/usr/bin/env python3
"""Export SEALED ordered-vs-assignment checkpoint incumbents to the inventory stream's verification inbox (pred_extra/).
    python export_pred.py RUN_DIR PUBLIC.jsonl INBOX     (RUN_DIR = runs/<cohort>_s<seed>, already sealed by `ova.py seal`)
One directory per (arm, seed, checkpoint): INBOX/ova_<A|B>_s<seed>_<point>/<cohort>.jsonl, one line per root:
  {"root_id", "decision", "moves": [{"object_id", "destination_cell"}], "bounds", "partition", "arm", "seed", "point", "cohort"}
REQUIRED verification contract: X_CHUNKED with `bounds` (= cumulative partition; Variant A: q_ref after EVERY relocation, [1, 2, .., m]),
not a single chunk [m]; the job key must include the bounds (r11 pilot key R11P|root|seq|bounds).  A verifier that ignores `bounds`
must not consume these files (directive section 15: never reuse a label for a different reset partition)."""
import hashlib, json, sys
from pathlib import Path

run, pub, inbox = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
for p in ("PLANS.jsonl", "CHECKPOINTS.jsonl"):
    assert hashlib.sha256((run / p).read_bytes()).hexdigest() == (run / (p + ".SEAL")).read_text().strip(), f"{p} not sealed"
ids = {json.loads(l)["root_id"]: json.loads(l)["inputs"]["ids"] for l in open(pub)}
cohort, seed = run.name.rsplit("_s", 1)
out = {}
for l in open(run / "CHECKPOINTS.jsonl"):
    c = json.loads(l)
    for p in c["points"]:
        rep = p["decision"] == "REPAIR" and p["seq"]
        b = [sum(p["partition"][:i + 1]) for i in range(len(p["partition"]))] if rep else None
        out.setdefault((c["arm"][0], p["point"]), []).append({
            "root_id": c["root_id"], "decision": p["decision"], "arm": c["arm"], "seed": int(seed), "point": p["point"], "cohort": cohort,
            "moves": [{"object_id": ids[c["root_id"]][o], "destination_cell": int(d)} for o, d in p["seq"]] if rep else [],
            "bounds": b, "partition": p["partition"] if rep else None})
for (a, pt), rows in out.items():
    d = inbox / f"ova_{a}_s{seed}_{pt}"
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f".{cohort}.tmp"
    tmp.write_text("".join(json.dumps(r) + "\n" for r in rows)); tmp.replace(d / f"{cohort}.jsonl")
print(len(out), "files", sum(len(v) for v in out.values()), "rows")
