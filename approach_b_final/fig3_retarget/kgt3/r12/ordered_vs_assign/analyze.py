#!/usr/bin/env python3
"""EVALUATOR-SIDE aggregation of the R12 ordered-vs-assignment benchmark (after the seals; no selection happens here).
    python analyze.py OUT_DIR RUNS_DIR PRIVATE.json[,PRIVATE2.json] [REUSE_PHYS.jsonl,...]
Per (cohort, seed) run dir RUNS_DIR/<cohort>_s<seed>/ (trace_*.jsonl, CHECKPOINTS.jsonl, selection.json, phys_shard*.jsonl).
Outcome per (root, arm, checkpoint) under the unchanged R11_EXT_12 contract (SUCCESS iff X = 1 and endpoint Y = 1 and continuous replay = 1):
  corrective strata (K1..K3, L4, L5): success iff a verified repair;  K0: success iff NOOP or a verified repair;
  NONE (no known repair within K <= 3; NOT proof of infeasibility): 'verified repair found', reported separately.
Failure classes: NOOP, ABSTAIN, TIMEOUT_NO_INCUMBENT, X_FAIL, Y_FAIL (X ok), REPLAY_FAIL (X, Y ok), UNVERIFIED (no physical record yet),
UNVERIFIABLE (> 12 relocations).  Exact-key reuse of earlier physical records (same root, ordered plan, reset bounds, contract) only."""
import collections, json, math, random, statistics as st, sys
from pathlib import Path

TIMES = ("t1", "t2", "t5", "t10", "t20", "t30", "t60", "t120", "t180", "t300")
ARMS = ("A-ORDERED", "B-ASSIGN")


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


def paired_ci(d, B=4000, seed=0):
    """Paired bootstrap 95 % CI of the mean of per-root differences (A - B, in {-1, 0, 1})."""
    if not d:
        return None
    rng = random.Random(seed); n = len(d)
    ms = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return [round(ms[int(0.025 * B)], 4), round(ms[int(0.975 * B) - 1], 4)]


def stratum(pv):
    if pv.get("track") == "BENCH_COMP_3D" or pv.get("L_ref"):
        return f"L{pv.get('L_ref')}"
    k = str(pv.get("K_legacy", pv.get("stratum", "?")))
    return "K0" if k in ("0", "K0") else ("NONE" if "NONE" in k else (k if k.startswith("K") else f"K{k}"))


def phys_class(r):
    if r is None:
        return "UNVERIFIED"
    if (r.get("X") or {}).get("x") != 1:
        return "X_FAIL"
    if (r.get("Y") or {}).get("y") != 1:
        return "Y_FAIL"
    if (r.get("REPLAY") or {}).get("replay") != 1:
        return "REPLAY_FAIL"
    return "SUCCESS"


def load(d, reuse):
    d = Path(d)
    tr = {(r["root_id"], r["arm"]): r for f in sorted(d.glob("trace_*.jsonl")) for r in jl(f)}
    sel = json.loads((d / "selection.json").read_text()) if (d / "selection.json").exists() else []
    ph = {r["key"]: dict(r, _src="own") for f in sorted(d.glob("phys*.jsonl")) for r in jl(f) if not r.get("censored")}
    for k, r in reuse.items():
        ph.setdefault(k, dict(r, _src="reuse"))
    out = {}
    for s in sel:
        if s["status"] == "NO_REPAIR":
            c = s["decision"]
        elif s["status"].startswith("UNVERIFIABLE"):
            c = "UNVERIFIABLE"
        else:
            c = phys_class(ph.get(s["job"]))
        out[(s["root_id"], s["arm"], s["point"])] = {"cls": c, "m": s["m"], "src": (ph.get(s.get("job")) or {}).get("_src")}
    return tr, out


