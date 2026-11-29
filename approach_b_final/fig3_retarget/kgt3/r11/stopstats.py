#!/usr/bin/env python3
"""R11 Stage-1 exploratory stopping statistics (Amendment 1 items 5-7), corrected search only (pwfix, exact DP <= 8).  EXPLORATORY: STOP_DEV
(VAL bucket = model-selection exposed; DEV = outcome exposed).  Nothing here is a frozen policy.
    $PY3D stopstats.py OUT.json DIR1:PRIVATE1 [DIR2:PRIVATE2 ...]
Units: every statistic is root-clustered: leave-one-ROOT-out (LORO) fitting for calibration comparisons; counts give roots and items.
(A) Global complete-repair reliability over distinct verified incumbents: LORO logistic models
    M0 logit(exp(-E))-free intercept-only, M1 g(-E), M2 g(-E, m), M3 g(-E, m, n_chunks, min chunk pX, log Y_final), compared by LORO log-loss /
    Brier; reliability bins; per-length AUROC; why long candidates fail (chunk pX / Y / E by m and outcome).
(B) Sequential acceptance on ONE path (valid truncations for PURE stop rules): at each predeclared time checkpoint the incumbent's LORO
    calibrated reliability p; rule 'stop at the first checkpoint with p >= tau' (tau grid) -> coverage, accepted-failure risk (roots),
    success vs budget-only final, time saved; reliability+continuation: additionally require no incumbent change in the last block.
    Off-policy caveat: rules that change search order are NOT evaluated here.
(C) REC local: temporary no-op y0 calibration vs physical Y0 (LORO logistic on logit y0), group usefulness (Y0=0 -> X=1, Y_C=1) vs dY / pY_C /
    p11 / pX AUROC, unnecessary expansion (Y0 = 1 among admitted), rejected-but-useful, newly obstructed; REC-A1 vs REC-PERM final success.
(D) Continuation rescue / harm by checkpoint, per arm, plus NONE / K0 / corrective strata."""
from __future__ import annotations

import collections, json, math, sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent)]
TIMES = ("t1", "t2", "t5", "t10", "t20", "t30", "t60", "t120", "t180", "t300")


def jl(p):
    return [json.loads(l) for l in open(p)] if Path(p).exists() else []


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6); return math.log(p / (1 - p))


def fit_lr(X, y, l2=1e-2, it=50):
    X = np.c_[np.ones(len(X)), X]; w = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + l2 * np.r_[0, w[1:]]
        H = X.T @ (X * (p * (1 - p))[:, None]) + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)])
        w -= np.linalg.solve(H + 1e-9 * np.eye(len(w)), g)
    return w


def pred(w, X):
    return 1 / (1 + np.exp(-(np.c_[np.ones(len(X)), X] @ w)))


def loro(rows, feats, groups):
    """leave-one-root-out predictions."""
    y = np.array([r["y"] for r in rows], float); out = np.zeros(len(rows))
    G = np.array(groups)
    for g in sorted(set(groups)):
        tr, te = G != g, G == g
        X = np.array([[f(r) for f in feats] for r in rows]) if feats else np.zeros((len(rows), 0))
        if feats:
            w = fit_lr(X[tr], y[tr]); out[te] = pred(w, X[te])
        else:
            out[te] = y[tr].mean()
    ll = -np.mean(y * np.log(np.clip(out, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - out, 1e-6, 1)))
    return out, {"logloss": round(float(ll), 4), "brier": round(float(np.mean((out - y) ** 2)), 4)}


def auroc(pos, neg):
    if not pos or not neg:
        return None
    return round(sum((a > b) + 0.5 * (a == b) for a in pos for b in neg) / (len(pos) * len(neg)), 3)


def bins(p, y, edges=(0, .2, .4, .6, .8, .9, .95, 1.0001)):
    return [{"bin": [a, round(b, 2)], "n": int(((p >= a) & (p < b)).sum()), "succ": int(y[(p >= a) & (p < b)].sum())} for a, b in zip(edges, edges[1:])]


