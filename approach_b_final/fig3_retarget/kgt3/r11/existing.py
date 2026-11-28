#!/usr/bin/env python3
"""R11.3 exploratory analysis of EXISTING sealed evidence (no new compute; exposed / development data -> never independent validation).
    python existing.py OUT.json
(1) MCTS PoC anytime trajectories (99 exposed roots, GA and GA-MCTS, budgets 5..180 s, verified): success at each budget, transitions
    between consecutive budgets and now->final (rescue F->S, harm S->F), conditional on energy improvement (E_later < E_now) or not,
    and 'later candidate ever successful' oracle; learned-energy vs physical monotonicity.
(2) Energy reliability of verified incumbents: success rate by exp(-E) bin and returned length (pooled over budgets; repeated plans per root
    are NOT independent; descriptive only), AUROC of -E.
(3) R5.3 matched local temporary-target interventions (193 rows, earlier X model): usefulness vs deltaY / pY / p11 / y0, A1 cross-tab, AUROC.
(4) R8C final plans (H3 / FLAT / REC / GA): success by returned length and exp(-E) bin."""
from __future__ import annotations

import collections, json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent
BUD = ("5", "10", "20", "30", "60", "180")


def auroc(pos, neg):
    if not pos or not neg:
        return None
    s = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return round(s / (len(pos) * len(neg)), 3)


def bins(rows, key, edges=(0, .2, .4, .6, .8, .9, .95, 1.0001)):
    out = []
    for lo, hi in zip(edges, edges[1:]):
        S = [r for r in rows if lo <= key(r) < hi]
        out.append({"bin": [lo, round(hi, 3)], "n": len(S), "succ": sum(r["succ"] for r in S), "rate": round(sum(r["succ"] for r in S) / len(S), 3) if S else None})
    return out


def mcts(out):
    d = json.load(open(KG / "mcts_poc/reports/eval/EVAL_RESULTS.json"))
    pr = d["per_root"]
    res = {}
    rel_rows = []
    for arm in ("GA", "GA-MCTS-s0"):
        A = {"succ_by_budget": {b: sum(bool(pr[r].get(f"{arm}@{b}", {}).get("succ")) for r in pr) for b in BUD}}
        tr, nf, cond = collections.Counter(), collections.Counter(), collections.Counter()
        for r in pr:
            v = [pr[r].get(f"{arm}@{b}", {}) for b in BUD]
            s = [bool(x.get("succ")) for x in v]
            E = [x.get("E") for x in v]
            for i in range(len(BUD) - 1):
                tr[f"{BUD[i]}->{BUD[i+1]}:{'S' if s[i] else 'F'}{'S' if s[i+1] else 'F'}"] += 1
                imp = E[i] is not None and E[i + 1] is not None and E[i + 1] < E[i] - 1e-9
                cond[f"{'E_improved' if imp else 'E_same'}:{'S' if s[i] else 'F'}{'S' if s[i+1] else 'F'}"] += 1
                nf[f"{BUD[i]}:{'S' if s[i] else 'F'}->{'S' if s[-1] else 'F'}"] += 1
                anyl = any(s[i + 1:])
                nf[f"{BUD[i]}:{'S' if s[i] else 'F'}->any_later_S={anyl}"] += 1
            for x in v:
                if x.get("E") is not None and x.get("decision") == "REPAIR":
                    rel_rows.append({"arm": arm, "E": x["E"], "m": x.get("L_pred"), "succ": bool(x.get("succ")), "root": r})
        A["transitions_consecutive"] = dict(sorted(tr.items())); A["now_to_final"] = dict(sorted(nf.items())); A["by_energy_change"] = dict(sorted(cond.items()))
        res[arm] = A
    uniq = {(r["root"], r["E"], r["m"]): r for r in rel_rows}.values()          # dedup identical incumbents
    U = list(uniq)
    res["reliability_unique_incumbents"] = {"n": len(U), "roots": len({r["root"] for r in U}), "by_expE": bins(U, lambda r: math.exp(-r["E"])),
                                            "by_len": {m: [sum(r["succ"] for r in U if r["m"] == m), sum(1 for r in U if r["m"] == m)] for m in sorted({r["m"] for r in U})},
                                            "auroc_negE": auroc([-r["E"] for r in U if r["succ"]], [-r["E"] for r in U if not r["succ"]]),
                                            "auroc_negE_by_len": {m: auroc([-r["E"] for r in U if r["succ"] and r["m"] == m], [-r["E"] for r in U if not r["succ"] and r["m"] == m]) for m in sorted({r["m"] for r in U})}}
    out["mcts_poc_anytime"] = res


