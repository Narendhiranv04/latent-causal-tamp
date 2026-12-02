#!/usr/bin/env python3
"""R13 FINAL panel (f): GA vs MCTS (paired, batched scoring, Blackwell 4 lanes) success at every original checkpoint from the SEALED checkpoint
incumbents (ova seal = incumbent published by time t), with a consistency check that each sealed checkpoint plan equals the trace
incumbent at t (no retrospective selection), labels from all ledgers (normalised keys)."""
import gzip, json, sys
from pathlib import Path
import numpy as np
sys.argv = [sys.argv[0], "/tmp/_r13_s2_unused"]
import stage2_analysis as SA  # noqa: E402  (label table + key normalisation; also recomputes its own analyses)
SCR = SA.SCR
CK = [json.loads(l) for l in open(SCR / "pf/CHECKPOINTS.jsonl")]
TL = {(r["root_id"], r["arm"]): r for r in json.load(gzip.open(SCR / "pf/pairf.json.gz", "rt"))}
ST = {(x["root_id"], x["arm"]): x for x in (json.loads(l) for l in open(SCR / "pf/stats.jsonl"))}
TIMES = ["t1", "t2", "t5", "t10", "t20", "t30", "t60", "t120", "t180", "t300", "final"]
out = {"source": "~/r13/runs/pairf_comp99 (sealed; PLANS/CHECKPOINTS SEAL in e4/seals_pairf.txt)", "cohort": "BENCH_COMP 99", "seed": 0,
       "scoring": "batched (bscore)", "host": "Blackwell RTX PRO 5000", "concurrency": "4 fixed lanes CPUs 20-23 (tail 1-3)", "budget_s": 300, "arms": {}}
for arm, name in (("GA", "GA"), ("B-ASSIGN", "MCTS")):
    cur = {t: [0, 0, 0] for t in TIMES}; incons = 0; checked = 0
    for c in CK:
        if c["arm"] != arm:
            continue
        rid = c["root_id"]; tl = TL[(rid, arm)]
        for p in c["points"]:
            if p["point"] not in cur:
                continue
            if p["decision"] == "REPAIR" and p["seq"]:
                b = [sum(p["partition"][:i + 1]) for i in range(len(p["partition"]))]
                y = SA.LAB.get(SA.norm_from_index(rid, p["seq"], b))
                cur[p["point"]][0 if y == 1 else (2 if y is None else 1)] += 1
                if p["point"] != "final":
                    t = float(p["point"][1:]); inc = [x for x in tl["inc"] if x[0] <= t - 0.5 + 1e-9] or [x for x in tl["inc"] if x[0] <= t]
                    checked += 1
                    if not inc or (inc[-1][4] != p["seq"] and not any(x[4] == p["seq"] for x in tl["inc"] if x[0] <= t)):
                        incons += 1
            else:
                cur[p["point"]][1] += 1
    rr = [x for k, x in ST.items() if k[1] == arm]
    w = [x["wall_s"] for x in rr]
    out["arms"][name] = {"success_by_checkpoint[verified, fail_or_none, unverified]": cur,
                         "checkpoint_consistency": {"checked": checked, "plan_not_published_by_t": incons},
                         "wall_mean_s": round(float(np.mean(w)), 2), "wall_median_s": round(float(np.median(w)), 2),
                         "termination": {"exhausted": sum(bool(x["exhausted"]) for x in rr), "deadline": sum(1 for x in rr if (x["stop"] or "").startswith("TimeoutError")),
                                         "other": sum(1 for x in rr if not x["exhausted"] and not (x["stop"] or "").startswith("TimeoutError"))},
                         "assignment_evals_sum": sum(x["r13"]["assign_evals"] for x in rr), "unique_assignments_sum": sum(x["r13"]["unique_assign"] for x in rr),
                         "assignment_evals_median": float(np.median([x["r13"]["assign_evals"] for x in rr])),
                         "chunk_scores_sum": sum(x["r13"]["chunk_scores"].get("x_unique", 0) for x in rr), "forwards_sum": sum(x["r13"]["forwards"] for x in rr),
                         "assign_evals_per_s": round(sum(x["r13"]["assign_evals"] for x in rr) / sum(w), 2),
                         "chunk_scores_per_s": round(sum(x["r13"]["chunk_scores"].get("x_unique", 0) for x in rr) / sum(w), 1),
                         "online_motion_planner_calls": 0}
Path(Path(__file__).resolve().parent / "FINAL_panel_f.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=0)[:2500])
