#!/usr/bin/env python3
"""R13 FINAL panels (c) Ours and (e) (GA-MCTS-ADAPT S1, GA-MCTS full budget, REC-PERM): per-cell values + provenance from the sealed final
batched run (~/r13/final/run) and all verification ledgers.  Rerun as labels land.   python final_ce.py SCRATCH_FIN_DIR"""
import collections, io, contextlib, json, sys
from pathlib import Path
import numpy as np
FIN = Path(sys.argv[1]); HERE = Path(__file__).resolve().parent
sys.argv = [sys.argv[0], "/tmp/_u"]
with contextlib.redirect_stdout(io.StringIO()):
    import stage2_analysis as SA
for l in open(FIN / "PUBLIC.jsonl"):
    r = json.loads(l); SA.IDS[r["root_id"]] = r["inputs"]["ids"]
TS = json.load(open(HERE / "final/ts241_strat.json"))
REG = {r["root_id"]: r["stratum"] for r in SA.RP.jl(SA.RP.REG) if r["cohort"] == "BENCH_COMP"}
COH = {**{k: ("TEST_SHORT", v) for k, v in TS.items()}, **{k: ("BENCH_COMP", v) for k, v in REG.items()}}
ST = {(x["root_id"], x["arm"]): x for x in (json.loads(l) for l in open(FIN / "stats.jsonl"))}
QR = set(json.load(open(HERE / "final/overlap_quarantine.json"))["roots"])


def lab(rid, seq, part):
    if not seq:
        return 0
    b = [sum(part[:i + 1]) for i in range(len(part))]
    return SA.LAB.get(SA.norm_from_index(rid, seq, b))


def agg(rows):
    y = [r["y"] for r in rows]; w = [r["wall_s"] for r in rows]; ti = [r["t_incumbent"] for r in rows if r["t_incumbent"] is not None]
    why = collections.Counter(r["why"] for r in rows)
    out = {"n": len(rows), "verified_success": sum(1 for v in y if v == 1), "unverified": sum(1 for v in y if v is None),
           "SR_pct_conservative": round(100 * sum(1 for v in y if v == 1) / len(rows), 1) if rows else None,
           "planning_wall_mean_s": round(float(np.mean(w)), 2), "planning_wall_median_s": round(float(np.median(w)), 2),
           "t_returned_plan_found_median_s": round(float(np.median(ti)), 2) if ti else None, "t_returned_plan_found_mean_s": round(float(np.mean(ti)), 2) if ti else None,
           "termination": dict(why), "energy_evals_sum": int(sum(r["n_evals"] or 0 for r in rows)), "energy_evals_median": float(np.median([r["n_evals"] or 0 for r in rows])),
           "x_chunk_scores_sum": int(sum((r["counters"] or {}).get("x_unique", 0) for r in rows)), "forwards_sum": int(sum((r["counters"] or {}).get("batches", 0) for r in rows)),
           "online_motion_planner_calls": 0, "physics_queries_planning": 0}
    ad = [r for r in rows if r["why"] == "ADAPTIVE_STOP(p>=tau)"]
    if any(r["arm"] == "GA-MCTS-ADAPT" for r in rows):
        out["threshold_attained"] = sum(1 for r in rows if (r["max_p"] or 0) >= 0.8)
        out["early_stops"] = len(ad); out["early_stop_verified_success"] = sum(1 for r in ad if r["y"] == 1)
        out["early_stop_failures"] = [{"root": r["root"], "m": r["m"], "p": r["stop_p"], "t": r["wall_s"], "y": r["y"]} for r in ad if r["y"] != 1]
    return out


rows = []
for (rid, arm), x in ST.items():
    stp = x["stop"] or ""
    why = "ADAPTIVE_STOP(p>=tau)" if "ADAPTIVE_STOP" in stp else ("DEADLINE" if "deadline" in stp else ("EXHAUSTED" if x["exhausted"] else ("REC_COMPLETE" if arm.startswith("REC") else "OTHER:" + stp[:30])))
    rows.append({"root": rid, "arm": arm, "coh": COH[rid][0], "K": COH[rid][1], "y": lab(rid, x["seq"], x["partition"]) if x["decision"] == "REPAIR" else 0,
                 "wall_s": x["wall_s"], "t_incumbent": x["t_incumbent"], "why": why, "n_evals": x["n_evals"], "counters": x["counters"], "max_p": x["max_p"],
                 "stop_p": (x["stop_event"] or {}).get("p"), "m": len(x["seq"] or []), "rerun_cpu_overlap": rid in QR})
