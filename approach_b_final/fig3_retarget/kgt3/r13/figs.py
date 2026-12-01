#!/usr/bin/env python3
"""R13 stage-1 figures + Phase C summary JSON (reads phaseA_replay.json and phaseC_data/*; no model call).
    python figs.py PHASEA_JSON OUTDIR"""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
A = json.load(open(sys.argv[1])); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
DIAG = json.load(open("/home/naren/kgt3_runs/r12/adapt_diag/ADAPT_295S_SUMMARY.json"))
PC = HERE / "phaseC_data"


def jl(p):
    return [json.loads(l) for l in open(p) if l.strip()]


# ------------------------------------------------------------------ Phase C summary
def need_stats(recs):
    w = sum((r["scores"] or {}).get("wall_s", 0) for r in recs); x = sum((r["scores"] or {}).get("x_unique", 0) for r in recs)
    s = sum((r["scores"] or {}).get("scenes", 0) for r in recs)
    return {"n_runs": len(recs), "need_wall_s": round(w, 2), "x_unique": x, "scenes": s, "ms_per_readout": round(1000 * w / x, 3), "ms_per_scene": round(1000 * w / s, 2),
            "readouts_per_scene": round(x / s, 2)}


C = {}
g2 = [r for r in jl(PC / "gvlab2_5090_isolated_gate_cap_two.jsonl") if r["arm"] == "B-ASSIGN" and (r.get("search") or {}).get("scores")]
C["gvlab2_RTX5090_isolated_1proc"] = {**need_stats([r["search"] for r in g2]), "plan_wall_s": [r["plan"]["wall_s"] for r in g2], "root": [r["root_id"] for r in g2],
                                      "source": "R12 ova gate_g2/cap_two.jsonl (readout-capped production GA-MCTS, 1 process)"}
bw = [r for r in jl(PC / "blackwell_gate_cap.jsonl") if r["arm"] == "B-ASSIGN" and (r.get("search") or {}).get("scores")]
C["blackwell_gate_cap_unknown_load"] = {**need_stats([r["search"] for r in bw]), "plan_wall_s": [r["plan"]["wall_s"] for r in bw], "root": [r["root_id"] for r in bw],
                                        "source": "R12 ova gate/cap (same capped work; Blackwell shared with REAP training at the time, concurrency not logged)"}
ov = jl(PC / "blackwell_r12ova_B_comp99_s0_conc20_stats.jsonl")
C["blackwell_RTXPRO5000_20proc"] = {**need_stats(ov), "source": "R12 ova B-ASSIGN comp99 seed 0 (production GA-MCTS, H12, no floor), lanes.txt conc=20, GPU util ~98 %"}
p6 = DIAG["p6_cache"]
C["blackwell_RTXPRO5000_10proc"] = {"ms_per_readout": p6["ms_per_unique_readout"], "ms_per_scene": p6["ms_per_scene_batch"], "readouts_per_scene": p6["readouts_per_scene_batch"],
                                    "source": "R11 A3 GA-MCTS-ADAPT comp99 (R12 diagnostic section 6)"}
C["blackwell_4proc_R9models"] = {"ms_per_readout": DIAG["p6_rerun_s0"]["ms_per_unique_readout"], "source": "R11 mcts_rerun s0 (R9 models, H5) - different models, indicative only"}
lap = jl(PC / "laptop_cpu_conc_plan.jsonl")
for n in (1, 2, 4):
    R = [r for r in lap if r["conc"] == n]
    nd = sum(r["split_s"]["need"] for r in R); x = sum(r["x_unique_need"] for r in R); sc = sum(r["scenes"] for r in R)
    sp = {k: round(sum(r["split_s"][k] for r in R) / sum(r["wall_s"] for r in R), 4) for k in ("rebase", "make_view", "collate", "forward", "need")}
    C[f"laptop_CPU_1thread_{n}proc"] = {"n_runs": len(R), "ms_per_readout": round(1000 * nd / x, 3), "ms_per_scene": round(1000 * nd / sc, 2), "readouts_per_scene": round(x / sc, 2),
                                         "share_of_wall": sp, "source": "R13 bench.py plan, 4 DEV gate roots, xcap 3000, taskset 1 core / process, BENCH_DEV=cpu"}
eq = [r for r in lap if r["conc"] == 1 and r["root_id"] == "3ds66-k45-b2c2-148"][0]
g148 = [r for r in g2 if r["root_id"] == "3ds66-k45-b2c2-148"][0]
C["equivalence_cpu_vs_gpu_root148"] = {"cpu_E": eq["E"], "gpu_E": g148["plan"]["E"], "abs_dE": abs(eq["E"] - g148["plan"]["E"]), "same_seq": eq["seq"] == g148["plan"]["seq"],
                                       "cpu_counters": eq["counters"], "gpu_counters": g148["plan"]["counters"], "n_evals": [eq["n_evals"], (g148["search"] or {}).get("n_evals")]}
