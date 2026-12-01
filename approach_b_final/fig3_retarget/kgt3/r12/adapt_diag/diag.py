#!/usr/bin/env python3
"""Adaptive-MCTS 295 s diagnostic (read-only; existing sealed logs only).  Writes JSON summary + per-scene CSV + plots."""
import collections, csv, gzip, json, math, statistics as st, sys, tarfile, glob
from pathlib import Path
import numpy as np

AD = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
R11 = Path("/home/naren/Desktop/boltzmann_lfd/.claude/worktrees/r11/approach_b_final/fig3_retarget/kgt3/r11")
REG = Path("/home/naren/Desktop/boltzmann_lfd/.claude/worktrees/r12/approach_b_final/fig3_retarget/kgt3/r12/registry/R12_RESULTS_REGISTRY.jsonl.gz")
POL = json.load(open(R11 / "R11_POLICY_FREEZE.json"))
A0, BE, BM, B6 = POL["models"]["G-CAL"]["coef"]; TAU = POL["operating_points"]["G-CAL|GA-MCTS"]["selected_tau"]
TIMES = (1, 2, 5, 10, 20, 30, 60, 120, 180, 300)


def jl(p):
    op = gzip.open if str(p).endswith(".gz") else open
    return [json.loads(l) for l in op(p, "rt")] if Path(p).exists() else []


def pcal(E, m):
    return 1 / (1 + math.exp(-(A0 + BE * math.log(E + 1e-3) + BM * m + B6 * float(m >= 6))))


def ckey(c):
    return (round(c["E"], 12), len(c["seq"]), len(c["partition"]), json.dumps(c["seq"]))


