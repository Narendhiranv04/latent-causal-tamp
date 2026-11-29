#!/usr/bin/env python3
"""R11 A3 MIXED-469 / fresh-cohort aggregation (evaluator side; after all seals).  Class: DEV-EXPOSED FIXED BENCHMARK (MIXED-469) or
INDEPENDENT FRESH (fresh cohort, AUDIT / TEST separate).  No selection happens here.
    $PY3D mixed_analyze.py OUT.json PRIVATE.json POLICY.json BUDGET_DIR [ONLINE_DIR] [BASELINE_SEL.json:BASELINE_PHYS.jsonl]
Per root outcome (verified under the R11_EXT_12 contract, X = Y = replay = 1): corrective strata (K1..3, L_ref 4/5) -> success iff a verified
repair; K0 (initially feasible) -> success iff NOOP or a verified repair; NONE (historical short-horizon no-witness) -> 'verified repair found'
counted separately (never a false positive, never a certified negative).  Adaptive offline arms: the sealed incumbent at the first time
checkpoint whose calibrated reliability >= tau (identical search path up to the stop); online arms are separate records."""
import collections, json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TIMES = ("t1", "t2", "t5", "t10", "t20", "t30", "t60", "t120", "t180", "t300")


def jl(p):
    return [json.loads(l) for l in open(p)] if Path(p).exists() else []


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n; d = 1 + z * z / n
    return [round((p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d, 4), round((p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d, 4)]


def sign_p(g, l):
    n = g + l
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(g, l) + 1)) / 2 ** n) if n else None


