#!/usr/bin/env python3
"""R13 E2: stopping-rule SELECTION on DEV (R11 pilot + Stage 1, 124 REPAIR roots) + STOP_CAL_SELECT (R13 E2 traces) and the freeze.
Predeclared (stage-1 report §1/§2 + this docstring, written before looking at any CAL_SELECT label):
  * selection rule unchanged from replay.py: feasible <=> (C1) loss vs the same trace's budget-only final <= max(1, floor(1 % of roots)),
    (C2) reliability-stop failure rate <= 5 %; objective = min mean wall, ties -> median -> fewer components.
  * unresolved verifications (job submitted, no ledger row yet) = UNKNOWN = non-success (pessimistic) for C1 / C2; the optimistic count is
    reported, and the selection is repeated with UNKNOWN = success as a sensitivity (frozen rule = the pessimistic one).
  * the FINAL candidate family is host-invariant: reliability thresholds + evaluation-count patience (P = 0); the combined DEV mixes
    Blackwell-GPU (pilot / Stage 1) and laptop-CPU (CAL_SELECT) wall clocks, so time patience is reported but not frozen.
  * DEVIATION (declared after the first run, before any rule was frozen): on the combined set the predeclared S2 family (tau_<=3 fixed
    at 0.8) and even the current S1 rule are INFEASIBLE (CAL_SELECT: 7/64 known failures among m<=3 stops at tau .8, 6/28 at m=4).
    The directive allows changing the short-horizon behaviour when development evidence supports it, so the candidate set is widened to
    S2f (all tau_g free, incl. never), S4f = S2f + evaluation-count convergence, and C-only (no reliability stop, convergence only);
    the selection rule itself is unchanged.  If nothing is feasible, the recommendation is budget-only (S0), as in R11_POLICY_OBJECTIVES.
  * adoption gate: LORO (leave-one-root-out re-selection of the whole procedure) loss <= 1 % of combined roots AND LORO reliability-stop
    failure <= 5 %; otherwise the recommendation stays S1 (current rule) and nothing is adopted.
    python select_r13.py LABELS.json OUTDIR"""
import collections, gzip, itertools, json, math, sys
from pathlib import Path
import numpy as np
import replay as RP

LABELS, OUT = sys.argv[1], Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
LAP = Path("/home/naren/kgt3_runs/r13/lap")
G = json.load(open(LABELS))


def build(optimistic=False):
    LAB_DEV = RP.labels([RP.AD / "pilot/phys.jsonl", RP.AD / "ext/phys_ext.jsonl", RP.R11 / "reports/stage1/phys.jsonl", RP.R11 / "reports/stage1/phys_ext.jsonl"])
    DEV = [RP.Root(r, LAB_DEV) for nm in ("pilot", "stage1") for r in json.load(gzip.open(RP.TL / f"{nm}.json.gz", "rt")) if r["decision"] == "REPAIR" and r["inc"]]
    LAB_CS = {k: v["y"] for k, v in G.items()}
    CS = [RP.Root(r, LAB_CS) for r in json.load(gzip.open(LAP / "tl/calsel_s0.json.gz", "rt")) if r["decision"] == "REPAIR" and r["inc"]]
    if optimistic:
        for R in DEV + CS:
            R.lab = [1 if x is None else x for x in R.lab]; R.final_lab = R.lab[-1]
    return DEV, CS


INF = math.inf
CONVQ = [c for c in RP.CONV if c["P"] == 0]


def families(D):
    n = len(D); allk = np.ones(n, bool)
    pick = lambda RR, M: (RR[c] if (c := RP.select(M, allk)) is not None else None)  # noqa: E731
    R2 = [{"tau": [RP.TAU0, a, b, c]} for a, b, c in itertools.product(RP.TAUS, repeat=3)]; M2 = RP.matrix(D, R2)
    R2f = [{"tau": list(t)} for t in itertools.product(RP.TAUS, repeat=4)]; M2f = RP.matrix(D, R2f)
    R3 = [{"tau": [RP.TAU0] * 4, "conv": cv} for cv in CONVQ]; M3 = RP.matrix(D, R3)
    RC = [{"tau": [INF] * 4, "conv": cv} for cv in CONVQ]; MC = RP.matrix(D, RC)
    S2f = pick(R2f, M2f)
    R4 = [{"tau": (S2f or {"tau": [INF] * 4})["tau"], "conv": cv} for cv in CONVQ]; M4 = RP.matrix(D, R4)
    R3t = [{"tau": [RP.TAU0] * 4, "conv": cv} for cv in RP.CONV]; M3t = RP.matrix(D, R3t)
    sel = {"S2 (tau<=3 fixed .8; predeclared)": pick(R2, M2), "S2f (all tau free)": S2f, "S3q (S1d + eval-count convergence)": pick(R3, M3),
           "S4f (S2f + eval-count convergence)": pick(R4, M4), "C-only (eval-count convergence, no reliability stop)": pick(RC, MC),
           "S3 incl. time patience (report only)": pick(R3t, M3t)}
    return sel, {"S2f": (R2f, M2f), "S4f": (R4, M4), "C-only": (RC, MC), "S3q": (R3, M3)}