def succ(r):
    return (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1


def q(v, f):
    v = sorted(x for x in v if x is not None)
    if not v:
        return None
    return round(v[min(len(v) - 1, int(f * (len(v) - 1) + 0.5))], 2)


def summ(v):
    v = [x for x in v if x is not None]
    return {"n": len(v), "mean": round(sum(v) / len(v), 2) if v else None, "median": q(v, .5), "p10": q(v, .1), "p90": q(v, .9), "min": q(v, 0), "max": q(v, 1)}


# ------------------------------------------------------------------ registry (outcomes, strata)
reg = [r for r in jl(REG) if r["cohort"] == "BENCH_COMP" and r["method"] in ("LEGOLAS:GA-MCTS-ADAPT", "LEGOLAS:GA-MCTS")]
OUTC = {(r["root_id"], r["method"].split(":")[1]): r for r in reg}
STRAT = {r["root_id"]: r["stratum"] for r in reg}
IDS = sorted(STRAT)


# ------------------------------------------------------------------ verified checkpoint statuses
def statuses(d, extra=None):
    sel = json.load(open(d / "selection.json"))
    ph = {r["key"]: r for f in sorted(d.glob("phys*.jsonl")) if "local" not in f.name for r in jl(f) if not r.get("censored")}
    if extra:
        for f in sorted(Path(extra).glob("phys*.jsonl")):
            for r in jl(f):
                if not r.get("censored"):
                    ph.setdefault(r["key"], r)
    S = {}
    for s in sel:
        if s["status"] == "NO_REPAIR":
            v = "NO_REPAIR"
        elif s.get("job") in ph:
            v = "S" if succ(ph[s["job"]]) else "F"
        else:
            v = "U:" + s["status"]
        S[(s["root_id"], s["arm"], s["point"])] = v
    return S


BUD, ONL = R11 / "reports/a3_mixed/budget", R11 / "reports/a3_mixed/online"
SB = statuses(BUD); SO = statuses(ONL, BUD)
CPB = {(c["root_id"], c["arm"]): {p["point"]: p for p in c["points"]} for c in jl(BUD / "CHECKPOINTS.jsonl")}
CPO = {(c["root_id"], c["arm"]): {p["point"]: p for p in c["points"]} for c in jl(ONL / "CHECKPOINTS.jsonl")}


# ------------------------------------------------------------------ trajectory reconstruction
def traj(r):
    """-> list of (t, incumbent) at every incumbent change (floor at t_floor first)."""
    fl = r["floor"]
    L, out, last = [], [], None
    if fl and fl.get("seq"):
        out.append((r["t_floor"], {**fl, "m": len(fl["seq"])})); last = ckey(fl)
    for e in r["events"]:
        if e["type"] != "cand":
            continue
        if e["op"] == "append":
            L.append(e["c"])
        else:
            L[e["i"]] = e["c"]
        pool = [c for c in L if c and c["seq"]] + ([fl] if fl and fl.get("seq") else [])
        if not pool:
            continue
        b = min(pool, key=ckey)
        if ckey(b) != last:
            out.append((e["t"], {**b, "m": len(b["seq"])})); last = ckey(b)
    return out


def cid_set(seq):
    import hashlib
    return hashlib.sha256(json.dumps([[int(v) for v in a] for a in sorted(map(tuple, seq))]).encode()).hexdigest()[:16]


ON = {r["root_id"]: r for r in jl(AD / "online.jsonl.gz")}
BU = {r["root_id"]: r for r in jl(AD / "budget.jsonl.gz")}

# ------------------------------------------------------------------ fixed-budget rerun (R9 models, H5) per root
EV = json.load(open(R11 / "reports/mcts_rerun/EVAL_RESULTS.json"))["per_root"]
ANY = {}
for f in sorted(glob.glob(str(AD / "any/any_s*.jsonl"))):
    s = int(Path(f).name.split("_s")[1][0])
    for r in jl(f):
        ANY[(r["root_id"], r["arm"], s if r["arm"] == "GA-MCTS" else None)] = r


def rer(rid, key):
    v = EV.get(rid, {}).get(key)
    return None if v is None else int(bool(v.get("succ")))


rows, TR = [], {}
for rid in IDS:
    r, b = ON[rid], BU[rid]
    p = r["plan"]
    stp = p["stop"] or ""
    term = "RELIABILITY_STOP" if "ADAPTIVE_STOP" in stp else ("SEARCH_EXHAUSTED" if p["exhausted"] else ("TIME_BUDGET" if "hard deadline" in stp else "OTHER:" + stp))
    tr = traj(r); TR[rid] = tr
    fin = {"seq": p["seq"], "partition": p["partition"], "E": p["E"]}
    m = len(p["seq"])
    # discovery of the final assignment (unordered set) and its ordered chunking
    fcid = cid_set(p["seq"])
    ev = [e for e in r["events"] if e["type"] == "eval"]
    t_set = next((e["t"] for e in ev if e["set_id"] == fcid), None)
    t_ord = next((e["t"] for e in ev if e["set_id"] == fcid and e["seq"] == p["seq"] and e["partition"] == p["partition"]), None)
    if p["kind"] == "production_floor":
        t_set = t_ord = r["t_floor"]
    t_inc = next((t for t, c in tr if c["seq"] == p["seq"] and c["partition"] == p["partition"]), None)
    t_last = tr[-1][0] if tr else None
    ps = [(t, pcal(c["E"], c["m"])) for t, c in tr]
    pmax = max((x for _, x in ps), default=None)
    t_pmax = next((t for t, x in ps if x == pmax), None)
    t_p08 = next((t for t, x in ps if x >= TAU), None)
    chk = [e for e in r["events"] if e["type"] == "stop_check"]
    se = r.get("stop_event")
    tm = p["timing"] or {}
    sc = p["scores"] or {}
    # verified checkpoints along the SAME-config budget path (GA-MCTS 300 s, seed 0) and the online path
    vb = {t: SB.get((rid, "GA-MCTS", f"t{t}")) for t in TIMES}
    vb["final"] = SB.get((rid, "GA-MCTS", "final"))
    vo = {t: SO.get((rid, "GA-MCTS-ADAPT", f"t{t}")) for t in TIMES}
    vo["final"] = SO.get((rid, "GA-MCTS-ADAPT", "final"))
    oa = OUTC[(rid, "GA-MCTS-ADAPT")]["outcome"]; ob = OUTC[(rid, "GA-MCTS")]["outcome"]
    row = {"root_id": rid, "stratum": STRAT[rid], "H_eff": r["H_eff"], "termination": term, "wall_s": p["wall_s"], "t_floor_s": r["t_floor"],
           "adapt_success": int(oa == "success"), "budget300_success": int(ob == "success"),
           "final_m": m, "final_chunks": len(p["partition"]), "final_E": round(p["E"], 5), "final_kind": p["kind"], "final_p": round(pcal(p["E"], m), 4),
           "t_final_assignment_first_s": t_set, "t_final_order_first_s": t_ord, "t_final_became_incumbent_s": t_inc,
           "t_last_energy_improvement_s": t_last, "n_incumbent_changes": len(tr),
           "idle_after_last_improvement_s": round(p["wall_s"] - t_last, 2) if t_last is not None else None,
           "max_p": round(pmax, 4) if pmax is not None else None, "t_max_p_s": t_pmax, "t_first_p_ge_tau_s": t_p08,
           "stop_t_s": se["t"] if se else None, "stop_p": round(se["p"], 4) if se else None, "n_stop_checks": len(chk),
           "n_evals": p["n_evals"], "iterations": p["iterations"], "nodes": p["nodes"], "exhausted": p["exhausted"],
           **{f"tm_{k}": v for k, v in tm.items()}, "floor_wall_s": p["floor_wall_s"],
           "x_unique_total": (p["counters"] or {}).get("x_unique"), "x_unique_floor": (p["floor_counters"] or {}).get("x_unique"),
           "dp_scenes": sc.get("scenes"), "dp_requested": sc.get("requested"), "dp_cache_hits": sc.get("cache_hits"), "dp_x_unique": sc.get("x_unique"),
           "dp_need_wall_s": round(sc.get("wall_s", 0), 2),
           "budget_final_same_as_adapt": int(b["plan"]["seq"] == p["seq"] and b["plan"]["partition"] == p["partition"]),
           "budget_wall_s": b["plan"]["wall_s"], "budget_term": "SEARCH_EXHAUSTED" if b["plan"]["exhausted"] else "TIME_BUDGET",
           "verified_budget_path": ",".join(f"{k}:{vb[k]}" for k in list(TIMES) + ["final"]),
           "verified_online_path": ",".join(f"{k}:{vo[k]}" for k in list(TIMES) + ["final"]),
           "rerun_s0_60": rer(rid, "GA-MCTS-s0@60"), "rerun_s0_180": rer(rid, "GA-MCTS-s0@180"), "rerun_s1_180": rer(rid, "GA-MCTS-s1@180"),
           "rerun_s2_180": rer(rid, "GA-MCTS-s2@180"), "rerun_s1_60": rer(rid, "GA-MCTS-s1@60"), "rerun_s2_60": rer(rid, "GA-MCTS-s2@60")}
    a = ANY.get((rid, "GA-MCTS", 0))
    if a:
        row.update(rerun_s0_wall_s=a["final"]["wall_s"], rerun_s0_exhausted=a["final"]["exhausted"], rerun_s0_final_m=len(a["final"]["seq"] or []),
                   rerun_s0_n_evals=a["final"]["n_evals"], rerun_s0_x_unique=(a["final"]["counters"] or {}).get("x_unique"))
    rows.append(row)

with open(OUT / "ADAPT_295S_PER_SCENE.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
    w.writeheader(); w.writerows(rows)

S = {}
# ------------------------------------------------------------------ point 1
c = collections.Counter((r["stratum"], r["termination"]) for r in rows)
S["p1_termination"] = {k: {t: c[(k, t)] for t in ("RELIABILITY_STOP", "TIME_BUDGET", "SEARCH_EXHAUSTED")} for k in ("L4", "L5")}
S["p1_termination_success"] = {f"{k}|{t}": [sum(r["adapt_success"] for r in rows if r["stratum"] == k and r["termination"] == t), c[(k, t)]]
                               for k in ("L4", "L5") for t in ("RELIABILITY_STOP", "TIME_BUDGET", "SEARCH_EXHAUSTED")}
S["p1_wall_by_term"] = {t: summ([r["wall_s"] for r in rows if r["termination"] == t]) for t in ("RELIABILITY_STOP", "TIME_BUDGET", "SEARCH_EXHAUSTED")}
S["wall_all"] = summ([r["wall_s"] for r in rows])
S["wall_by_stratum"] = {k: summ([r["wall_s"] for r in rows if r["stratum"] == k]) for k in ("L4", "L5")}
# ------------------------------------------------------------------ points 2/3
keys = ("t_final_assignment_first_s", "t_final_order_first_s", "t_last_energy_improvement_s", "wall_s", "idle_after_last_improvement_s")
S["p23_timing"] = {}
for lab, f in (("all", lambda r: True), ("success", lambda r: r["adapt_success"] == 1), ("failure", lambda r: r["adapt_success"] == 0)):
    for k in ("all", "L4", "L5"):
        R = [r for r in rows if f(r) and (k == "all" or r["stratum"] == k)]
        S["p23_timing"][f"{lab}|{k}"] = {"n": len(R), **{x: summ([r[x] for r in R]) for x in keys}}
    R = [r for r in rows if f(r)]
    S["p23_timing"][f"{lab}|all"]["by_term"] = dict(collections.Counter(r["termination"] for r in R))
S["p2_time_budget_idle"] = {"n": sum(r["termination"] == "TIME_BUDGET" for r in rows),
                            "last_improve_before_60s": sum(r["termination"] == "TIME_BUDGET" and r["t_last_energy_improvement_s"] < 60 for r in rows),
                            "last_improve_before_120s": sum(r["termination"] == "TIME_BUDGET" and r["t_last_energy_improvement_s"] < 120 for r in rows),
                            "final_found_before_60s": sum(r["termination"] == "TIME_BUDGET" and (r["t_final_became_incumbent_s"] or 0) < 60 for r in rows),
                            "idle": summ([r["idle_after_last_improvement_s"] for r in rows if r["termination"] == "TIME_BUDGET"])}
# ------------------------------------------------------------------ point 4
S["p4_max_p"] = {"all": summ([r["max_p"] for r in rows]), "never_reach_tau": sum((r["max_p"] or 0) < TAU for r in rows),
                 "never_reach_tau_by_stratum": {k: sum((r["max_p"] or 0) < TAU for r in rows if r["stratum"] == k) for k in ("L4", "L5")},
                 "reach_tau_but_not_stopped": [r["root_id"] for r in rows if (r["max_p"] or 0) >= TAU and r["termination"] != "RELIABILITY_STOP"],
                 "hist": dict(collections.Counter(min(9, int((r["max_p"] or 0) * 10)) / 10 for r in rows)),
                 "never_reach_by_outcome": {o: sum((r["max_p"] or 0) < TAU and r["adapt_success"] == o for r in rows) for o in (0, 1)},
                 "time_budget_max_p": summ([r["max_p"] for r in rows if r["termination"] == "TIME_BUDGET"]),
                 "time_budget_success": sum(r["adapt_success"] for r in rows if r["termination"] == "TIME_BUDGET"),
                 "max_p_by_final_m": {m: summ([r["max_p"] for r in rows if r["final_m"] == m]) for m in sorted({r["final_m"] for r in rows})},
                 "E_threshold_for_tau_by_m": {m: round(math.exp((math.log(TAU / (1 - TAU)) - A0 - BM * m - B6 * float(m >= 6)) / BE) - 1e-3, 5) for m in range(1, 10)}}
S["p4_stop_lag"] = summ([r["stop_t_s"] - r["t_first_p_ge_tau_s"] for r in rows if r["stop_t_s"] and r["t_first_p_ge_tau_s"] is not None])

# plots (point 4)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
C_S, C_F = "#1b7837", "#b2182b"
fig, ax = plt.subplots(2, 2, figsize=(13, 9))
for j, k in enumerate(("L4", "L5")):
    for r in rows:
        if r["stratum"] != k:
            continue
        tr = TR[r["root_id"]]
        T = [t for t, _ in tr] + [r["wall_s"]]
        Ev = [c["E"] for _, c in tr]; Ev = Ev + [Ev[-1]]
        Pv = [pcal(c["E"], c["m"]) for _, c in tr]; Pv = Pv + [Pv[-1]]
        col = C_S if r["adapt_success"] else C_F
        ax[0][j].step(T, Ev, where="post", color=col, alpha=.45, lw=.9)
        ax[1][j].step(T, Pv, where="post", color=col, alpha=.45, lw=.9)
        ax[1][j].plot([r["wall_s"]], [Pv[-1]], "o" if r["termination"] == "RELIABILITY_STOP" else ("s" if r["termination"] == "SEARCH_EXHAUSTED" else "x"),
                      color=col, ms=4)
    for i in (0, 1):
        ax[i][j].set_xscale("log"); ax[i][j].set_xlim(0.8, 320)
        for t in TIMES:
            ax[i][j].axvline(t, color="#bbb", lw=.5, zorder=0)
    ax[0][j].set_yscale("log"); ax[0][j].set_ylabel("best-so-far energy E (log)"); ax[0][j].set_title(f"{k}  (n={sum(r['stratum'] == k for r in rows)})")
    ax[1][j].axhline(TAU, color="k", ls="--", lw=1); ax[1][j].set_ylabel("G-CAL reliability of incumbent"); ax[1][j].set_ylim(0, 1)
    ax[1][j].set_xlabel("planning time (s, log)  — o reliability stop, x time budget, s exhausted")
fig.legend(handles=[plt.Line2D([], [], color=C_S, label="physically successful"), plt.Line2D([], [], color=C_F, label="physically failed"),
                    plt.Line2D([], [], color="k", ls="--", label=f"tau = {TAU}")], loc="upper center", ncol=3)
fig.tight_layout(rect=(0, 0, 1, .96)); fig.savefig(OUT / "p4_energy_reliability_vs_time.png", dpi=130); plt.close(fig)

fig, ax = plt.subplots(1, 2, figsize=(12, 4))
bins_ = np.linspace(0, 1, 21)
for k, cc in (("L4", "#4575b4"), ("L5", "#d73027")):
    ax[0].hist([r["max_p"] for r in rows if r["stratum"] == k], bins=bins_, alpha=.6, label=k, color=cc)
ax[0].axvline(TAU, color="k", ls="--"); ax[0].set_xlabel("highest G-CAL reliability reached during search"); ax[0].set_ylabel("scenes"); ax[0].legend()
ax[0].set_title(f"{S['p4_max_p']['never_reach_tau']}/99 never reach tau={TAU}")
ms = sorted({r["final_m"] for r in rows})
for o, cc, lab in ((1, C_S, "success"), (0, C_F, "failure")):
    xs = [r["final_m"] + (.12 if o else -.12) for r in rows if r["adapt_success"] == o]; ys = [r["final_E"] for r in rows if r["adapt_success"] == o]
    ax[1].scatter(xs, ys, color=cc, s=14, label=lab, alpha=.7)
mm = np.arange(1, 10); ax[1].plot(mm, [S["p4_max_p"]["E_threshold_for_tau_by_m"][int(m)] for m in mm], "k--", label="E needed for p>=0.8")
ax[1].set_yscale("log"); ax[1].set_xlabel("returned length m"); ax[1].set_ylabel("returned energy E"); ax[1].legend(fontsize=8)
ax[1].set_title("returned E vs the stopping boundary")
fig.tight_layout(); fig.savefig(OUT / "p4_max_reliability_hist.png", dpi=130); plt.close(fig)


# ------------------------------------------------------------------ point 5: calibration
def items_from(d_sel, d_cps, d_ph, arms=None, keep=None):
    sel = json.load(open(d_sel)); ph = {}
    for f in d_ph:
        for r in jl(f):
            if not r.get("censored"):
                k = r["key"]
                if k.startswith("EXTGT6|"):
                    k = "R11P|" + k[len("EXTGT6|"):]
                ph.setdefault(k, r)
    stt = {}
    for s in sel:
        j = s.get("job")
        if j is None and s["status"].startswith("UNVERIFIABLE") and s.get("seq"):
            b, t = [], 0
            for g in s["partition"]:
                t += g; b.append(t)
            j = f"R11P|{s['root_id']}|{json.dumps(s['seq'])}|{json.dumps(b)}"
        if j in ph:
            stt[(s["root_id"], s["arm"], s["point"])] = int(succ(ph[j]))
    it = {}
    for c in jl(d_cps):
        if arms and c["arm"] not in arms:
            continue
        if keep and c["root_id"] not in keep:
            continue
        for p in c["points"]:
            k = (c["root_id"], c["arm"], p["point"])
            if p["decision"] == "REPAIR" and k in stt and p["E"] is not None:
                it[(c["root_id"], json.dumps(p["seq"]), json.dumps(p["partition"]))] = {"root": c["root_id"], "E": p["E"], "m": p["m"], "y": stt[k]}
    return list(it.values())


DEV = items_from(AD / "pilot/selection.json", AD / "pilot/CHECKPOINTS.jsonl", [AD / "pilot/phys.jsonl", AD / "ext/phys_ext.jsonl"]) + \
    items_from(R11 / "reports/stage1/selection.json", R11 / "reports/stage1/CHECKPOINTS.jsonl", [R11 / "reports/stage1/phys.jsonl", R11 / "reports/stage1/phys_ext.jsonl"])
MIXC = items_from(BUD / "selection.json", BUD / "CHECKPOINTS.jsonl", [BUD / "phys.jsonl"], arms={"GA-MCTS"}, keep=set(IDS))
MIXO = items_from(ONL / "selection.json", ONL / "CHECKPOINTS.jsonl", [ONL / "phys.jsonl", BUD / "phys.jsonl"], arms={"GA-MCTS-ADAPT"}, keep=set(IDS))
_seen = {(i["root"], i["E"], i["m"]) for i in MIXC}
MIX99 = MIXC + [i for i in MIXO if (i["root"], i["E"], i["m"]) not in _seen]
FPV = {**json.load(open(AD / "fresh/PRIVATE_AUDIT.json")), **json.load(open(AD / "fresh/PRIVATE_TEST.json"))}
FR = items_from(AD / "fresh/selection.json", AD / "fresh/CHECKPOINTS.jsonl", [AD / "fresh/phys.jsonl"], arms={"GA-MCTS", "GA-MCTS-ADAPT"}, keep=set(FPV))
FRL = [i for i in FR if FPV[i["root"]].get("track") == "FRESH_LONG"]


def mgrp(m):
    return "m<=3" if m <= 3 else ("m=4" if m == 4 else ("m=5" if m == 5 else "m>=6"))


def calib(I):
    out = {}
    for g in ("all", "m<=3", "m=4", "m=5", "m>=6"):
        J = [i for i in I if g == "all" or mgrp(i["m"]) == g]
        if not J:
            continue
        p = np.array([pcal(i["E"], i["m"]) for i in J]); y = np.array([i["y"] for i in J], float); pe = np.array([math.exp(-i["E"]) for i in J])
        hi = p >= TAU
        ece = 0.0
        for a, b in zip((0, .2, .4, .6, .8, .9), (.2, .4, .6, .8, .9, 1.0001)):
            mk = (p >= a) & (p < b)
            if mk.any():
                ece += mk.sum() / len(p) * abs(p[mk].mean() - y[mk].mean())
        out[g] = {"n": len(J), "roots": len({i["root"] for i in J}), "mean_p": round(float(p.mean()), 3), "obs": round(float(y.mean()), 3),
                  "mean_expE": round(float(pe.mean()), 3), "brier": round(float(((p - y) ** 2).mean()), 4), "ece": round(ece, 3),
                  "n_p_ge_tau": int(hi.sum()), "obs_given_p_ge_tau": round(float(y[hi].mean()), 3) if hi.any() else None,
                  "mean_p_given_p_ge_tau": round(float(p[hi].mean()), 3) if hi.any() else None,
                  "n_p_lt_tau": int((~hi).sum()), "obs_given_p_lt_tau": round(float(y[~hi].mean()), 3) if (~hi).any() else None,
                  "auroc": auroc(p, y)}
    return out


def auroc(p, y):
    pos, neg = p[y == 1], p[y == 0]
    if not len(pos) or not len(neg):
        return None
    return round(float(((pos[:, None] > neg[None, :]).sum() + .5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg))), 3)


S["p5_calibration"] = {"DEV_fit_in_sample": calib(DEV), "MIXED_comp99_GA-MCTS_paths(dev-exposed,not_fit)": calib(MIX99),
                       "FRESH_all_GA-MCTS_arms(held-out)": calib(FR), "FRESH_long18(held-out)": calib(FRL)}
S["p5_n_items"] = {"DEV": len(DEV), "MIX99": len(MIX99), "FRESH": len(FR), "FRESH_LONG": len(FRL)}
# root-level: the returned (final) plans of the adaptive run, predicted vs outcome
S["p5_final_plans_comp99"] = {}
for g in ("all", "m=4", "m=5", "m>=6", "m<=3"):
    R = [r for r in rows if g == "all" or mgrp(r["final_m"]) == g]
    if R:
        S["p5_final_plans_comp99"][g] = {"n": len(R), "mean_p": round(sum(r["final_p"] for r in R) / len(R), 3), "obs": round(sum(r["adapt_success"] for r in R) / len(R), 3),
                                         "p_ge_tau": [sum(r["adapt_success"] for r in R if r["final_p"] >= TAU), sum(r["final_p"] >= TAU for r in R)],
                                         "p_lt_tau": [sum(r["adapt_success"] for r in R if r["final_p"] < TAU), sum(r["final_p"] < TAU for r in R)]}

fig, ax = plt.subplots(1, 4, figsize=(18, 4.6), sharey=True)
edges = np.array([0, .2, .4, .6, .8, .9, 1.0001])
for j, g in enumerate(("m<=3", "m=4", "m=5", "m>=6")):
    a = ax[j]; a.plot([0, 1], [0, 1], color="#888", lw=1)
    for lab, I, cc, mk in (("DEV (fit, in-sample)", DEV, "#555555", "o"), ("MIXED comp99 (exposed, not fit)", MIX99, "#2166ac", "s"),
                           ("FRESH (held-out)", FR, "#d6604d", "^")):
        J = [i for i in I if mgrp(i["m"]) == g]
        if not J:
            continue
        p = np.array([pcal(i["E"], i["m"]) for i in J]); y = np.array([i["y"] for i in J], float)
        xs, ys, ns = [], [], []
        for lo, hi in zip(edges, edges[1:]):
            sel_ = (p >= lo) & (p < hi)
            if sel_.sum() >= 3:
                xs.append(p[sel_].mean()); ys.append(y[sel_].mean()); ns.append(sel_.sum())
        a.plot(xs, ys, marker=mk, color=cc, label=f"{lab} n={len(J)}")
        for x_, y_, n_ in zip(xs, ys, ns):
            a.annotate(str(n_), (x_, y_), fontsize=7, color=cc, xytext=(3, -9), textcoords="offset points")
    a.axvline(TAU, color="k", ls="--", lw=.8); a.set_title(g); a.set_xlabel("predicted G-CAL reliability"); a.set_xlim(0, 1); a.set_ylim(0, 1.02)
    a.legend(fontsize=7, loc="upper left")
ax[0].set_ylabel("observed verified success (X, Y, replay)")
fig.suptitle("G-CAL reliability diagram by incumbent length (distinct verified checkpoint incumbents; bins with n>=3; numbers = bin n)")
fig.tight_layout(rect=(0, 0, 1, .94)); fig.savefig(OUT / "p5_calibration_reliability.png", dpi=130); plt.close(fig)

# ------------------------------------------------------------------ point 6: compute profile
tk = ("tm_select", "tm_prior_y", "tm_eval_y", "tm_eval_short", "tm_eval_need", "tm_eval_dp", "tm_prefetch", "floor_wall_s")
tot = {k: sum((r.get(k) or 0) for r in rows) for k in tk}; W = sum(r["wall_s"] for r in rows)
S["p6_time_share"] = {k: {"sum_s": round(v, 1), "share_of_wall": round(v / W, 4)} for k, v in tot.items()}
S["p6_time_share"]["unaccounted(selection+tracer+overhead)"] = {"sum_s": round(W - sum(tot.values()), 1), "share_of_wall": round(1 - sum(tot.values()) / W, 4)}
req = sum(r["dp_requested"] or 0 for r in rows); hit = sum(r["dp_cache_hits"] or 0 for r in rows); xu = sum(r["dp_x_unique"] or 0 for r in rows)
scn = sum(r["dp_scenes"] or 0 for r in rows); nw = sum(r["dp_need_wall_s"] or 0 for r in rows)
S["p6_cache"] = {"requested": req, "cache_hits": hit, "hit_rate": round(hit / req, 3), "x_unique": xu, "scene_batches": scn,
                 "readouts_per_scene_batch": round(xu / scn, 2), "ms_per_scene_batch": round(1000 * nw / scn, 2), "ms_per_unique_readout": round(1000 * nw / xu, 3),
                 "check_requested_eq_hits_plus_unique": req == hit + xu}
S["p6_per_root"] = {"n_evals": summ([r["n_evals"] for r in rows]), "iterations": summ([r["iterations"] for r in rows]),
                    "eval_need_share": summ([(r["tm_eval_need"] or 0) / r["wall_s"] for r in rows]),
                    "sec_per_iteration(32-set batch)": summ([r["wall_s"] / max(1, r["iterations"]) for r in rows]),
                    "x_unique_total": summ([r["x_unique_total"] for r in rows])}
# by-size request mix from the eval events (theoretical N_X(m) per exact-DP set)
NX = lambda m: sum(math.factorial(g) * math.comb(m, g) * 2 ** (m - g) for g in range(1, min(3, m) + 1))  # noqa: E731
by_m = collections.Counter(); req_m = collections.Counter()
for rid in IDS:
    for e in ON[rid]["events"]:
        if e["type"] == "eval":
            by_m[e["m"]] += 1
            if e["m"] > 3:
                req_m[e["m"]] += NX(e["m"])
S["p6_evals_by_m"] = dict(sorted(by_m.items())); S["p6_dp_requests_by_m(theoretical N_X)"] = {m: [req_m[m], round(req_m[m] / sum(req_m.values()), 3)] for m in sorted(req_m)}
S["p6_NX"] = {m: NX(m) for m in range(4, 10)}
# isolated single-process DP profile (pilot prof, same R10 models) for comparison
DP = jl(R11 / "reports/pilot/prof/dp.jsonl")
iso = collections.defaultdict(list)
for d in DP:
    if d.get("EXACT"):
        iso[d["m"]].append((d["EXACT"]["wall_s"], d["EXACT"]["x_unique"], d["EXACT"]["scenes"]))
S["p6_isolated_dp_profile"] = {m: {"n": len(v), "ms_per_readout": round(1000 * sum(a for a, _, _ in v) / sum(b for _, b, _ in v), 3),
                                   "ms_per_scene": round(1000 * sum(a for a, _, _ in v) / sum(c for _, _, c in v), 2)} for m, v in sorted(iso.items())}
# rerun (R9, H5, seed 0) throughput for contrast
ra = [ANY[(rid, "GA-MCTS", 0)]["final"] for rid in IDS if (rid, "GA-MCTS", 0) in ANY]
S["p6_rerun_s0"] = {"n": len(ra), "exhausted": sum(bool(a["exhausted"]) for a in ra), "wall": summ([a["wall_s"] for a in ra]),
                    "n_evals": summ([a["n_evals"] for a in ra]),
                    "ms_per_unique_readout": round(1000 * sum((a["scores"] or {}).get("wall_s", 0) for a in ra) / max(1, sum((a["scores"] or {}).get("x_unique", 0) for a in ra)), 3),
                    "eval_need_share": summ([(a["timing"] or {}).get("eval_need", 0) / a["wall_s"] for a in ra])}
# ------------------------------------------------------------------ point 7
def tab(a, b):
    return {"both": sum(1 for r in rows if r[a] == 1 and r[b] == 1), f"only_{a}": sum(1 for r in rows if r[a] == 1 and r[b] != 1),
            f"only_{b}": sum(1 for r in rows if r[a] != 1 and r[b] == 1), "neither": sum(1 for r in rows if r[a] != 1 and r[b] != 1),
            a: sum(r[a] == 1 for r in rows), b: sum(r[b] == 1 for r in rows)}


for r in rows:
    vb = dict(x.split(":", 1) for x in r["verified_budget_path"].split(","))
    r["samecfg_budget_t60"] = 1 if vb["60"] == "S" else 0
    r["samecfg_budget_t180"] = 1 if vb["180"] == "S" else 0
    r["samecfg_budget_t60_status"] = vb["60"]; r["samecfg_budget_t180_status"] = vb["180"]
S["p7"] = {"adapt_vs_budget300_samecfg": tab("adapt_success", "budget300_success"), "adapt_vs_rerun_s0_60": tab("adapt_success", "rerun_s0_60"),
           "adapt_vs_rerun_s0_180": tab("adapt_success", "rerun_s0_180"), "budget300_vs_rerun_s0_180": tab("budget300_success", "rerun_s0_180"),
           "rerun_s0_60_vs_rerun_s0_180": tab("rerun_s0_60", "rerun_s0_180"),
           "samecfg_t60_vs_rerun_s0_60": tab("samecfg_budget_t60", "rerun_s0_60"), "samecfg_t180_vs_rerun_s0_180": tab("samecfg_budget_t180", "rerun_s0_180"),
           "samecfg_budget_t60": sum(r["samecfg_budget_t60"] for r in rows), "samecfg_budget_t180": sum(r["samecfg_budget_t180"] for r in rows),
           "samecfg_t60_status": dict(collections.Counter(r["samecfg_budget_t60_status"] for r in rows)),
           "samecfg_t180_status": dict(collections.Counter(r["samecfg_budget_t180_status"] for r in rows)),
           "rerun_seed_totals": {f"s{s}@{b}": sum(rer(rid, f"GA-MCTS-s{s}@{b}") or 0 for rid in IDS) for s in (0, 1, 2) for b in (60, 180)},
           "rerun_any_seed_180": sum(1 for rid in IDS if any(rer(rid, f"GA-MCTS-s{s}@180") for s in (0, 1, 2))),
           "rerun_all_seeds_180": sum(1 for rid in IDS if all(rer(rid, f"GA-MCTS-s{s}@180") for s in (0, 1, 2))),
           "final_m_adapt": dict(collections.Counter(r["final_m"] for r in rows)),
           "final_m_rerun_s0": dict(collections.Counter(r.get("rerun_s0_final_m") for r in rows)),
           "adapt_fail_rerun180_success_final_m": [(r["root_id"], r["stratum"], r["final_m"], r.get("rerun_s0_final_m"), r["termination"]) for r in rows if r["adapt_success"] == 0 and r["rerun_s0_180"] == 1],
           "adapt_success_rerun180_fail": [(r["root_id"], r["stratum"], r["final_m"], r.get("rerun_s0_final_m"), r["termination"]) for r in rows if r["adapt_success"] == 1 and r["rerun_s0_180"] != 1],
           "adapt_vs_budget_diff": [(r["root_id"], r["stratum"], r["termination"], r["adapt_success"], r["budget300_success"], r["final_m"], r["budget_final_same_as_adapt"]) for r in rows if r["adapt_success"] != r["budget300_success"]],
           "adapt_budget_same_final_plan": sum(r["budget_final_same_as_adapt"] for r in rows)}
# ------------------------------------------------------------------ point 8: early success replaced
rep = []
for r in rows:
    for lab, path, fin_ok in (("budget300", r["verified_budget_path"], r["budget300_success"]), ("adapt", r["verified_online_path"], r["adapt_success"])):
        vv = [x.split(":", 1) for x in path.split(",")]
        ts = [(k, v) for k, v in vv if k != "final"]
        firstS = next((k for k, v in ts if v == "S"), None)
        if firstS is not None and not fin_ok:
            rep.append({"root_id": r["root_id"], "path": lab, "first_verified_success_checkpoint_s": int(firstS), "final_status": dict(vv)["final"],
                        "termination": r["termination"] if lab == "adapt" else r["budget_term"], "seq": [(k, v) for k, v in ts]})
S["p8_success_then_replaced"] = rep
for lab, key, fk in (("budget300", "verified_budget_path", "budget300_success"), ("adapt", "verified_online_path", "adapt_success")):
    S[f"p8_{lab}_any_verified_success_on_path"] = sum(1 for r in rows if "S" in [x.split(":", 1)[1] for x in r[key].split(",")])
    S[f"p8_{lab}_final_success"] = sum(r[fk] for r in rows)
    flips = collections.Counter()
    for r in rows:
        vv = [x.split(":", 1)[1] for x in r[key].split(",")]
        for a_, b_ in zip(vv, vv[1:]):
            if a_ in "SF" and b_ in "SF" and a_ != b_:
                flips[a_ + "->" + b_] += 1
    S[f"p8_{lab}_flips"] = dict(flips)
    S[f"p8_{lab}_unverified_points"] = dict(collections.Counter(x.split(":", 1)[1] for r in rows for x in r[key].split(",") if x.split(":", 1)[1] not in ("S", "F")))
# success by checkpoint along the same-config budget path
S["p8_budget_path_success_by_t"] = {t: sum(1 for r in rows if dict(x.split(":", 1) for x in r["verified_budget_path"].split(","))[str(t)] == "S") for t in TIMES}
S["p8_online_path_success_by_t"] = {t: sum(1 for r in rows if dict(x.split(":", 1) for x in r["verified_online_path"].split(","))[str(t)] == "S") for t in TIMES}

# ------------------------------------------------------------------ central-question counterfactuals (same path, verified checkpoints only)
cf = {}
for t in TIMES:
    cf[t] = sum(1 for r in rows if dict(x.split(":", 1) for x in r["verified_online_path"].split(","))[str(t)] == "S")
S["cf_online_path_success_if_cut_at_t"] = cf
S["cf_wall_if_cut"] = {t: round(st.median([min(r["wall_s"], t) for r in rows]), 1) for t in TIMES}
Path(OUT / "ADAPT_295S_SUMMARY.json").write_text(json.dumps(S, indent=1, default=str))
print(json.dumps(S, indent=1, default=str)[:20000])