def succ(r):
    return (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1


def stratum(pv):
    if pv.get("track") == "BENCH_COMP_3D" or pv.get("L_ref"):
        return f"L{pv.get('L_ref')}"
    k = str(pv.get("K_legacy", pv.get("K", "?")))
    return "K0" if k == "0" else ("NONE" if k == "NONE" else f"K{k}")


def load_dir(d, extra=None):
    d = Path(d)
    tr = {(r["root_id"], r["arm"]): r for f in sorted(d.glob("trace_*.jsonl")) for r in jl(f)}
    sel = json.loads((d / "selection.json").read_text()) if (d / "selection.json").exists() else []
    ph = {r["key"]: r for f in sorted(d.glob("phys*.jsonl")) if "local" not in f.name for r in jl(f) if not r.get("censored")}
    if extra:                                                                  # exact-key reuse (identical root / ordered plan / bounds / contract)
        for f in sorted(Path(extra).glob("phys*.jsonl")):
            for r in jl(f):
                if not r.get("censored"):
                    ph.setdefault(r["key"], r)
    cps = {(c["root_id"], c["arm"]): {p["point"]: p for p in c["points"]} for c in jl(d / "CHECKPOINTS.jsonl")}
    st = {}
    for s in sel:
        st[(s["root_id"], s["arm"], s["point"])] = ("NO_REPAIR" if s["status"] == "NO_REPAIR" else
                                                    (succ(ph[s["job"]]) if s.get("job") in ph else "UNVERIFIED"))
    return tr, cps, st


def outcome(strat, decision, s):
    """-> 1 / 0 for the task, or None (unverified)."""
    if s == "UNVERIFIED":
        return None
    if strat == "K0":
        return int(decision == "NOOP" or s is True)
    return int(s is True)


def main(out, private, policy, bdir, odir=None, bl=None):
    PV = json.loads(Path(private).read_text()); POL = json.loads(Path(policy).read_text())
    tr, cps, st = load_dir(bdir)
    rows = collections.defaultdict(dict)                     # root -> arm -> {o, wall, m, decision}
    meta = {}
    for (rid, arm), r in tr.items():
        if rid not in PV:                                                      # other split / cohort
            continue
        p = r["plan"]; s = st.get((rid, arm, "final"))
        rows[rid][arm] = {"o": outcome(stratum(PV[rid]), p["decision"], s), "wall": p["wall_s"], "m": len(p["seq"] or []), "dec": p["decision"],
                          "x": (p.get("counters") or {}).get("x_unique")}
        meta[rid] = stratum(PV[rid])
    # offline adaptive (same-path truncation at checkpoint times)
    def calp(name, E, m):
        c = POL["models"][name]["coef"]
        z = c[0] + c[1] * math.log(E + 1e-3) + (c[2] * m + c[3] * float(m >= 6) if len(c) > 2 else 0.0)
        return 1 / (1 + math.exp(-z))
    for name, key in (("G-CAL", "G-CAL"), ("G-SHORT", "G-SHORT")):
        for arm in ("GA-MCTS", "REC-A1", "REC-PERM"):
            tau = POL["operating_points"][f"{key}|{arm}"]["selected_tau"]
            if tau is None:
                continue
            for rid in rows:
                if arm not in rows[rid]:
                    continue
                pts = cps.get((rid, arm), {}); fin = rows[rid][arm]; stop = None
                if fin["dec"] == "REPAIR":
                    for t in TIMES:
                        p = pts.get(t)
                        if p and p["decision"] == "REPAIR" and calp(name, p["E"], p["m"]) >= tau:
                            stop = (t, p); break
                if stop is None:
                    rows[rid][f"{arm}+{name}"] = {**fin, "stopped": False}
                else:
                    t, p = stop
                    rows[rid][f"{arm}+{name}"] = {"o": outcome(meta[rid], "REPAIR", st.get((rid, arm, t))), "wall": min(fin["wall"], float(t[1:])), "m": p["m"],
                                                  "dec": "REPAIR", "stopped": True, "stop_t": float(t[1:])}
    if odir:
        otr, _, ost = load_dir(odir, bdir)
        for (rid, arm), r in otr.items():
            if rid not in PV:
                continue
            p = r["plan"]
            rows[rid][arm] = {"o": outcome(meta.get(rid, stratum(PV[rid])), p["decision"], ost.get((rid, arm, "final"))), "wall": p["wall_s"],
                              "m": len(p["seq"] or []), "dec": p["decision"], "stopped": bool(r.get("stop_event")), "x": (p.get("counters") or {}).get("x_unique")}
    if bl:
        sf, pf = bl.split(":")
        bsel = json.loads(Path(sf).read_text()); bph = {r["key"]: r for r in jl(pf) if not r.get("censored")}
        for s in bsel:
            rid = s["root_id"]
            if rid not in rows or rid not in meta:
                continue
            v = "NO_REPAIR" if s["status"] == "NO_REPAIR" else (succ(bph[s["job"]]) if s.get("job") in bph else "UNVERIFIED")
            rows[rid]["BL:" + s["method"]] = {"o": outcome(meta[rid], s["decision"], v), "dec": s["decision"], "m": s.get("m", 0), "wall": None}
    arms = sorted({a for r in rows.values() for a in r})
    strata = sorted(set(meta.values()))
    res = {"label": "DEV-EXPOSED FIXED BENCHMARK" if "BENCH" in json.dumps(list(PV.values())[:3]) or len(PV) > 400 else "FRESH", "n_roots": len(rows), "arms": {}}
    for a in arms:
        A = {"by_stratum": {}}
        for S in strata:
            R = [rows[r][a] for r in rows if meta[r] == S and a in rows[r]]
            k = sum(1 for x in R if x["o"] == 1); u = sum(1 for x in R if x["o"] is None); n = len(R)
            A["by_stratum"][S] = {"succ": k, "n": n, "unverified": u, "rate": round(k / n, 4) if n else None, "wilson": wilson(k, n)}
        cor = [rows[r][a] for r in rows if meta[r] not in ("K0", "NONE") and a in rows[r]]
        k = sum(1 for x in cor if x["o"] == 1)
        A["corrective"] = {"succ": k, "n": len(cor), "rate": round(k / len(cor), 4) if cor else None, "wilson": wilson(k, len(cor))}
        W = sorted(x["wall"] for x in (rows[r][a] for r in rows if a in rows[r]) if x.get("wall") is not None)
        if W:
            A["wall_s"] = {"mean": round(sum(W) / len(W), 2), "median": W[len(W) // 2], "p90": W[int(0.9 * (len(W) - 1))]}
        A["returned_len"] = dict(sorted(collections.Counter(x["m"] for x in (rows[r][a] for r in rows if a in rows[r])).items()))
        A["stopped_early"] = sum(1 for r in rows if a in rows[r] and rows[r][a].get("stopped"))
        res["arms"][a] = A
    pairs = {}
    for a, b in (("GA-MCTS+G-CAL", "GA-MCTS"), ("GA-MCTS-ADAPT", "GA-MCTS"), ("REC-CAL", "REC-A1"), ("REC-CAL", "REC-PERM"), ("REC-A1+G-CAL", "REC-A1"),
                 ("GA-MCTS+G-SHORT", "GA-MCTS"), ("GA-MCTS", "REC-A1"), ("GA-MCTS", "BL:em4m"), ("GA-MCTS", "BL:reap"), ("REC-CAL", "BL:em4m")):
        R = [r for r in rows if a in rows[r] and b in rows[r] and meta[r] not in ("K0", "NONE")]
        if not R:
            continue
        g = sum(rows[r][a]["o"] == 1 and rows[r][b]["o"] != 1 for r in R); l = sum(rows[r][b]["o"] == 1 and rows[r][a]["o"] != 1 for r in R)
        pairs[f"{a} vs {b}"] = {"n": len(R), "gain": g, "loss": l, "diff_pp": round(100 * (g - l) / len(R), 2), "p_sign": sign_p(g, l)}
    res["paired_corrective"] = pairs
    res["per_root"] = rows; res["strata"] = dict(collections.Counter(meta.values()))
    Path(out).write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({a: {"corr": v["corrective"], "wall": v.get("wall_s"), "stopped": v["stopped_early"]} for a, v in res["arms"].items()}, indent=0))
    print(json.dumps(pairs, indent=0))


if __name__ == "__main__":
    main(*sys.argv[1:])
