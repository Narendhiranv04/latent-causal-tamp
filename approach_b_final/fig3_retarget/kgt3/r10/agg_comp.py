#!/usr/bin/env python3
"""R10.10 composition aggregation over all BENCH_COMP_3D runs (r6 analyze per_root) -> registry cells + predeclared paired families (sign test,
template-family cluster bootstrap, Holm).   python3 agg_comp.py COMP_DIR OUT.json"""
import collections, json, math, statistics, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agg_short import sign_p, holm, boot_diff

FAM = {"native": [("REC-ORDERED", "H3"), ("GA", "H3"), ("GA", "REC-ORDERED"), ("GA", "FLAT-INSERT"), ("REC-ORDERED", "FLAT-INSERT"), ("H3", "B0")],
       "long_supervision": [("main:REC-ORDERED", "g0:REC-ORDERED"), ("main:GA", "g0:GA")],
       "y_only": [("main:GA", "yonly:GA-YPURE"), ("main:GA", "yonly:GA-YONLY")],
       "task_conditioning": [("main:H3", "notask:H3"), ("main:REC-ORDERED", "notask:REC-ORDERED"), ("main:GA", "notask:GA")],
       "cr_proposals": [("main:REC-ORDERED", "cr:REC-ORDERED"), ("main:GA", "cr:GA")]}


def main(comp, out):
    comp = Path(comp)
    priv = {json.loads(l)["root_id"]: json.loads(l) for l in open(comp / "PRIVATE_bench_comp_3d.jsonl")}
    per, cells = {}, []
    for run in ("main", "g0", "yonly", "notask", "cr"):
        R = json.loads((comp / run / "R6_r10comp.json").read_text())
        for rid, arms in R["per_root"].items():
            for a, v in arms.items():
                per.setdefault(f"{run}:{a}", {})[rid] = v
        for a, s in R["summary"].items():
            pw = [x["plan_wall_s"] for x in (R["per_root"][r][a] for r in R["per_root"]) if x.get("plan_wall_s") is not None]
            L = collections.Counter(str(R["per_root"][r][a]["L_pred"]) for r in R["per_root"] if R["per_root"][r][a]["succ"])
            Lr = {k: [sum(1 for r in R["per_root"] if priv[r]["L_ref"] == k and R["per_root"][r][a]["succ"]), sum(1 for r in R["per_root"] if priv[r]["L_ref"] == k)] for k in (4, 5)}
            q = lambda p: sorted(pw)[min(len(pw) - 1, int(math.ceil(p * len(pw)) - 1))] if pw else None  # noqa: E731
            cells.append({"run": run, "arm": a, "n": s["n"], "succ": s["succ"], "succ_long_4_5": s["succ_long"], "succ_shorter_than_ref": s["succ_shorter_than_ref"],
                          "by_L_ref": Lr, "executed_len_success": dict(L), "plan_s": {"mean": round(statistics.mean(pw), 2) if pw else None, "median": q(.5), "p90": q(.9)},
                          "budget_stops": sum(1 for r in R["per_root"] if R["per_root"][r][a].get("budget_stop")), "x1": s.get("x1"), "y1": s.get("y1"),
                          "results_file": str(comp / run / "R6_r10comp.json")})
    stats = {}
    for fam, pairs in FAM.items():
        rows = []
        for a, b in pairs:
            ka = a if ":" in a else f"main:{a}"; kb = b if ":" in b else f"main:{b}"
            ids = sorted(per[ka])
            pr = [(float(per[kb][i]["succ"]), float(per[ka][i]["succ"])) for i in ids]
            w = sum(1 for x, y in pr if y > x); l = sum(1 for x, y in pr if y < x)
            cl = collections.defaultdict(list)
            for i, p in zip(ids, pr):
                cl[priv[i].get("template_id") or priv[i].get("parent_family_id") or i].append(p)
            rows.append({"a": ka, "b": kb, "a_succ": int(sum(y for _, y in pr)), "b_succ": int(sum(x for x, _ in pr)), "a_wins": w, "b_wins": l,
                         "delta_pp_a_minus_b": round(100 * (sum(y for _, y in pr) - sum(x for x, _ in pr)) / len(pr), 2), "ci95": boot_diff(list(cl.items())), "p_sign": sign_p(w, l)})
        for r, p in zip(rows, holm([r["p_sign"] for r in rows])):
            r["p_holm"] = p
        stats[fam] = rows
    Path(out).write_text(json.dumps({"cells": cells, "paired": stats}, indent=1))
    for c in cells:
        print(f"{c['run']:7} {c['arm']:12} {c['succ']:3}/99 long {c['succ_long_4_5']:3} Lref4 {c['by_L_ref'][4]} Lref5 {c['by_L_ref'][5]} plan med {c['plan_s']['median']} p90 {c['plan_s']['p90']} stops {c['budget_stops']}")
    for f, rows in stats.items():
        for r in rows:
            print(f"{f:18} {r['a']:22} vs {r['b']:22} {r['a_succ']}-{r['b_succ']} wins {r['a_wins']}-{r['b_wins']} d {r['delta_pp_a_minus_b']} {r['ci95']} pH {r['p_holm']:.3g}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