bt = [r["batch"] for r in jl(PC / "laptop_cpu_batch.jsonl") if "batch" in r]
C["laptop_CPU_cross_scene_batching"] = bt[-1] if bt else None
for k, v in C.items():
    if "ms_per_readout" in v:
        n = int(k.split("_")[-1].replace("proc", "")) if k.endswith("proc") and k.split("_")[-1][:-4].isdigit() else None
        if n:
            v["aggregate_readouts_per_ms"] = round(n / v["ms_per_readout"], 2)
(OUT / "phaseC_profile.json").write_text(json.dumps(C, indent=1))

# ------------------------------------------------------------------ Fig 1: Pareto
fig, ax = plt.subplots(1, 2, figsize=(14, 5.4))
cols = {"S2": "#9ecae1", "S3": "#fdae6b", "S4": "#a1d99b"}
for fam, cc in cols.items():
    pts = np.array([[w, s] for w, s, f in A["dev_cloud"][fam]]); fe = np.array([f for _, _, f in A["dev_cloud"][fam]])
    ax[0].scatter(pts[~fe, 0], pts[~fe, 1], s=6, color=cc, alpha=.35)
    ax[0].scatter(pts[fe, 0], pts[fe, 1], s=10, color=cc, alpha=.9, label=f"{fam} grid (feasible: dark)", edgecolor="k", linewidth=.2)
mk = {"S0 fixed budget 295 s": ("k", "s"), "S0@180": ("#555", "s"), "S0@120": ("#777", "s"), "S0@60": ("#999", "s"), "S0@30": ("#bbb", "s"),
      "S1 tau .8 checkpoint grid (as deployed)": ("#d62728", "o"), "S1d tau .8 dense": ("#ff9896", "o"), "S2 horizon-aware (tau<=3 fixed)": ("#1f77b4", "D"),
      "S3 S1d + convergence": ("#ff7f0e", "D"), "S4 S2 + convergence": ("#2ca02c", "D"), "R* candidate (S3 form, eval-count patience)": ("#9467bd", "*")}
for k, (cc, m) in mk.items():
    d = A["dev_results"].get(k)
    if d:
        ax[0].scatter(d["wall_mean"], d["succ_pes"], color=cc, marker=m, s=90 if m == "*" else 45, label=k, zorder=5, edgecolor="k", linewidth=.4)
    c = A["comp99_results"].get(k)
    if c:
        ax[1].errorbar(c["wall_mean"], (c["succ_pes"] + c["succ_opt"]) / 2, yerr=[[(c["succ_opt"] - c["succ_pes"]) / 2], [(c["succ_opt"] - c["succ_pes"]) / 2]],
                       color=cc, marker=m, ms=11 if m == "*" else 7, capsize=3, label=k, zorder=5, mec="k", mew=.4)
c3 = np.array(A["comp99_cloud_S3_descriptive"])
ax[1].scatter(c3[:, 0], c3[:, 1], s=5, color="#fdae6b", alpha=.3, label="S3 grid, pessimistic (descriptive only)")
ax[0].set_title(f"DEV (R11 STOP_DEV, n={A['dev']['n']}): selection data\nsuccess counts UNKNOWN as failure (DEV labels: 650/653 incumbents)")
ax[1].set_title(f"BENCH_COMP 99 (dev-exposed): frozen rules, DESCRIPTIVE ONLY\nbar = [pessimistic, optimistic]; {A['comp99']['unlabelled_incumbents']} incumbents unverified")
for a in ax:
    a.set_xlabel("mean planning wall per root (s)"); a.set_ylabel("verified physical successes"); a.grid(alpha=.3)
ax[0].legend(fontsize=6.5, loc="lower right"); ax[1].legend(fontsize=6.5, loc="lower right")
fig.tight_layout(); fig.savefig(OUT / "phaseA_pareto.png", dpi=120); plt.close(fig)

# ------------------------------------------------------------------ Fig 2: termination reasons + success by returned length
keys = ["S0 fixed budget 295 s", "S0@120", "S1 tau .8 checkpoint grid (as deployed)", "S1d tau .8 dense", "S2 horizon-aware (tau<=3 fixed)", "S3 S1d + convergence",
        "S4 S2 + convergence", "R* candidate (S3 form, eval-count patience)"]
