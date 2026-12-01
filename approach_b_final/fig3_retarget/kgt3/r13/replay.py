#!/usr/bin/env python3
"""R13 Phase A: trace-based replay of anytime stopping rules S0-S4 on EXISTING sealed GA-MCTS traces (read-only; no planner, model or verifier call).

A stop rule only truncates the search; it never changes the path before the stop.  The plan a rule returns at time t is therefore exactly
the trace incumbent at t (argmin planners.ckey over candidates + floor, = trace.select_offline), and its physical label is the sealed
verified label of that exact (root, ordered seq, chunk bounds) key when one exists.  Unverified returns are UNKNOWN: pessimistic (= fail)
for selection, optimistic bound reported; they are the verification load of a confirmation.

Notation at a check time t (every assignment evaluation in the trace):
  c_t incumbent, E_t its energy, m_t its length (number of relocations = the PREDICTED candidate length, never the reference K)
  p_t = G-CAL(E_t, m_t) = sigma(a + b log(E_t + 1e-3) + c m_t + d [m_t >= 6])            frozen R11 coefficients, never refit here
  N_t evaluated assignments; L_t evaluated assignments with |A| >= min(5, H_eff)  (long-horizon exploration counter)
  t_imp, N_imp time / evaluation count of the last incumbent change
Families (directive R13 Phase A):
  S0  fixed budget (budget-only, 295 s search deadline); S0@60/120/180 = fixed caps (references)
  S1  current adaptive stop: p_t >= 0.8 at the checkpoint grid {1,2,5,10,20,30,60,120,180} s (as deployed in A3);  S1d = same, checked densely
  S2  horizon-aware reliability: p_t >= tau_{g(m_t)},  g in {m<=3, 4, 5, >=6};  tau_{<=3} fixed at 0.8 (short-horizon behaviour preserved);
      tau_4, tau_5, tau_>=6 in TAUS (inf = never).  S2-free (tau_{<=3} also free) is a sensitivity only.
  S3  S1d  OR  convergence stop
  S4  S2   OR  convergence stop
  convergence stop:  (t - t_imp >= P) and (N_t - N_imp >= Q) and t >= T_min and N_t >= N_min and L_t >= L_min and p_t >= rho
                     (P = 0 or Q = 0 disables that patience term; rho = minimum reliability of the incumbent being returned)
  always: stop at exhaustion or at the 295 s deadline.
Selection (predeclared; DEV only = R11 STOP_DEV: pilot GA-MCTS + Stage-1 GA-MCTS traces, REPAIR roots):
  feasible <=> (C1) LOSS (budget-only final verified success, rule returns non-success; UNKNOWN = non-success) <= max(1, 1 % of roots)
               (C2) failure rate among reliability stops <= 5 %
  objective: minimise mean planning wall on DEV; ties -> lower median -> fewer active components.  Staged: S2 thresholds, then the
  convergence grid on top of S1d (S3) and of the selected S2 (S4).  LORO (leave-one-root-out) re-selection estimates generalisation.
comp99 (BENCH_COMP 99, dev-exposed, budget-only GA-MCTS path of the A3 run) is replayed ONLY with frozen selections, descriptively.
    python replay.py OUTDIR
"""
import collections, gzip, itertools, json, math, sys
from pathlib import Path
import numpy as np

SCR = Path("/tmp/claude-1000/-home-naren-Desktop-boltzmann-lfd/74ddb1f2-3041-4a59-847c-b94cd40aa114/scratchpad")
TL = SCR / "r13"
R11 = Path("/home/naren/Desktop/boltzmann_lfd/.claude/worktrees/r11/approach_b_final/fig3_retarget/kgt3/r11")
REG = Path(__file__).resolve().parent.parent / "r12/registry/R12_RESULTS_REGISTRY.jsonl.gz"
AD = SCR / "ad"
POL = json.load(open(R11 / "R11_POLICY_FREEZE.json"))
A0, BE, BM, B6 = POL["models"]["G-CAL"]["coef"]
TAU0 = POL["operating_points"]["G-CAL|GA-MCTS"]["selected_tau"]
GRID_T = (1, 2, 5, 10, 20, 30, 60, 120, 180)
T_DEAD = 295.0
GROUPS = ("m<=3", "m=4", "m=5", "m>=6")
INF = math.inf
TAUS = (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, INF)
CONV = [dict(P=P, Q=Q, Tmin=Tm, Nmin=Nm, Lmin=Lm, rho=rho)
        for P in (0, 15, 30, 60) for Q in (0, 256, 512, 1024, 2048) if P or Q
        for Tm in (0, 20) for Nm in (0, 512) for Lm in (0, 64, 256) for rho in (0.0, 0.3, 0.5)]


