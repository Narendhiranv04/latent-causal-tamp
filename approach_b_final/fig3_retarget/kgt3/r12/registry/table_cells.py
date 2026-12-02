#!/usr/bin/env python3
"""R12_TABLE_CELLS.md/.json: manuscript Tables (c) and (g), cell by cell, from R12_RESULTS_REGISTRY.jsonl.gz (user directive 2026-12-02).
Cohorts: K<=3 = TEST_SHORT corrective (241); K=4,5 = BENCH_COMP (99).  SR = verified successes (R11_EXT_12: X = Y = continuous replay = 1) / corrective
denominator; unverified plans are reported, never counted.  Median planning time = per-scene planning wall (s) [Table g: t_incumbent_s];
MP calls = mean online motion-planner calls per scene during planning; physics queries = mean physics/feasibility queries during planning
(goal tests, transitions, collision/sim checks); offline training, data generation and final verification excluded.  Hardware per host below.
    table_cells.py REGISTRY OUTDIR"""
import gzip, json, statistics as S, sys
from pathlib import Path
HW = {"gvlab2": "gvlab2: AMD Threadripper 7960X, RTX 5090", "gvlab": "gvlab: Intel Xeon Gold 5317 (CPU only)", "laptop": "laptop: AMD Ryzen 9 8940HX (CPU only)",
      "blackwell": "Blackwell: Intel Core Ultra 9 285K, RTX PRO 5000 Blackwell"}
HW["server"] = HW["blackwell"]; HW["pop-os"] = HW["laptop"]; HW["cstar"] = HW["gvlab2"]
R = [json.loads(l) for l in gzip.open(sys.argv[1], "rt")]
COH = {"K<=3": "TEST_SHORT", "K=4,5": "BENCH_COMP"}
CELLS = [("c", "Ours GA-MCTS-ADAPT", "LEGOLAS:GA-MCTS-ADAPT", None, ("K<=3", "K=4,5"), None),
         ("c", "E-M4M (cap 12)", "E-M4M", None, ("K<=3", "K=4,5"), None), ("c", "MO-SeGMan (cap 12)", "MO-SeGMan", None, ("K<=3", "K=4,5"), None),
         ("c", "MS-MCTS (cap 12)", "MS-MCTS", None, ("K<=3", "K=4,5"), None), ("c", "REAP original 12h", "REAP", "orig_12h", ("K<=3", "K=4,5"), None),
         ("c", "DISCO Arm A s0", "DISCO R12 A", "R12_A_s0", ("K<=3", "K=4,5"), None),
         ("c", "DISCO Arm A s1 (extra seed)", "DISCO R12 A", "R12_A_s1", ("K<=3", "K=4,5"), None),
         ("c", "DISCO Arm A s2 (extra seed)", "DISCO R12 A", "R12_A_s2", ("K<=3", "K=4,5"), None),
         ("c", "NOR r12final A s0", "NOR r12final A", "r12final/A_s0", ("K<=3", "K=4,5"), None),
         ("c", "Train K<=5: REAP Arm B c03500", "REAP armB c03500", None, ("K=4,5",), None),
         ("c", "Train K<=5: DISCO Arm B s0", "DISCO R12 B", "R12_B_s0", ("K=4,5",), None),
         ("c", "Train K<=5: NOR r12final B s0", "NOR r12final B", "r12final/B_s0", ("K=4,5",), None)]