def admission(out):
    d = json.load(open(KG / "reports/r5/r53/admission_3d.json"))
    R = [r for r in d["rows"] if r["decided"]]
    for r in R:
        r["dY"] = r["py"] - r["y0"]
    U, N = [r for r in R if r["useful"]], [r for r in R if not r["useful"]]
    res = {"n_decided": len(R), "useful": len(U), "not_useful": len(N), "model": d["spec"], "by_kind": dict(collections.Counter(f"{r['kind']}:{r['useful']}" for r in R)),
           "auroc": {k: auroc([r[k] for r in U], [r[k] for r in N]) for k in ("dY", "py", "p11", "y0")},
           "dY_useful": sorted(round(r["dY"], 3) for r in U), "dY_not_useful": sorted(round(r["dY"], 3) for r in N)}
    res["a1_crosstab"] = {f"m{m}": {"useful_admitted": sum(r["dY"] >= m and r["dY"] > 0 for r in U), "useful_rejected": sum(not (r["dY"] >= m and r["dY"] > 0) for r in U),
                                    "not_useful_admitted": sum(r["dY"] >= m and r["dY"] > 0 for r in N), "not_useful_rejected": sum(not (r["dY"] >= m and r["dY"] > 0) for r in N)}
                          for m in (0.0, 0.05, 0.1, 0.2)}
    res["useful_with_dY_le_0.10"] = sum(r["dY"] < 0.1 for r in U)
    out["r53_local_admission"] = res


def r8c(out):
    d = json.load(open(KG / "reports/final/r8c/r8c/R6_r8b.json"))
    P = {json.loads(l)["root_id"]: json.loads(l) for l in open(KG / "reports/final/r8c/r8c/plans_r8b.jsonl")}
    res = {}
    for arm in ("H3", "FLAT-INSERT", "REC-ORDERED", "GA"):
        rows = []
        for rid, v in d["per_root"].items():
            x = v[arm]; E = P[rid]["arms"][arm].get("E")
            if x.get("decision") == "REPAIR" and E is not None:
                rows.append({"E": E, "m": x["L_pred"], "succ": bool(x["succ"])})
        res[arm] = {"n": len(rows), "succ": sum(r["succ"] for r in rows), "by_len": {m: [sum(r["succ"] for r in rows if r["m"] == m), sum(1 for r in rows if r["m"] == m)] for m in sorted({r["m"] for r in rows})},
                    "by_expE": bins(rows, lambda r: math.exp(-r["E"])), "auroc_negE": auroc([-r["E"] for r in rows if r["succ"]], [-r["E"] for r in rows if not r["succ"]])}
    out["r8c_final_plans"] = res


if __name__ == "__main__":
    out = {"label": "EXPLORATORY: exposed / development evidence (R9 99-root benchmark, R5.3 local families); not independent validation"}
    mcts(out); admission(out); r8c(out)
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
    m = out["mcts_poc_anytime"]
    print(json.dumps({"mcts": {a: {k: m[a][k] for k in ("succ_by_budget", "by_energy_change")} for a in ("GA", "GA-MCTS-s0")}, "rel": {k: m["reliability_unique_incumbents"][k] for k in ("n", "by_len", "auroc_negE", "auroc_negE_by_len")},
                      "adm": {k: out["r53_local_admission"][k] for k in ("auroc", "a1_crosstab", "useful_with_dY_le_0.10", "by_kind")},
                      "r8c": {a: {k: v[k] for k in ("n", "succ", "by_len", "auroc_negE")} for a, v in out["r8c_final_plans"].items()}}, indent=1))