short = ["S0", "S0@120", "S1", "S1d", "S2", "S3", "S4", "R*"]
WHY = ("RELIABILITY", "CONVERGENCE", "CAP", "DEADLINE", "EXHAUSTED"); wc = ("#2ca02c", "#9467bd", "#7f7f7f", "#d62728", "#1f77b4")
fig, ax = plt.subplots(2, 2, figsize=(14, 8.5))
for j, (src, nm) in enumerate((("dev_results", "DEV"), ("comp99_results", "comp99 (descriptive)"))):
    a = ax[0][j]; bot = np.zeros(len(keys))
    for w, cc in zip(WHY, wc):
        v = np.array([A[src][k]["why"][w] for k in keys]); a.bar(short, v, bottom=bot, color=cc, label=w); bot += v
    a.set_title(f"{nm}: termination reason"); a.legend(fontsize=7)
    a = ax[1][j]; G = ("m<=3", "m=4", "m=5", "m>=6"); x = np.arange(len(keys)); wdt = .2
    for gi, g in enumerate(G):
        s = np.array([A[src][k]["succ_by_returned_m"][g][0] for k in keys]); u = np.array([A[src][k]["succ_by_returned_m"][g][1] for k in keys])
        n = np.array([A[src][k]["succ_by_returned_m"][g][2] for k in keys])
        a.bar(x + (gi - 1.5) * wdt, n, wdt, color="#ddd", edgecolor="#999")
        a.bar(x + (gi - 1.5) * wdt, s, wdt, color=plt.cm.viridis(gi / 3), label=f"returned {g}: verified success (grey = returned)")
        a.bar(x + (gi - 1.5) * wdt, u, wdt, bottom=s, color=plt.cm.viridis(gi / 3), alpha=.35, hatch="//")
    a.set_xticks(x); a.set_xticklabels(short); a.set_title(f"{nm}: returned length and success (hatched = unverified)"); a.legend(fontsize=6.5)
fig.tight_layout(); fig.savefig(OUT / "phaseA_termination_length.png", dpi=120); plt.close(fig)

# ------------------------------------------------------------------ Fig 3: Phase C contention
fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
bwp = [(10, C["blackwell_RTXPRO5000_10proc"]["ms_per_readout"]), (20, C["blackwell_RTXPRO5000_20proc"]["ms_per_readout"])]
lp = [(n, C[f"laptop_CPU_1thread_{n}proc"]["ms_per_readout"]) for n in (1, 2, 4)]
ax[0].plot(*zip(*bwp), "o-", color="#d62728", label="Blackwell RTX PRO 5000, N planners share 1 GPU (logged runs)")
ax[0].plot([4], [C["blackwell_4proc_R9models"]["ms_per_readout"]], "o", mfc="none", color="#d62728", label="Blackwell 4 planners (R9 models; indicative)")
ax[0].plot([1], [C["gvlab2_RTX5090_isolated_1proc"]["ms_per_readout"]], "s", color="#1f77b4", ms=8, label="gvlab2 RTX 5090, 1 planner (isolated)")
ax[0].plot(*zip(*lp), "^-", color="#2ca02c", label="laptop CPU, 1 thread per planner, N planners")
ax[0].set_xlabel("concurrent planners"); ax[0].set_ylabel("ms per unique X readout (eval_need)"); ax[0].set_yscale("log"); ax[0].grid(alpha=.3); ax[0].legend(fontsize=7)
ax[0].set_title("per-planner scoring cost vs concurrency")
ax[1].plot([n for n, _ in bwp], [n / v for n, v in bwp], "o-", color="#d62728", label="Blackwell GPU shared (aggregate)")
ax[1].plot([1], [1 / C["gvlab2_RTX5090_isolated_1proc"]["ms_per_readout"]], "s", color="#1f77b4", ms=8, label="RTX 5090 isolated")
ax[1].plot([n for n, _ in lp], [n / v for n, v in lp], "^-", color="#2ca02c", label="CPU lanes (aggregate, measured)")
ax[1].plot([1, 20], [1 / lp[0][1], 20 / lp[-1][1]], ":", color="#2ca02c", label="CPU lanes, linear extrapolation (not measured)")
ax[1].set_xlabel("concurrent planners"); ax[1].set_ylabel("aggregate unique readouts per ms"); ax[1].grid(alpha=.3); ax[1].legend(fontsize=7)
ax[1].set_title("aggregate scoring throughput")
fig.tight_layout(); fig.savefig(OUT / "phaseC_contention.png", dpi=120); plt.close(fig)
print(json.dumps({k: {x: v.get(x) for x in ("ms_per_readout", "ms_per_scene", "readouts_per_scene", "aggregate_readouts_per_ms")} for k, v in C.items() if isinstance(v, dict)}, indent=0))
print(json.dumps(C["equivalence_cpu_vs_gpu_root148"])[:400])