CELLS += [("c", f"NOR r12final A s{sd} (extra seed)", "NOR r12final A", f"r12final/A_s{sd}", ("K<=3", "K=4,5"), None) for sd in (1, 2)]
CELLS += [("c", f"Train K<=5: NOR r12final B s{sd} (extra seed)", "NOR r12final B", f"r12final/B_s{sd}", ("K=4,5",), None) for sd in (1, 2)]
CELLS += [("c", f"Train K<=5: DISCO Arm B s{sd} (extra seed)", "DISCO R12 B", f"R12_B_s{sd}", ("K=4,5",), None) for sd in (1, 2)]
CELLS += [("g", f"OvA {a} s{sd}", f"MCTS:{a[0]}@final", None, ("K<=3", "K=4,5"), sd) for a in ("A (ordered singleton)", "B (assignment)") for sd in (0, 1, 2)]
med = lambda v: round(S.median(v), 2) if v else None
mean = lambda v: round(sum(v) / len(v), 2) if v else None
out = []
for tab, label, meth, ck, ks, sd in CELLS:
    for kk in ks:
        c = COH[kk]
        rs = {r["root_id"]: r for r in R if r["method"] == meth and r["cohort"] == c and r["status"] in ("VALID", "REUSED_TIMING_BLACKWELL")
              and r.get("point") in (None, "final") and (ck is None or r["ckpt"] == ck) and (sd is None or r.get("seed") == sd)}
        cor = [r for r in rs.values() if r["corrective"]]
        n_exp = 241 if c == "TEST_SHORT" else 99
        succ = sum(r["outcome"] == "success" for r in cor); unv = sum(r["outcome"] == "unverified" for r in cor)
        tkey = "t_incumbent_s" if tab == "g" else "wall_s"
        walls = [r[tkey] for r in cor if r.get(tkey) is not None]
        lat = [r["plan_wall_s"] for r in cor if r.get("plan_wall_s") is not None]  # (g): total planning latency, separate from time-to-plan
        mp = [r["mp_calls"] for r in cor if r.get("mp_calls") is not None]; pq = [r["phys_queries"] for r in cor if r.get("phys_queries") is not None]
        hosts = sorted({r.get("plan_host") or "?" for r in cor}); vh = sorted({r.get("verify_host") or "-" for r in cor if r["outcome"] not in ("no_repair", "noop")})
        st = "PENDING (no rows)" if not cor else ("DONE" if len(cor) == n_exp and unv == 0 else f"PARTIAL ({len(cor)}/{n_exp} planned, {unv} unverified)")
        out.append(dict(table=tab, column=label, cohort=f"{kk} {c}", status=st, successes=succ, unverified=unv, denominator=n_exp, SR=round(100 * succ / n_exp, 1) if cor else None,
                        median_planning_s=med(walls), n_with_time=len(walls), median_total_latency_s=med(lat), mean_mp_calls=mean(mp), n_with_mp=len(mp), mean_phys_queries=mean(pq), n_with_pq=len(pq),
                        plan_hosts=hosts, hardware=[HW.get(h, h) for h in hosts if h != "?"], verify_hosts=vh,
                        source=sorted({r.get("src", "") for r in cor}), time_field=tkey))
o = Path(sys.argv[2]); json.dump(out, open(o / "R12_TABLE_CELLS.json", "w"), indent=1)
L = ["# R12 table cells (c) and (g) — draft, regenerated from the registry (table_cells.py)", "", __doc__.split("\n", 1)[1].split("    table_cells.py")[0].strip(), "",
     "Verification: every method's returned plan is checked by the same unchanged R11_EXT_12 evaluator (phys_ext.py: X_CHUNKED execution with the plan's own chunk bounds — [L] for all baselines, the planner's partition for LEGOLAS/OvA — final connector, endpoint Y, continuous replay), same monotone pick-and-place contract (<=12 relocations, each object moved at most once, to an originally empty cell, target protected), on parity-checked hosts (20/20 label parity on gvlab, Blackwell, laptop vs gvlab2).", "",
     "| Tab | Column | Cohort | Status | Succ/Den (unverified) | SR % | Med. time s | Mean MP calls | Mean phys. queries | Plan host(s) | Source |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for c in out:
    L.append(f"| {c['table']} | {c['column']} | {c['cohort']} | {c['status']} | {c['successes']}/{c['denominator']} ({c['unverified']}) | {c['SR']} | {c['median_planning_s']} (n={c['n_with_time']}) | {c['mean_mp_calls']} (n={c['n_with_mp']}) | {c['mean_phys_queries']} (n={c['n_with_pq']}) | {', '.join(c['plan_hosts'])} | {', '.join(c['source'])} |")
L += ["", "Hardware: " + "; ".join(HW.values()), "", "Notes: '?' host = planning job record not yet relayed. n=0 in a time/calls column = not yet recoverable from the logs for that cell (stated per cell). LEGOLAS/OvA MP calls and physics queries are 0 by construction (no simulator or motion planner during planning). Ours (R11) timing host = Blackwell."]
(o / "R12_TABLE_CELLS.md").write_text("\n".join(L) + "\n"); print("\n".join(L[-len(out) - 4:-4]))