def load(dirs):
    import guard as GD
    R = []
    for d, pv in dirs:
        d = Path(d); PV = json.loads(Path(pv).read_text())
        tr = {(r["root_id"], r["arm"]): r for f in sorted(d.glob("trace_*.jsonl")) for r in jl(f)}
        sel = json.loads((d / "selection.json").read_text())
        ph = {r["key"]: r for f in sorted(d.glob("phys*.jsonl")) if "local" not in f.name for r in jl(f) if not r.get("censored")}
        loc_j = json.loads((d / "jobs_local.json").read_text()) if (d / "jobs_local.json").exists() else []
        loc_r = {r["key"]: r for f in sorted(d.glob("phys_local*.jsonl")) for r in jl(f) if not r.get("censored")}
        cps = {(c["root_id"], c["arm"]): c["points"] for c in jl(d / "CHECKPOINTS.jsonl")}
        ext = Path(str(d) + "/../ext/phys_ext.jsonl")                       # pilot plans > 6 relocations, verified post-seal under R11_EXT_12
        if ext.exists():
            for r in jl(ext):
                if r["key"].startswith("EXTGT6|"):
                    ph["R11P|" + r["key"][len("EXTGT6|"):]] = r
            for s_ in sel:
                if s_["status"].startswith("UNVERIFIABLE") and s_.get("seq"):
                    b, t = [], 0
                    for g in s_["partition"]:
                        t += g; b.append(t)
                    k = f"R11P|{s_['root_id']}|{json.dumps(s_['seq'])}|{json.dumps(b)}"
                    if k in ph:
                        s_["job"] = k; s_["status"] = "EXT_VERIFIED_POST_SEAL"
        R.append({"dir": str(d), "PV": PV, "tr": tr, "sel": sel, "ph": ph, "cps": cps, "loc_j": loc_j, "loc_r": loc_r, "GD": GD})
    return R