def main():
    D0, C0 = build()
    D = D0 + C0; n = len(D); allk = np.ones(n, bool)
    S = {"n": {"DEV": len(D0), "CAL_SELECT": len(C0), "combined": n},
         "labels": {"CAL_SELECT_incumbents": sum(len(R.inc) for R in C0), "labelled": sum(x is not None for R in C0 for x in R.lab),
                    "final_succ": sum(R.final_lab == 1 for R in C0), "final_unknown": sum(R.final_lab is None for R in C0)}}
    sel, MX = families(D)
    # final family choice among host-invariant candidates (S2, S3q, S4q): predeclared objective
    cand = {k: v for k, v in sel.items() if v and "report only" not in k}
    res = {k: RP.metrics(RP.evaluate(D, v), detail=True) for k, v in cand.items()}
    S["selected"] = sel
    if cand:
        FIN = min(cand, key=lambda k: (res[k]["wall_mean"], res[k]["wall_median"], (cand[k].get("conv") is not None) + any(math.isfinite(x) and x != RP.TAU0 for x in cand[k].get("tau") or [])))
        S["final_family"] = FIN; S["final_rule"] = cand[FIN]
    else:
        FIN = None; S["final_family"] = "NONE FEASIBLE -> S0 budget-only"; S["final_rule"] = {}
    REF = {"S0 fixed budget 295 s": {}, "S0@120": {"cap": 120}, "S0@60": {"cap": 60}, "S1 tau .8 checkpoint grid (as deployed)": {"grid": RP.TAU0}, "S1d tau .8 dense": {"tau": [RP.TAU0] * 4},
           "R* (stage-1 candidate)": {"tau": [RP.TAU0] * 4, "conv": dict(P=0, Q=256, Tmin=0, Nmin=512, Lmin=64, rho=0.5)}}
    ALL = {**REF, **{k: v for k, v in sel.items() if v}}
    for nm, P in (("combined", D), ("DEV", D0), ("CAL_SELECT", C0)):
        S[f"results_{nm}"] = {k: RP.metrics(RP.evaluate(P, v), detail=(nm == "combined")) for k, v in ALL.items()}
    # LORO of the full selection procedure (fold-wise re-selection; infeasible fold -> budget-only for the held-out root)
    loro = collections.defaultdict(list)
    R2f, M2f = MX["S2f"]; RC, MC = MX["C-only"]; R3, M3 = MX["S3q"]
    for i in range(n):
        keep = allk.copy(); keep[i] = False
        c = RP.select(M2f, keep); s2 = R2f[c] if c is not None else {}
        loro["S2f"].append(RP.evaluate([D[i]], s2)[0])
        c = RP.select(MC, keep); loro["C-only"].append(RP.evaluate([D[i]], RC[c] if c is not None else {})[0])
        c = RP.select(M3, keep); loro["S3q"].append(RP.evaluate([D[i]], R3[c] if c is not None else {})[0])
        if FIN and FIN.startswith("S4f"):
            R4i = [{"tau": (s2 or {"tau": [INF] * 4})["tau"], "conv": cv} for cv in CONVQ]
            c = RP.select(RP.matrix(D, R4i), keep)
            loro["S4f"].append(RP.evaluate([D[i]], R4i[c] if c is not None else s2)[0])
    S["LORO"] = {k: RP.metrics(v) for k, v in loro.items()}
    key = FIN.split(" ")[0] if FIN else None
    L = S["LORO"].get(key) if key else None
    S["gate"] = {"family": key, "loro_loss": L and L["loss"], "limit_loss": max(1, int(0.01 * n)), "loro_rel_fail_rate": L and L["rel_fail_rate"],
                 "PASS": bool(L) and L["loss"] <= max(1, int(0.01 * n)) and L["rel_fail_rate"] <= 0.05}
    # optimistic sensitivity
    Do, Co = build(optimistic=True)
    so, _ = families(Do + Co)
    so = {k: v for k, v in so.items()}
    S["sensitivity_optimistic_selection"] = so
    S["support_by_group_combined"] = {RP.GROUPS[g]: {str(t): [sum(1 for R in D if R._first((R.G == g) & (R.P >= t)) is not None),
                                                             sum(1 for R in D if (i := R._first((R.G == g) & (R.P >= t))) is not None and R.lab[int(R.j[i])] != 1)]
                                                       for t in RP.TAUS[:-1]} for g in range(4)}
    (OUT / "E2_SELECTION.json").write_text(json.dumps(S, indent=1, default=str))
    print(json.dumps({k: S[k] for k in ("n", "labels", "selected", "final_family", "final_rule", "gate", "sensitivity_optimistic_selection")}, default=str))
    for k, v in S["results_combined"].items():
        print(k, {x: v[x] for x in ("succ_pes", "succ_opt", "loss", "rescue", "rel_stops", "rel_fail_pes", "conv_stops", "wall_mean", "wall_median")})
    print("LORO", {k: {x: v[x] for x in ("succ_pes", "loss", "rel_fail_rate", "wall_mean")} for k, v in S["LORO"].items()})


if __name__ == "__main__":
    main()