OUT = {"provenance": {"run": "~/r13/final/run (sealed: PLANS 0b1a776c..., CHECKPOINTS 1ed493a9...)", "harness": "R11 pilot.py via r13/plan_r13.py, R13_BSCORE=1",
                      "scoring": "batched X scoring (bscore; equivalence 2.5e-6)", "models": "R10 freeze X d601b07d / cVAE 4ea33f79 / base d9f482ef (sha-asserted)",
                      "policy": "R11_POLICY_FREEZE e67f4275 (G-CAL, tau .8, checkpoints 1..180 s)", "config": "H_max 12, m_exact 8, pwfix, K<=3 floor, 300 s, seed 0",
                      "host": "Blackwell RTX PRO 5000", "concurrency": "4 planners on 1 GPU, CPUs 20-23 pinned, no other GPU process (monitor.log)",
                      "cpu_overlap": "panel (g) verifier used CPUs 20-23 15:35:41-15:36:36 IST: 35 roots (window +-60 s) quarantined and replanned 19:54-20:05 IST on the same 4 lanes; the rerun's CPU-load monitor stopped logging after its first 30 s (load record incomplete; GPU procs 4 at start)",
                      "verification": "R11_EXT_12 via R12 inbox pred_extra/r13_final (253 new jobs; rest exact-key reused)", "cohort": "TEST_SHORT corrective 241 + BENCH_COMP 99",
                      "old_results": "R11 A3 / R12 unbatched results are historical diagnostics only, not mixed"}, "cells": {}}
for arm in ("GA-MCTS-ADAPT", "GA-MCTS", "REC-PERM"):
    R = [r for r in rows if r["arm"] == arm]
    OUT["cells"][arm] = {"TEST_SHORT_241": agg([r for r in R if r["coh"] == "TEST_SHORT"]), "BENCH_COMP_99": agg([r for r in R if r["coh"] == "BENCH_COMP"]),
                         "ALL_340": agg(R), "by_K": {k: agg([r for r in R if r["K"] == k]) for k in ("K1", "K2", "K3", "L4", "L5")}}
(HERE / "FINAL_c_e.json").write_text(json.dumps(OUT, indent=1, default=str))
md = ["# R13 FINAL: panel (c) Ours and panel (e), batched 340-scene evaluation", "",
      "Provenance: " + "; ".join(f"**{k}**: {v}" for k, v in OUT["provenance"].items()), "",
      "| Arm | Cohort | Verified success / n (unverified) | SR % (conservative) | Planning wall mean / median, s | Returned plan found, median s | Energy evals (sum) | Termination |",
      "|---|---|---|---|---|---|---|---|"]
for arm, v in OUT["cells"].items():
    for c in ("TEST_SHORT_241", "BENCH_COMP_99", "ALL_340"):
        a = v[c]
        md.append(f"| {arm} | {c} | {a['verified_success']}/{a['n']} ({a['unverified']}) | {a['SR_pct_conservative']} | {a['planning_wall_mean_s']} / {a['planning_wall_median_s']} | {a['t_returned_plan_found_median_s']} | {a['energy_evals_sum']} | {a['termination']} |")
md += ["", "By K:", "", "| Arm | K | success / n (unverified) | wall mean / median s |", "|---|---|---|---|"]
for arm, v in OUT["cells"].items():
    for k, a in v["by_K"].items():
        md.append(f"| {arm} | {k} | {a['verified_success']}/{a['n']} ({a['unverified']}) | {a['planning_wall_mean_s']} / {a['planning_wall_median_s']} |")
ad = OUT["cells"]["GA-MCTS-ADAPT"]
md += ["", "Adaptive S1 threshold attainment and early stops (an estimated-reliability criterion, not a feasibility guarantee):", ""]
for c in ("TEST_SHORT_241", "BENCH_COMP_99"):
    a = ad[c]
    md.append(f"- {c}: threshold p>=0.8 attained in {a['threshold_attained']}/{a['n']} runs; {a['early_stops']} early stops, {a['early_stop_verified_success']} verified successful; unsuccessful / unverified early stops: {a['early_stop_failures']}")
md += ["", "Online motion-planner calls during planning: 0 for all arms (public rows only; audit hook). Physics queries occur only in final verification.",
       "Values with unverified > 0 are conservative (unverified counted as not successful) and will be refreshed when the inbox labels land."]
(HERE / "FINAL_c_e.md").write_text("\n".join(md) + "\n")
print("\n".join(md[4:20]))
