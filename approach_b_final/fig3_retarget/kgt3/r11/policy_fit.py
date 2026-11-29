#!/usr/bin/env python3
"""R11 A3 policy fitting + operating-point selection exactly per R11_POLICY_OBJECTIVES.md (STOP_DEV only) -> R11_POLICY_FREEZE.json.
    $PY3D policy_fit.py OUT.json DIR1:PRIVATE1 [DIR2:PRIVATE2 ...]"""
from __future__ import annotations

import hashlib, json, math, sys, time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stopstats as SS  # noqa: E402

TAUS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
THETAS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
lE = lambda r: math.log(r["E"] + 1e-3)  # noqa: E731
FEATS = {"G-CAL": [lE, lambda r: r["m"], lambda r: float(r["m"] >= 6)], "G-SHORT": [lE]}


def main(out, *specs):
    D = SS.load([s.split(":") for s in specs])
    status, items = {}, {}
    for B in D:
        for s in B["sel"]:
            if s.get("job") in B["ph"]:
                status[(s["root_id"], s["arm"], s["point"])] = SS.succ(B["ph"][s["job"]])
        for (rid, arm), pts in B["cps"].items():
            for p in pts:
                k = (rid, arm, p["point"])
                if p["decision"] == "REPAIR" and k in status and p["E"] is not None:
                    items[(rid, json.dumps(p["seq"]), json.dumps(p["partition"]))] = {"root": rid, "E": p["E"], "m": p["m"], "y": int(status[k])}
    I = list(items.values()); keys = list(items)
    res = {"written_utc": time.strftime("%FT%TZ", time.gmtime()), "data": "STOP_DEV (pilot + Stage 1), corrected search", "n_items": len(I),
           "n_roots": len({r["root"] for r in I}), "objectives": "R11_POLICY_OBJECTIVES.md", "models": {}, "operating_points": {}}
    for name, fs in FEATS.items():
        fit_rows = I if name == "G-CAL" else [r for r in I if r["m"] <= 3]
        X = np.array([[f(r) for f in fs] for r in fit_rows]); y = np.array([r["y"] for r in fit_rows], float)
        w = SS.fit_lr(X, y)
        res["models"][name] = {"features": ["log(E+1e-3)", "m", "m>=6"][:len(fs)], "coef": [float(v) for v in w], "n_fit": len(fit_rows),
                               "fit_support_m": sorted({r["m"] for r in fit_rows})}
        # LORO predictions for all items (G-SHORT: trained on m <= 3 of the other roots, applied to every length)
        G = np.array([r["root"] for r in I]); P = np.zeros(len(I))
        for g in sorted(set(G)):
            tr = [r for r, gg in zip(I, G) if gg != g and (name == "G-CAL" or r["m"] <= 3)]
            ww = SS.fit_lr(np.array([[f(r) for f in fs] for r in tr]), np.array([r["y"] for r in tr], float))
            te = G == g
            P[te] = SS.pred(ww, np.array([[f(r) for f in fs] for r, t in zip(I, te) if t]))
        cal = dict(zip(keys, P))
        for arm in ("GA-MCTS", "REC-A1", "REC-PERM"):
            rows = []
            for tau in TAUS:
                acc = fail = loss = n = 0
                for B in D:
                    for (rid, a), pts in B["cps"].items():
                        if a != arm:
                            continue
                        pd_ = {p["point"]: p for p in pts}
                        if pd_.get("final", {}).get("decision") != "REPAIR":
                            continue
                        n += 1; fs_ = status.get((rid, arm, "final"))
                        for t in SS.TIMES:
                            p = pd_.get(t)
                            if not p or p["decision"] != "REPAIR":
                                continue
                            c = cal.get((rid, json.dumps(p["seq"]), json.dumps(p["partition"])))
                            if c is not None and c >= tau:
                                s = items[(rid, json.dumps(p["seq"]), json.dumps(p["partition"]))]["y"]
                                acc += 1; fail += 1 - s; loss += int(bool(fs_) and not s); break
                rows.append({"tau": tau, "roots": n, "accepted": acc, "accepted_fail": fail, "fail_rate": round(fail / acc, 4) if acc else None,
                             "loss": loss, "loss_rate": round(loss / n, 4) if n else None})
            ok = [r for r in rows if r["accepted"] and r["loss_rate"] <= 0.01 and r["fail_rate"] <= 0.05]
            res["operating_points"][f"{name}|{arm}"] = {"grid": rows, "selected_tau": ok[0]["tau"] if ok else None,
                                                        "decision": "STOP_RULE" if ok else "BUDGET_ONLY_FALLBACK"}
    # REC local sufficiency
    y0rows = []
    for B in D:
        GD = B["GD"]
        for j in B["loc_j"]:
            if j["kind"] == "Y_TARGET" and j["key"] in B["loc_r"] and j["y0_model"] is not None:
                o = GD.outcome(B["loc_r"][j["key"]], "Y")
                v = 1 if o == "SUCCESS" else (0 if o in ("CERTIFIED_INFEASIBLE", "BUDGET_NO_PLAN", "OPERATIONAL_FAILURE") else None)
                if v is not None:
                    y0rows.append({"root": j["root_id"], "y0m": j["y0_model"], "y": v})
    X = np.array([[SS.logit(r["y0m"])] for r in y0rows]); y = np.array([r["y"] for r in y0rows], float)
    w = SS.fit_lr(X, y)
    q, _ = SS.loro(y0rows, [lambda r: SS.logit(r["y0m"])], [r["root"] for r in y0rows])
    grid = []
    for th in THETAS:
        sel = q >= th
        grid.append({"theta": th, "n_sufficient": int(sel.sum()), "false_sufficiency": round(float(1 - y[sel].mean()), 4) if sel.any() else None})
    ok = [g for g in grid if g["n_sufficient"] and g["false_sufficiency"] <= 0.10]
    res["models"]["Y0-CAL"] = {"coef": [float(v) for v in w], "n_fit": len(y0rows), "feature": "logit(y0)"}
    res["operating_points"]["REC-CAL|theta"] = {"grid": grid, "selected_theta": ok[0]["theta"] if ok else 1.0}
    Path(out).write_text(json.dumps(res, indent=1))
    res["sha256"] = hashlib.sha256(json.dumps(res, sort_keys=True).encode()).hexdigest()
    Path(out).write_text(json.dumps(res, indent=1))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "grid"} for k, v in res["operating_points"].items()}, indent=1))
    for k, v in res["operating_points"].items():
        print(k, v["grid"])


if __name__ == "__main__":
    main(*sys.argv[1:])