def jl(p):
    op = gzip.open if str(p).endswith(".gz") else open
    return [json.loads(l) for l in op(p, "rt")] if Path(p).exists() else []


def pcal(E, m):
    return 1 / (1 + math.exp(-(A0 + BE * math.log(E + 1e-3) + BM * m + B6 * float(m >= 6))))


def eps_for(tau, m):
    """Energy threshold equivalent to p >= tau at length m:  E <= exp((logit(tau) - a - c m - d[m>=6]) / b) - 1e-3."""
    if not math.isfinite(tau):
        return 0.0
    return max(0.0, math.exp((math.log(tau / (1 - tau)) - A0 - BM * m - B6 * float(m >= 6)) / BE) - 1e-3)


def gidx(m):
    return 0 if m <= 3 else (1 if m == 4 else (2 if m == 5 else 3))


def succ(r):
    return (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1


def labels(files):
    L = {}
    for f in files:
        for r in jl(f):
            if r.get("censored"):
                continue
            k = r["key"]
            if k.startswith("EXTGT6|"):
                k = "R11P|" + k[len("EXTGT6|"):]
            if k.startswith("R11P|"):
                L.setdefault(k, int(succ(r)))
    return L


def key(rid, seq, part):
    b, t = [], 0
    for g in part:
        t += g; b.append(t)
    return f"R11P|{rid}|{json.dumps(seq)}|{json.dumps(b)}"


class Root:
    def __init__(self, r, LAB):
        self.rid, self.coh, self.H = r["root_id"], r["cohort"], r.get("H_eff") or 0
        inc = self.inc = r["inc"]
        self.end = min(r["end"] if r["end"] is not None else r["wall_s"], T_DEAD)
        self.exh = r["exhausted"]
        it = [x for x in r["it"] if x[0] >= inc[0][0]]
        T = np.array([x[0] for x in it] + [x[0] for x in inc])
        N = np.array([x[1] for x in it] + [x[1] for x in inc], float)
        lc = 3 if self.H >= 5 else 2                                         # L_t = sets with |A| >= min(5, H_eff)  (0 if H_eff < 4)
        Lv = np.array([x[lc] if self.H >= 4 else 0 for x in it] + [np.nan] * len(inc), float)
        o = np.lexsort((N, T)); T, N, Lv = T[o], N[o], Lv[o]
        N = np.maximum.accumulate(N)
        Lv = np.maximum.accumulate(np.nan_to_num(Lv, nan=0.0))
        ti = np.array([x[0] for x in inc])
        j = np.searchsorted(ti, T, side="right") - 1
        ok = (j >= 0) & (T <= self.end + 1e-9)
        self.T, self.N, self.L, self.j = T[ok], N[ok], Lv[ok], j[ok]
        if self.H < 4:
            self.L = np.full_like(self.T, 1e9)                               # no long sets exist: the long guard is vacuous
        self.P = np.array([pcal(x[2], x[3]) for x in inc])[self.j]
        self.G = np.array([gidx(x[3]) for x in inc])[self.j]
        self.Timp = ti[self.j]
        self.Nimp = np.maximum.accumulate(np.array([x[1] for x in inc], float))[self.j]
        self.lab = [LAB.get(key(self.rid, x[4], x[5])) for x in inc]
        self.m = [x[3] for x in inc]
        self.final_lab = self.lab[-1]
        self.t_last = inc[-1][0]

    def _first(self, mask):
        i = np.flatnonzero(mask)
        return int(i[0]) if len(i) else None

    def stop(self, rule):
        """-> (t_stop, reason, incumbent index)."""
        cap = min(rule.get("cap", T_DEAD), T_DEAD)
        cands = []
        if rule.get("grid") is not None:
            for t in GRID_T:
                if t > self.end:
                    break
                k = np.searchsorted(self.T, t, side="right") - 1
                if k >= 0 and self.P[k] >= rule["grid"]:
                    cands.append((float(t), "RELIABILITY", int(self.j[k]))); break
        if rule.get("tau") is not None:
            i = self._first(self.P >= np.array(rule["tau"])[self.G])
            if i is not None:
                cands.append((float(self.T[i]), "RELIABILITY", int(self.j[i])))
        cv = rule.get("conv")
        if cv:
            mk = (self.T >= cv["Tmin"]) & (self.N >= cv["Nmin"]) & (self.L >= cv["Lmin"]) & (self.P >= cv["rho"])
            if cv["P"]:
                mk &= (self.T - self.Timp) >= cv["P"]
            if cv["Q"]:
                mk &= (self.N - self.Nimp) >= cv["Q"]
            i = self._first(mk)
            if i is not None:
                cands.append((float(self.T[i]), "CONVERGENCE", int(self.j[i])))
        c = min(cands, key=lambda x: x[0]) if cands else None
        if cap < T_DEAD and cap < self.end and (c is None or c[0] > cap):
            k = np.searchsorted(self.T, cap, side="right") - 1
            return float(cap), "CAP", int(self.j[k]) if k >= 0 else 0
        if c is not None and c[0] <= self.end:
            return c
        return float(self.end), ("EXHAUSTED" if self.exh else "DEADLINE"), len(self.inc) - 1


def evaluate(roots, rule):
    out = []
    for R in roots:
        t, why, k = R.stop(rule)
        out.append({"root": R.rid, "t": round(t, 3), "why": why, "lab": R.lab[k], "fin": R.final_lab, "m": R.m[k], "k": k,
                    "is_final": k == len(R.inc) - 1, "idle_after_last_improvement": round(t - R.inc[k][0], 3), "t_found": R.inc[k][0]})
    return out


WHY = ("RELIABILITY", "CONVERGENCE", "CAP", "DEADLINE", "EXHAUSTED")


def metrics(rows, detail=False):
    n = len(rows)
    pes = np.array([1 if r["lab"] == 1 else 0 for r in rows]); opt = np.array([0 if r["lab"] == 0 else 1 for r in rows])
    fin = np.array([1 if r["fin"] == 1 else 0 for r in rows])
    W = np.array([r["t"] for r in rows])
    rel = [r for r in rows if r["why"] == "RELIABILITY"]; cvg = [r for r in rows if r["why"] == "CONVERGENCE"]
    M = {"n": n, "succ_pes": int(pes.sum()), "succ_opt": int(opt.sum()), "budget_final_succ": int(fin.sum()),
         "loss": int(((fin == 1) & (pes == 0)).sum()), "loss_known": int(sum(1 for r in rows if r["fin"] == 1 and r["lab"] == 0)),
         "rescue": int(((fin == 0) & (pes == 1)).sum()), "unknown": sum(r["lab"] is None for r in rows),
         "rel_stops": len(rel), "rel_fail_pes": sum(1 for r in rel if r["lab"] != 1), "rel_fail_known": sum(1 for r in rel if r["lab"] == 0),
         "rel_fail_rate": round(sum(1 for r in rel if r["lab"] != 1) / len(rel), 4) if rel else 0.0,
         "conv_stops": len(cvg), "conv_succ_pes": sum(1 for r in cvg if r["lab"] == 1),
         "why": {w: sum(r["why"] == w for r in rows) for w in WHY},
         "wall_mean": round(float(W.mean()), 2), "wall_median": round(float(np.median(W)), 2), "wall_p90": round(float(np.quantile(W, .9)), 2),
         "wall_sum_h": round(float(W.sum()) / 3600, 3)}
    if detail:
        M["returned_m"] = dict(sorted(collections.Counter(r["m"] for r in rows).items()))
        M["succ_by_returned_m"] = {g: [int(sum(1 for r in rows if gidx(r["m"]) == gi and r["lab"] == 1)), int(sum(1 for r in rows if gidx(r["m"]) == gi and r["lab"] is None)),
                                       int(sum(1 for r in rows if gidx(r["m"]) == gi))] for gi, g in enumerate(GROUPS)}
        M["succ_by_why"] = {w: [sum(1 for r in rows if r["why"] == w and r["lab"] == 1), sum(1 for r in rows if r["why"] == w and r["lab"] is None),
                                sum(1 for r in rows if r["why"] == w)] for w in WHY}
        M["idle_after_last_improvement"] = {"median": round(float(np.median([r["idle_after_last_improvement"] for r in rows])), 2),
                                            "mean": round(float(np.mean([r["idle_after_last_improvement"] for r in rows])), 2),
                                            "p90": round(float(np.quantile([r["idle_after_last_improvement"] for r in rows], .9)), 2)}
        M["premature_stop_failures"] = [{"root": r["root"], "t": r["t"], "why": r["why"], "m": r["m"], "lab": r["lab"]} for r in rows if r["fin"] == 1 and r["lab"] != 1]
    return M


# ------------------------------------------------------------------ matrix form for exhaustive / LORO selection
def matrix(roots, rules):
    C, n = len(rules), len(roots)
    T = np.zeros((C, n)); L = np.zeros((C, n), int); RS = np.zeros((C, n), bool); NC = np.zeros(C, int)
    for c, rule in enumerate(rules):
        NC[c] = (rule.get("tau") is not None and any(math.isfinite(x) and x != TAU0 for x in rule["tau"])) + bool(rule.get("conv"))
        for i, R in enumerate(roots):
            t, why, k = R.stop(rule)
            T[c, i], L[c, i], RS[c, i] = t, 1 if R.lab[k] == 1 else 0, why == "RELIABILITY"
    F = np.array([1 if R.final_lab == 1 else 0 for R in roots])
    return T, L, RS, F, NC


def select(MX, keep):
    T, L, RS, F, NC = MX
    n = int(keep.sum()); k = keep[None, :]
    loss = ((F[None, :] == 1) & (L == 0) & k).sum(1)
    nrs = (RS & k).sum(1); frs = (RS & (L == 0) & k).sum(1)
    rate = np.where(nrs > 0, frs / np.maximum(nrs, 1), 0.0)
    ok = np.flatnonzero((loss <= max(1, int(0.01 * n))) & (rate <= 0.05))
    if not len(ok):
        return None
    wm = (T * k).sum(1) / n
    return int(min(ok, key=lambda c: (round(wm[c], 9), float(np.median(T[c, keep])), NC[c], c)))


def main():
    OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
    LAB_DEV = labels([AD / "pilot/phys.jsonl", AD / "ext/phys_ext.jsonl", R11 / "reports/stage1/phys.jsonl", R11 / "reports/stage1/phys_ext.jsonl"])
    DEV = [Root(r, LAB_DEV) for nm in ("pilot", "stage1") for r in json.load(gzip.open(TL / f"{nm}.json.gz", "rt")) if r["decision"] == "REPAIR" and r["inc"]]
    n = len(DEV)
    S = {"what": "R13 Phase A trace replay (read-only)", "gcal_coef": [A0, BE, BM, B6], "tau0": TAU0,
         "grids": {"tau": [str(t) for t in TAUS], "conv": {"P": [0, 15, 30, 60], "Q": [0, 256, 512, 1024, 2048], "Tmin": [0, 20], "Nmin": [0, 512],
                                                            "Lmin": [0, 64, 256], "rho": [0, .3, .5]}},
         "dev": {"n": n, "label_keys": len(LAB_DEV), "incumbents": sum(len(R.inc) for R in DEV), "labelled": sum(x is not None for R in DEV for x in R.lab),
                 "budget_final_succ": sum(R.final_lab == 1 for R in DEV), "deadline_runs": sum(not R.exh for R in DEV),
                 "H_eff>=5": sum(R.H >= 5 for R in DEV), "final_m>=5": sum(R.m[-1] >= 5 for R in DEV),
                 "by_cohort": dict(collections.Counter(R.coh for R in DEV))}}
    REF = {"S0 fixed budget 295 s": {}, "S0@180": {"cap": 180}, "S0@120": {"cap": 120}, "S0@60": {"cap": 60}, "S0@30": {"cap": 30},
           "S1 tau .8 checkpoint grid (as deployed)": {"grid": TAU0}, "S1d tau .8 dense": {"tau": [TAU0] * 4}}
    # ---------------- S2 (tau_<=3 fixed .8) and S2-free
    R2 = [{"tau": [TAU0, a, b, c]} for a, b, c in itertools.product(TAUS, repeat=3)]
    R2f = [{"tau": list(t)} for t in itertools.product(TAUS, repeat=4)]
    M2, M2f = matrix(DEV, R2), matrix(DEV, R2f)
    allk = np.ones(n, bool)
    c2, c2f = select(M2, allk), select(M2f, allk)
    S2, S2f = R2[c2], R2f[c2f]
    # ---------------- S3 / S4 convergence grids
    R3 = [{"tau": [TAU0] * 4, "conv": cv} for cv in CONV]
    M3 = matrix(DEV, R3); c3 = select(M3, allk)
    R4 = [{"tau": S2["tau"], "conv": cv} for cv in CONV]
    M4 = matrix(DEV, R4); c4 = select(M4, allk)
    SEL = {"S2 horizon-aware (tau<=3 fixed)": S2, "S2-free (sensitivity)": S2f,
           "S3 S1d + convergence": R3[c3] if c3 is not None else None, "S4 S2 + convergence": R4[c4] if c4 is not None else None}
    S["selected"] = {k: v for k, v in SEL.items()}
    S["selected_eps_E_by_m"] = {k: {m: round(eps_for(v["tau"][gidx(m)], m), 5) for m in range(1, 10)} for k, v in SEL.items() if v}
    # R* = the recommended stage-2 CANDIDATE (not frozen): S3 structure with the hardware-invariant evaluation-count patience.  On DEV it is
    # feasible and within 2 s mean wall of the S3 optimum (time patience P = 15 s), which is not portable across hosts / GPU concurrency
    # (Phase C: per-readout cost varies ~18x across the logged configurations); long-horizon guard L_min = 64 (DEV cost +1 s).
    RSTAR = {"tau": [TAU0] * 4, "conv": dict(P=0, Q=256, Tmin=0, Nmin=512, Lmin=64, rho=0.5)}
    S["R_star"] = RSTAR
    SUP = {}
    for g in range(4):
        SUP[GROUPS[g]] = {}
        for tau in TAUS[:-1]:
            st = []
            for R in DEV:
                i = R._first((R.G == g) & (R.P >= tau))
                if i is not None:
                    st.append(R.lab[int(R.j[i])])
            SUP[GROUPS[g]][str(tau)] = [len(st), sum(1 for x in st if x != 1)]
    S["dev_reliability_support_by_group"] = SUP                         # [stops, failures] if only that group could stop
    ALL = {**REF, **{k: v for k, v in SEL.items() if v}, "R* candidate (S3 form, eval-count patience)": RSTAR}
    S["dev_results"] = {k: metrics(evaluate(DEV, v), detail=True) for k, v in ALL.items()}
    # ---------------- LORO
    loro = collections.defaultdict(list)
    tau_folds = collections.Counter()
    for i in range(n):
        keep = allk.copy(); keep[i] = False
        for nm, MX, RR in (("S2", M2, R2), ("S2-free", M2f, R2f), ("S3", M3, R3)):
            c = select(MX, keep)
            rule = RR[c] if c is not None else {}
            loro[nm].append(evaluate([DEV[i]], rule)[0])
            if nm == "S2":
                tau_folds[json.dumps(rule.get("tau"))] += 1
                s2i = rule
        c = select(matrix(DEV, [{"tau": s2i["tau"], "conv": cv} for cv in CONV]) if json.dumps(s2i["tau"]) != json.dumps(S2["tau"]) else M4, keep)
        loro["S4"].append(evaluate([DEV[i]], {"tau": s2i["tau"], "conv": CONV[c]} if c is not None else s2i)[0])
    S["LORO"] = {k: metrics(v) for k, v in loro.items()}
    S["LORO_S2_tau_folds"] = dict(tau_folds)
    # ---------------- DEV Pareto clouds (for plots)
    def cloud(MX, RR):
        T, L, RS, F, _ = MX
        return [[round(float(T[c].mean()), 2), int(L[c].sum()), bool(select((T[c:c + 1], L[c:c + 1], RS[c:c + 1], F, np.zeros(1, int)), allk) is not None)] for c in range(len(RR))]
    S["dev_cloud"] = {"S2": cloud(M2, R2), "S2-free": cloud(M2f, R2f), "S3": cloud(M3, R3), "S4": cloud(M4, R4)}
    # convergence sensitivity (S3 family): best feasible / best overall per (P, Q)
    sens = []
    for c, cv in enumerate(CONV):
        T, L, RS, F, _ = M3
        sens.append({**cv, "succ": int(L[c].sum()), "loss": int(((F == 1) & (L[c] == 0)).sum()), "wall_mean": round(float(T[c].mean()), 2)})
    S["dev_S3_grid"] = sens
    # ---------------- comp99 descriptive (frozen selections; nothing selected here)
    LAB_C = labels([R11 / "reports/a3_mixed/budget/phys.jsonl", R11 / "reports/a3_mixed/online/phys.jsonl"])
    C99 = [Root(r, LAB_C) for r in json.load(gzip.open(TL / "comp99_budget.json.gz", "rt")) if r["decision"] == "REPAIR" and r["inc"]]
    reg = {r["root_id"]: r["stratum"] for r in jl(REG) if r["cohort"] == "BENCH_COMP"}
    S["comp99"] = {"n": len(C99), "incumbents": sum(len(R.inc) for R in C99), "labelled": sum(x is not None for R in C99 for x in R.lab),
                   "unlabelled_incumbents": sum(x is None for R in C99 for x in R.lab), "budget_final_succ": sum(R.final_lab == 1 for R in C99),
                   "note": "dev-exposed; budget-only GA-MCTS path of R11 A3 (R10 models, H_max 12, floor on, 10 planners/GPU); descriptive only"}
    S["comp99_results"] = {}
    for k, v in ALL.items():
        rows = evaluate(C99, v)
        M = metrics(rows, detail=True)
        M["by_stratum"] = {s: metrics([r for r in rows if reg.get(r["root"]) == s]) for s in ("L4", "L5")}
        S["comp99_results"][k] = M
    T3, L3, _, F3, _ = matrix(C99, R3)
    S["comp99_cloud_S3_descriptive"] = [[round(float(T3[c].mean()), 2), int(L3[c].sum())] for c in range(len(R3))]
    # verification load: every distinct unlabelled incumbent of the comp99 budget path (makes ANY truncation rule fully labelled)
    vl = sorted({key(R.rid, x[4], x[5]) for R in C99 for x, l in zip(R.inc, R.lab) if l is None})
    S["comp99_verification_load"] = {"all_unlabelled_incumbents": len(vl), "roots": len({k.split("|")[1] for k in vl}),
                                     "returned_unlabelled_by_rule": {k: v["unknown"] for k, v in S["comp99_results"].items()}}
    Path(OUT / "comp99_unlabelled_incumbent_keys.json").write_text(json.dumps(vl, indent=0))
    Path(OUT / "phaseA_replay.json").write_text(json.dumps(S, indent=1, default=str))
    for k in ("dev", "selected", "LORO", "LORO_S2_tau_folds", "comp99", "comp99_verification_load"):
        print(k, json.dumps(S[k], default=str)[:900])
    for k, v in S["dev_results"].items():
        print("DEV", k, {x: v[x] for x in ("succ_pes", "loss", "rescue", "rel_stops", "rel_fail_pes", "conv_stops", "wall_mean", "wall_median", "wall_p90")}, v["why"])
    for k, v in S["comp99_results"].items():
        print("C99", k, {x: v[x] for x in ("succ_pes", "succ_opt", "unknown", "loss_known", "rel_stops", "rel_fail_known", "conv_stops", "wall_mean", "wall_median")}, v["why"])


if __name__ == "__main__":
    main()