def succ(r):
    return (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1


def main(out, *specs):
    import split_audit as SA
    _, ix = SA.load()
    D = load([s.split(":") for s in specs])
    kl = lambda rid: (str(ix[rid]["K_legacy"]) if rid in ix and ix[rid]["partition"] == "VAL" else "DEV")  # noqa: E731
    # ---------------------------------------------------------------- (A) distinct verified incumbents with features
    items, status = {}, {}
    for B in D:
        for s in B["sel"]:
            if s.get("job") in B["ph"]:
                status[(s["root_id"], s["arm"], s["point"])] = succ(B["ph"][s["job"]])
        for (rid, arm), pts in B["cps"].items():
            ev = B["tr"][(rid, arm)]["events"] or []
            feats = {}
            for e in ev:
                if e["type"] == "eval" and e.get("seq"):
                    feats[json.dumps([e["seq"], e["partition"]])] = e
            for p in pts:
                k = (rid, arm, p["point"])
                if p["decision"] != "REPAIR" or k not in status or p["E"] is None:
                    continue
                f = feats.get(json.dumps([p["seq"], p["partition"]]), {})
                key = (rid, json.dumps(p["seq"]), json.dumps(p["partition"]))
                items[key] = {"root": rid, "E": p["E"], "m": p["m"], "nc": len(p["partition"]), "y": int(status[k]), "minpx": f.get("min_px"),
                              "yg": f.get("y_global"), "stratum": kl(rid)}
    I = list(items.values())
    roots = [r["root"] for r in I]
    y = np.array([r["y"] for r in I], float)
    A = {"n_items": len(I), "n_roots": len(set(roots)), "succ": int(y.sum())}
    lE = lambda r: math.log(r["E"] + 1e-3)                                  # monotone transform of the energy (exp(-E) is compressed near 1)
    models = {"M0_intercept": [], "M1_E": [lE], "M2_E_m": [lE, lambda r: r["m"], lambda r: float(r["m"] >= 6)],
              "M3_E_m_chunks": [lE, lambda r: r["m"], lambda r: float(r["m"] >= 6), lambda r: r["nc"], lambda r: logit(r["minpx"] if r["minpx"] is not None else 0.5)]}
    P = {}
    for k, fs in models.items():
        P[k], A[k] = loro(I, fs, roots)
    for k in ("M1_E", "M2_E_m"):
        A[k]["bins"] = bins(P[k], y)
    A["auroc_negE_by_m"] = {m: auroc([-r["E"] for r in I if r["m"] == m and r["y"]], [-r["E"] for r in I if r["m"] == m and not r["y"]]) for m in sorted({r["m"] for r in I})}
    A["by_m"] = {m: {"n": sum(r["m"] == m for r in I), "succ": sum(r["y"] for r in I if r["m"] == m),
                     "E_median_succ": float(np.median([r["E"] for r in I if r["m"] == m and r["y"]])) if any(r["m"] == m and r["y"] for r in I) else None,
                     "E_median_fail": float(np.median([r["E"] for r in I if r["m"] == m and not r["y"]])) if any(r["m"] == m and not r["y"] for r in I) else None,
                     "minpx_median": float(np.median([r["minpx"] for r in I if r["m"] == m and r["minpx"] is not None])) if any(r["m"] == m and r["minpx"] is not None for r in I) else None}
                 for m in sorted({r["m"] for r in I})}
    cal = {key: P["M2_E_m"][i] for i, key in enumerate(items)}
    # ---------------------------------------------------------------- (B) sequential acceptance on one path
    seqres = {}
    for B in D:
        for (rid, arm), pts in B["cps"].items():
            seqres.setdefault(arm, []).append((rid, B, pts))
    Bres = {}
    for arm, L in seqres.items():
        res = {}
        for tau in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
            for cont in (False, True):
                acc = fail = cov = loss = gain = 0; saved = []
                for rid, B, pts in L:
                    pd_ = {p["point"]: p for p in pts}
                    fin = pd_.get("final"); fk = (rid, arm, "final")
                    if fin is None or fin["decision"] != "REPAIR":
                        continue
                    fs = status.get(fk)
                    prev = None; stopped = None
                    for t in TIMES:
                        p = pd_.get(t)
                        if p is None or p["decision"] != "REPAIR":
                            prev = None; continue
                        key = (rid, json.dumps(p["seq"]), json.dumps(p["partition"]))
                        c = cal.get(key)
                        same = prev == key
                        if c is not None and c >= tau and (not cont or same):
                            stopped = (t, key); break
                        prev = key
                    if stopped:
                        cov += 1; acc += 1
                        s = items[stopped[1]]["y"]
                        fail += (1 - s); loss += int(bool(fs) and not s); gain += int(s and not fs)
                        saved.append(max(0.0, B["tr"][(rid, arm)]["plan"]["wall_s"] - float(stopped[0][1:])))
                n = sum(1 for rid, B, pts in L if {p["point"]: p for p in pts}.get("final", {}).get("decision") == "REPAIR")
                res[f"tau{tau}{'_cont' if cont else ''}"] = {"roots": n, "accepted": acc, "accepted_fail": fail, "coverage": round(acc / n, 3) if n else None,
                                                             "loss_vs_final": loss, "gain_vs_final": gain, "median_time_saved_s": float(np.median(saved)) if saved else 0.0}
        Bres[arm] = res
    # ---------------------------------------------------------------- (C) REC local
    GD = D[0]["GD"]
    b = lambda o: 1 if o == "SUCCESS" else (0 if o in ("CERTIFIED_INFEASIBLE", "BUDGET_NO_PLAN", "OPERATIONAL_FAILURE") else None)  # noqa: E731
    y0rows, grows = [], []
    for B in D:
        y0 = {}
        for j in B["loc_j"]:
            if j["kind"] == "Y_TARGET" and j["key"] in B["loc_r"]:
                v = b(GD.outcome(B["loc_r"][j["key"]], "Y"))
                if v is not None and j["y0_model"] is not None:
                    y0[(j["root_id"], j["scene"])] = v; y0rows.append({"root": j["root_id"], "y0m": j["y0_model"], "y": v, "depth": j["depth"]})
        for j in B["loc_j"]:
            if j["kind"] == "X_CHUNKED" and j["key"] in B["loc_r"]:
                r = B["loc_r"][j["key"]]; X = b(GD.outcome(r, "X")); YC = b(GD.outcome(r, "Y")) if r.get("Y") else None
                grows.append({"root": j["root_id"], "tag": j["group_tag"], "Y0": y0.get((j["root_id"], j["scene"])), "X": X, "YC": YC, **j["model"]})
    C = {"n_y0": len(y0rows), "n_groups": len(grows)}
    if y0rows:
        yy = np.array([r["y"] for r in y0rows], float)
        praw = np.array([r["y0m"] for r in y0rows])
        pc, C["y0_calibrated_LORO"] = loro(y0rows, [lambda r: logit(r["y0m"])], [r["root"] for r in y0rows])
        C["y0_raw"] = {"logloss": round(float(-np.mean(yy * np.log(np.clip(praw, 1e-6, 1)) + (1 - yy) * np.log(np.clip(1 - praw, 1e-6, 1)))), 4),
                       "brier": round(float(np.mean((praw - yy) ** 2)), 4), "auroc": auroc([r["y0m"] for r in y0rows if r["y"]], [r["y0m"] for r in y0rows if not r["y"]])}
        C["y0_raw_bins"] = bins(praw, yy); C["y0_cal_bins"] = bins(pc, yy)
    useful = [g for g in grows if g["Y0"] == 0 and g["X"] == 1 and g["YC"] == 1]
    blocked = [g for g in grows if g["Y0"] == 0 and g["X"] is not None and g["YC"] is not None]
    C["enabling_given_blocked_parent"] = {"n_blocked": len(blocked), "useful": len(useful),
                                          "auroc_vs_useful": {k: auroc([g[k] for g in blocked if g in useful], [g[k] for g in blocked if g not in useful]) for k in ("dY", "py", "p11", "px")},
                                          "useful_dY": sorted(round(g["dY"], 3) for g in useful), "useful_rejected": sum(1 for g in useful if not g["admitted"]),
                                          "useful_rejected_dY_le_0.10": sum(1 for g in useful if not g["admitted"] and g["dY"] < 0.10)}
    adm = [g for g in grows if g["admitted"]]
    C["admitted"] = {"n": len(adm), "parent_already_feasible_Y0_1": sum(g["Y0"] == 1 for g in adm), "group_X_fail": sum(g["X"] == 0 for g in adm),
                     "newly_obstructed_1to0": sum(g["Y0"] == 1 and g["X"] == 1 and g["YC"] == 0 for g in adm)}
    fin = collections.Counter()
    for B in D:
        for (rid, arm), pts in B["cps"].items():
            if arm.startswith("REC"):
                fin[(rid, arm)] = status.get((rid, arm, "final"), False)
    rs = sorted({r for r, _ in fin})
    C["recA1_vs_recPERM_final"] = {"A1": sum(fin[(r, "REC-A1")] for r in rs), "PERM": sum(fin[(r, "REC-PERM")] for r in rs),
                                   "PERM_only": sum(fin[(r, "REC-PERM")] and not fin[(r, "REC-A1")] for r in rs), "A1_only": sum(fin[(r, "REC-A1")] and not fin[(r, "REC-PERM")] for r in rs)}
    # ---------------------------------------------------------------- (D) continuation rescue / harm + strata
    Dres = {}
    for arm, L in seqres.items():
        c = collections.Counter(); strat = collections.Counter()
        for rid, B, pts in L:
            pd_ = {p["point"]: p for p in pts}
            fs = status.get((rid, arm, "final"))
            noop = pd_.get("final", {}).get("decision") == "NOOP"
            strat[(kl(rid), "NOOP" if noop else ("S" if fs else "F"))] += 1
            for t in TIMES:
                if t in pd_:
                    s = status.get((rid, arm, t))
                    if s is not None and fs is not None:
                        c[(t, "S" if s else "F", "S" if fs else "F")] += 1
        Dres[arm] = {"now_vs_final": {f"{t}:{a}->{b_}": n for (t, a, b_), n in sorted(c.items())}, "strata_final": {f"{k}:{o}": n for (k, o), n in sorted(strat.items())}}
    res = {"label": "EXPLORATORY Stage-1 stopping statistics (corrected search; STOP_DEV, exposed); not a policy result", "A_global_reliability": A,
           "B_sequential_acceptance_same_path": Bres, "C_rec_local": C, "D_continuation": Dres}
    Path(out).write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({"A": {k: A[k] for k in ("n_items", "n_roots", "succ", "M0_intercept", "M1_E", "M2_E_m", "M3_E_m_chunks", "auroc_negE_by_m")},
                      "C": {k: C.get(k) for k in ("y0_raw", "y0_calibrated_LORO", "enabling_given_blocked_parent", "admitted", "recA1_vs_recPERM_final")}}, indent=1, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:])
