#!/usr/bin/env python3
"""R13 FINAL diagnosis (read-only): TEST_SHORT 241, batched adaptive S1 (R13 final) vs unbatched adaptive S1 (R11 A3 online), paired by root;
reference noise = R11 A3 online ADAPT vs R11 A3 same-path S1 replay of the budget-only GA-MCTS run (same config, independent run)."""
import contextlib, io, json, sys, collections
from pathlib import Path
FIN = Path(sys.argv[1]); HERE = Path(__file__).resolve().parent
sys.argv = [sys.argv[0], "/tmp/_u"]
with contextlib.redirect_stdout(io.StringIO()):
    import stage2_analysis as SA
RP = SA.RP
for l in open(FIN / "PUBLIC.jsonl"):
    r = json.loads(l); SA.IDS[r["root_id"]] = r["inputs"]["ids"]
TS = json.load(open(HERE / "final/ts241_strat.json"))
R11 = RP.R11
def lab(rid, seq, part):
    if not seq: return 0
    return SA.LAB.get(SA.norm_from_index(rid, seq, [sum(part[:i + 1]) for i in range(len(part))]))
NEW = {x["root_id"]: x for x in (json.loads(l) for l in open(FIN / "stats.jsonl")) if x["arm"] == "GA-MCTS-ADAPT" and x["root_id"] in TS}
OLD = {}
for l in open(R11 / "reports/a3_mixed/online/PLANS.jsonl"):
    r = json.loads(l)
    if r.get("arm") == "GA-MCTS-ADAPT" and r["root_id"] in TS: OLD[r["root_id"]] = r
def summ(p):
    return {"seq": p.get("seq"), "partition": p.get("partition"), "m": len(p.get("seq") or []), "E": p.get("E"), "stop": (p.get("stop") or "")[:40], "wall": p.get("wall_s"), "kind": p.get("kind")}
rows = []
for rid in sorted(TS):
    n, o = NEW.get(rid), OLD.get(rid)
    if not n or not o: rows.append({"root": rid, "missing": [n is None, o is None]}); continue
    op = o.get("plan", o)
    yn = lab(rid, n["seq"], n["partition"]) if n["decision"] == "REPAIR" else 0
    yo = lab(rid, op.get("seq"), op.get("partition")) if op.get("decision") == "REPAIR" else 0
    rows.append({"root": rid, "K": TS[rid], "new_y": yn, "old_y": yo, "same_plan": n["seq"] == op.get("seq") and n["partition"] == op.get("partition"),
                 "new": summ(n), "old": summ(op)})
c = collections.Counter((r.get("old_y"), r.get("new_y")) for r in rows if "missing" not in r)
disc = [r for r in rows if "missing" not in r and r["old_y"] != r["new_y"]]
def cause(r):
    n, o = r["new"], r["old"]
    if r["same_plan"]: return "same plan, label differs/unverified"
    ns, os_ = "ADAPTIVE" in n["stop"], "ADAPTIVE" in o["stop"]
    if n["kind"] == "production_floor" or o["kind"] == "production_floor": return f"floor returned (new {n['kind']}, old {o['kind']})"
    if ns != os_: return f"stop timing: new {'early' if ns else 'no'} stop, old {'early' if os_ else 'no'} stop"
    return "different returned plan (search path / timing)"
# reference: old ADAPT online vs old same-path S1 replay of the old budget-only run
B = [RP.Root(r, SA.NL) for r in json.load(__import__("gzip").open(SA.SCR / "r13/comp99_budget.json.gz", "rt"))]  # comp99 only available compactly
OUT = {"pairs": len([r for r in rows if "missing" not in r]), "missing": [r["root"] for r in rows if "missing" in r],
       "old_success": sum(1 for r in rows if r.get("old_y") == 1), "new_success": sum(1 for r in rows if r.get("new_y") == 1),
       "new_unverified": sum(1 for r in rows if "missing" not in r and r["new_y"] is None), "old_unverified": sum(1 for r in rows if "missing" not in r and r["old_y"] is None),
       "table_old_new": {f"{k[0]}->{k[1]}": v for k, v in c.items()}, "same_plan": sum(1 for r in rows if r.get("same_plan")),
       "discordant": [{**{k: r[k] for k in ("root", "K", "old_y", "new_y", "same_plan")}, "cause": cause(r), "old": r["old"], "new": r["new"]} for r in disc]}
(HERE / "final/DIAG_TEST_SHORT_adapt_batched_vs_unbatched.json").write_text(json.dumps(OUT, indent=1, default=str))
print(json.dumps({k: v for k, v in OUT.items() if k != "discordant"}))
for d in OUT["discordant"]: print(d["root"], d["K"], d["old_y"], "->", d["new_y"], d["cause"], "| old", d["old"]["m"], d["old"]["stop"], d["old"]["kind"], "| new", d["new"]["m"], d["new"]["stop"], d["new"]["kind"])