def main(outd, runs, privs, reuse_files=""):
    PV = {}
    for p in privs.split(","):
        PV.update(json.loads(Path(p).read_text()))
    reuse = {}
    for f in [x for x in reuse_files.split(",") if x]:
        for r in jl(f):
            if not r.get("censored"):
                reuse.setdefault(r["key"], r)
    outd = Path(outd); outd.mkdir(parents=True, exist_ok=True)
    per_root, summary = [], {}
    for d in sorted(Path(runs).glob("*_s[0-9]")):
        cohort, seed = d.name.rsplit("_s", 1)
        tr, oc = load(d, reuse)
        roots = sorted({k[0] for k in tr})
        for rid in roots:
            if rid not in PV or not all((rid, a) in tr for a in ARMS):
                continue
            stt = stratum(PV[rid])
            rec = {"cohort": cohort, "seed": int(seed), "root_id": rid, "stratum": stt, "split": PV[rid].get("split"), "arms": {}}
            for a in ARMS:
                r = tr[(rid, a)]; p = r["plan"]; s = r.get("search") or {}
                pts = {}
                for t in TIMES + ("final",):
                    o = oc.get((rid, a, t))
                    if o is None:
                        pts[t] = None; continue
                    ok = o["cls"] == "SUCCESS" or (stt == "K0" and o["cls"] == "NOOP")
                    pts[t] = {"cls": o["cls"], "success": ok, "m": o["m"], "src": o["src"]}
                rec["arms"][a] = {"decision": p["decision"], "m": len(p["seq"] or []), "seq_final": p["seq"], "partition": p.get("partition"), "E": p.get("E"),
                                  "wall_s": p["wall_s"], "search_wall_s": p.get("search_wall_s"), "budget_stop": p.get("budget_stop"),
                                  "exhausted": p.get("exhausted"), "search_skipped": p.get("search_skipped"), "cpu_s": r["resources"].get("cpu_s"),
                                  "resets": len(p["partition"]) if p.get("partition") else 0, "counters": p.get("counters"),
                                  "nodes": s.get("nodes"), "n_sets": s.get("n_sets"), "n_orders": s.get("n_orders"), "n_p11_orders": s.get("n_p11_orders"),
                                  "x_unique": (s.get("scores") or {}).get("x_unique"), "x_requested": (s.get("scores") or {}).get("requested"),
                                  "x_cache_hits": (s.get("scores") or {}).get("cache_hits"), "dp_lookups": (s.get("scores") or {}).get("dp_lookups"),
                                  "guidance_s": s.get("guidance_s"), "neural_eval_s": s.get("neural_eval_s"), "dp_s": s.get("dp_s"), "select_s": (s.get("timing") or {}).get("select"),
                                  "points": pts}
            per_root.append(rec)
    with open(outd / "PER_SCENE.jsonl", "w") as f:
        for r in per_root:
            f.write(json.dumps(r) + "\n")
    # ---------------------------------------------------------------- tables
    def cell(rows, a, t, strata):
        R = [r for r in rows if r["stratum"] in strata]
        v = [r["arms"][a]["points"].get(t) for r in R]
        n_ver = sum(1 for x in v if x and x["cls"] != "UNVERIFIED")
        k = sum(1 for x in v if x and x["success"])
        return {"k": k, "n": len(R), "n_resolved": n_ver, "rate": round(k / len(R), 4) if R else None, "ci": wilson(k, len(R))}
    groups = collections.defaultdict(list)
    for r in per_root:
        groups[(r["cohort"], r["seed"])].append(r)
    COR = ("K1", "K2", "K3", "L4", "L5")
    for (c, sd), rows in sorted(groups.items()):
        g = {"n_roots": len(rows), "strata": dict(collections.Counter(r["stratum"] for r in rows))}
        for t in TIMES + ("final",):
            g[t] = {a: cell(rows, a, t, COR) for a in ARMS}
            dd = [int(bool((r["arms"]["A-ORDERED"]["points"].get(t) or {}).get("success"))) - int(bool((r["arms"]["B-ASSIGN"]["points"].get(t) or {}).get("success")))
                  for r in rows if r["stratum"] in COR]
            g[t]["paired_A_minus_B"] = {"n": len(dd), "gain_A": dd.count(1), "gain_B": dd.count(-1), "diff_pp": round(100 * sum(dd) / len(dd), 2) if dd else None,
                                        "ci_pp": [round(100 * x, 2) for x in paired_ci(dd)] if dd else None, "p_sign": sign_p(dd.count(1), dd.count(-1))}
        g["by_stratum_final"] = {s: {a: cell(rows, a, "final", (s,)) for a in ARMS} for s in sorted({r["stratum"] for r in rows})}
        g["K0_noop_or_repair"] = {a: cell(rows, a, "final", ("K0",)) for a in ARMS}
        g["NONE_repair_found"] = {a: cell(rows, a, "final", ("NONE",)) for a in ARMS}
        cor = [r for r in rows if r["stratum"] in COR]
        g["failure_types_final"] = {a: dict(collections.Counter((r["arms"][a]["points"].get("final") or {}).get("cls", "MISSING") for r in cor)) for a in ARMS}
        comp = {}
        for a in ARMS:
            X = [r["arms"][a] for r in rows if not r["arms"][a]["search_skipped"]]
            def ms(key):
                v = [x[key] for x in X if x.get(key) is not None]
                return {"mean": round(st.mean(v), 3), "median": round(st.median(v), 3)} if v else None
            comp[a] = {k: ms(k) for k in ("wall_s", "search_wall_s", "cpu_s", "nodes", "n_sets", "n_orders", "n_p11_orders", "x_unique", "x_requested", "x_cache_hits",
                                         "dp_lookups", "guidance_s", "neural_eval_s", "dp_s", "select_s", "m", "resets")}
            comp[a]["y_unique"] = ms_y = None
            yv = [x["counters"].get("y_unique") for x in X if x.get("counters")]
            bv = [x["counters"].get("batches") for x in X if x.get("counters")]
            comp[a]["y_unique"] = {"mean": round(st.mean(yv), 1), "median": st.median(yv)} if yv else None
            comp[a]["forward_batches"] = {"mean": round(st.mean(bv), 1), "median": st.median(bv)} if bv else None
            comp[a]["budget_stop_frac"] = round(sum(1 for x in X if x["budget_stop"]) / len(X), 3) if X else None
            comp[a]["exhausted_frac"] = round(sum(1 for x in X if x["exhausted"]) / len(X), 3) if X else None
            comp[a]["n_searched"] = len(X); comp[a]["n_noop_gate_skipped"] = len(rows) - len(X)
            comp[a]["returned_lengths"] = dict(sorted(collections.Counter(r["arms"][a]["m"] for r in rows).items()))
        g["compute"] = comp
        summary[f"{c}_s{sd}"] = g
    (outd / "SUMMARY.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: {"n": v["n_roots"], "final": {a: v["final"][a]["k"] for a in ARMS}, "paired": v["final"]["paired_A_minus_B"]} for k, v in summary.items()}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
