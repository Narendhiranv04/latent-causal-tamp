#!/usr/bin/env python3
"""Export SEALED ordered-vs-assignment checkpoint incumbents to the inventory stream's verification inbox (pred_extra/).
    python export_pred.py RUN_DIR PUBLIC.jsonl INBOX     (RUN_DIR = runs/<cohort>_s<seed>, already sealed by `ova.py seal`)
One file per run: INBOX/ova/<cohort>_s<seed>.jsonl, one line per (root, arm, checkpoint):
  {"root_id", "decision", "moves": [{"object_id", "destination_cell"}], "bounds", "method": "A@60s" | "B@final" ..., "seed", "wall_s", "partition", "cohort"}
bounds = cumulative chunk ends (Variant A: [1, 2, .., m], q_ref after every singleton; Variant B: its chunk-partition ends); wall_s = the
checkpoint budget (t points) or the plan's planning wall time (final); t_incumbent_s = first trace time the returned incumbent was published;
@final rows also carry the per-root search / neural / DP counters (nodes, assignments, orders, X/Y unique, forward batches, cache, times)."""
import hashlib, json, sys
from pathlib import Path

run, pub, inbox = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
for p in ("PLANS.jsonl", "CHECKPOINTS.jsonl"):
    assert hashlib.sha256((run / p).read_bytes()).hexdigest() == (run / (p + ".SEAL")).read_text().strip(), f"{p} not sealed"
ids = {json.loads(l)["root_id"]: json.loads(l)["inputs"]["ids"] for l in open(pub)}
cohort, seed = run.name.rsplit("_s", 1)
plans = {(json.loads(l)["root_id"], json.loads(l)["arm"]): json.loads(l)["plan"] for l in open(run / "PLANS.jsonl")}
TR = {}
for f in sorted(run.glob("trace_*.jsonl")):                                # sealed traces (TRACES.SEAL.json); planner-side quantities only
    for l in open(f):
        r = json.loads(l); TR[(r["root_id"], r["arm"])] = r


def t_inc(r, seq, part, tmax):
    """First time the returned incumbent (exact ordered plan + partition) was published in the trace (s from plan start)."""
    for e in r.get("events") or []:
        if e["type"] == "cand" and e["c"] and e["c"]["seq"] == seq and e["c"]["partition"] == part and (tmax is None or e["t"] <= tmax + 1e-9):
            return e["t"]
    return None


def stats(r):
    p, s = r["plan"], r.get("search") or {}
    c, sc = p.get("counters") or {}, s.get("scores") or {}
    return {"plan_wall_s": p.get("wall_s"), "search_wall_s": p.get("search_wall_s"), "budget_stop": p.get("budget_stop"), "exhausted": p.get("exhausted"),
            "search_skipped": p.get("search_skipped"), "nodes": s.get("nodes"), "n_assignments": s.get("n_sets"), "n_orders_evaluated": s.get("n_orders"),
            "n_p11_orders": s.get("n_p11_orders"), "x_unique": c.get("x_unique"), "y_unique": c.get("y_unique"), "forward_batches": c.get("batches"),
            "model_cache_hits": c.get("cache_hits"), "x_requested": sc.get("requested"), "x_cache_hits": sc.get("cache_hits"), "dp_lookups": sc.get("dp_lookups"),
            "guidance_s": s.get("guidance_s"), "neural_eval_s": s.get("neural_eval_s"), "dp_s": s.get("dp_s"), "select_s": (s.get("timing") or {}).get("select"),
            "host": r.get("host"), "cpu_s": (r.get("resources") or {}).get("cpu_s")}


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
                     "partition": p["partition"] if rep else None,
                     "t_incumbent_s": t_inc(TR[(c["root_id"], c["arm"])], p["seq"], p["partition"], None if p["point"] == "final" else float(p["point"][1:])) if rep else None,
                     **(stats(TR[(c["root_id"], c["arm"])]) if p["point"] == "final" else {"plan_wall_s": TR[(c["root_id"], c["arm"])]["plan"].get("wall_s")})})
d = inbox / "ova"
d.mkdir(parents=True, exist_ok=True)
tmp = d / f".{run.name}.tmp"
tmp.write_text("".join(json.dumps(r) + chr(10) for r in rows)); tmp.replace(d / f"{run.name}.jsonl")
print(run.name, len(rows), "rows")
