#!/usr/bin/env python3
"""R13 stage-2 analyses on sealed traces + all verification ledgers (read-only):
  (A) E2b confirmation of the FROZEN rule R13-CONV on STOP_CAL_AUDIT (no tuning) vs S0 / S1 / S1d / S0@120;
  (B) exact comp99 replay (E1 labels) of the same rules on the A3 budget-only path (dev-exposed, descriptive);
  (C) E3 depth 5 vs 12: DEV pair (laptop CPU lanes) and comp99 (H5 Blackwell queue vs H12 R12 ova; both unbatched; concurrency differs);
  (D) panel (f) Option 1: GA vs MCTS paired per root, batched scoring, Blackwell 4 fixed lanes.
Labels: every ledger row (R11P index keys, R12P / R11B name keys) normalised to (root, ordered object names + cells, chunk bounds);
UNKNOWN (no ledger row) is reported as a [pessimistic, optimistic] interval.
    python stage2_analysis.py OUTDIR"""
import collections, glob, gzip, json, math, sys
from pathlib import Path
import numpy as np
import replay as RP

SCR = Path("/tmp/claude-1000/-home-naren-Desktop-boltzmann-lfd/74ddb1f2-3041-4a59-847c-b94cd40aa114/scratchpad")
LAP = Path("/home/naren/kgt3_runs/r13/lap")
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
FREEZE = json.load(open(Path(__file__).resolve().parent / "R13_STOP_FREEZE.json"))
RULES = {"S0 budget-only": {}, "S0@120": {"cap": 120}, "S0@60": {"cap": 60}, "S1 tau .8 grid (current)": {"grid": RP.TAU0},
         "S1d tau .8 dense": {"tau": [RP.TAU0] * 4}, "R13-CONV (frozen)": FREEZE["rule"]}

# ------------------------------------------------------------------ ids per root (public rows)
IDS = {}
for f in [SCR / "r13in/PUBLIC_comp99.jsonl", LAP / "in/PUBLIC_calsel.jsonl", LAP / "in/PUBLIC_calaud.jsonl", LAP / "in/PUBLIC_dev.jsonl"] + \
        ([SCR / "fin/PUBLIC.jsonl"] if (SCR / "fin/PUBLIC.jsonl").exists() else []):        # final 340 roster (TEST_SHORT ids) BEFORE labels are normalised
    for l in open(f):
        r = json.loads(l); IDS[r["root_id"]] = r["inputs"]["ids"]


def nk(x):
    return json.dumps(x).replace(" ", "")


def norm_from_index(rid, seq, bounds):
    ids = IDS.get(rid)
    if ids is None:
        return None
    return (rid, nk([[ids[int(o)], [int(c) // 6, int(c) % 6]] for o, c in seq]), nk(bounds))


def norm_key(k):
    p = k.split("|")
    if p[0] in ("EXTGT6",):
        p = p[1:]
    try:
        if p[0] == "R11P":
            return norm_from_index(p[1], json.loads(p[2]), json.loads(p[3]))
        if p[0] in ("R12P", "R11B"):
            order = json.loads(p[2])
            if order and isinstance(order[0][0], str):
                b = json.loads(p[3]) if len(p) > 3 else [len(order)]
                return (p[1], nk(order), nk(b))
    except Exception:
        return None
    return None


LAB = {}
files = glob.glob(str(SCR / "bwled/*.jsonl")) + glob.glob("/home/naren/kgt3_runs/r12/lm/home/projects/long-horizon/naren_workspace/r12/ie/verify/*.jsonl") + \
    [str(RP.R11 / "reports/a3_mixed/budget/phys.jsonl"), str(RP.R11 / "reports/a3_mixed/online/phys.jsonl"), str(RP.AD / "pilot/phys.jsonl"),
     str(RP.AD / "ext/phys_ext.jsonl"), str(RP.R11 / "reports/stage1/phys.jsonl"), str(RP.R11 / "reports/stage1/phys_ext.jsonl")]
conf = 0
for f in files:
    for l in open(f):
        try:
            r = json.loads(l)
        except Exception:
            continue
        if r.get("censored") or "key" not in r or "X" not in r:
            continue
        k = norm_key(r["key"])
        if k is None:
            continue
        y = RP.succ(r)
        if k in LAB and LAB[k] != y:
            conf += 1
        LAB.setdefault(k, y)


class NLab(dict):
    """Lookup adapter so RP.Root (which builds R11P keys) resolves through the normalised label table."""
    def get(self, key, default=None):
        p = key.split("|")
        k = norm_from_index(p[1], json.loads(p[2]), json.loads(p[3]))
        return LAB.get(k, default)


NL = NLab()


def roots(path, arm=None):
    return [RP.Root(r, NL) for r in json.load(gzip.open(path, "rt")) if r["decision"] == "REPAIR" and r["inc"] and (arm is None or r["arm"] == arm)]


def rule_table(R):
    return {k: RP.metrics(RP.evaluate(R, v), detail=True) for k, v in RULES.items()}


S = {"labels_normalised": len(LAB), "conflicting_duplicate_labels": conf, "frozen_rule": FREEZE["rule"]}
# (A) E2b
E2B = roots(LAP / "tl/calaud_s0.json.gz")
S["A_E2b_confirmation"] = {"n": len(E2B), "incumbents": sum(len(R.inc) for R in E2B), "labelled": sum(x is not None for R in E2B for x in R.lab),
                           "rules": rule_table(E2B)}
# (B) comp99 exact replay
C99 = roots(SCR / "r13/comp99_budget.json.gz")
S["B_comp99_replay"] = {"n": len(C99), "incumbents": sum(len(R.inc) for R in C99), "labelled": sum(x is not None for R in C99 for x in R.lab),
                        "rules": rule_table(C99)}
reg = {r["root_id"]: r["stratum"] for r in RP.jl(RP.REG) if r["cohort"] == "BENCH_COMP"}
S["B_comp99_replay"]["by_stratum"] = {s: {k: RP.metrics([x for x in RP.evaluate(C99, v) if reg.get(x["root"]) == s]) for k, v in RULES.items()} for s in ("L4", "L5")}
# also the frozen rule on CAL_SELECT + DEV for one table
TS = (10, 30, 60, 120, 180, 300)


def curve(R):
    out = {}
    for t in TS:
        rows = RP.evaluate(R, {"cap": t} if t < 295 else {})
        out[t] = [sum(1 for x in rows if x["lab"] == 1), sum(1 for x in rows if x["lab"] is None)]
    return out


def search_stats(path, arm=None):
    recs = [r for r in json.load(gzip.open(path, "rt")) if (arm is None or r["arm"] == arm)]
    return {"n": len(recs), "exhausted": sum(r["exhausted"] for r in recs), "wall_mean": round(float(np.mean([r["wall_s"] for r in recs])), 2),
            "wall_median": round(float(np.median([r["wall_s"] for r in recs])), 2),
            "n_evals_median": float(np.median([r["n_evals"] or 0 for r in recs])), "x_unique_median": float(np.median([r["x_unique"] or 0 for r in recs])),
            "t_final_found_median": round(float(np.median([r["inc"][-1][0] for r in recs if r["inc"]])), 2),
            "returned_len": dict(sorted(collections.Counter(len(r["final"]["seq"] or []) for r in recs).items()))}


def compare(a, b):
    ra, rb = RP.evaluate(a, {}), RP.evaluate(b, {})
    da = {x["root"]: x["lab"] for x in ra}; db = {x["root"]: x["lab"] for x in rb}
    com = sorted(set(da) & set(db))
    return {"roots": len(com), "both": sum(1 for k in com if da[k] == 1 and db[k] == 1), "only_first": sum(1 for k in com if da[k] == 1 and db[k] != 1),
            "only_second": sum(1 for k in com if da[k] != 1 and db[k] == 1), "unknown_any": sum(1 for k in com if da[k] is None or db[k] is None)}


# (C) E3
E3 = {}
for nm, p5, p12, note in (("DEV (laptop CPU lanes, matched pair)", LAP / "tl/e3_dev_H5.json.gz", LAP / "tl/e3_dev_H12.json.gz", "same host, 8 CPU lanes, interleaved pairs"),
                          ("comp99 H_eff>5 (H5 Blackwell queue vs H12 R12 ova)", SCR / "pf/e3c_H5.json.gz", SCR / "pf/ova_c99_H12.json.gz",
                           "both unbatched Blackwell GPU; H12 at ~20 GPU procs, H5 at queue concurrency (logged) -> latency NOT matched")):
    a = roots(p5)
    want = {R.rid for R in a}
    b = [R for R in roots(p12) if R.rid in want]
    E3[nm] = {"note": note, "H5": {"success_at_t": curve(a), **search_stats(p5)},
              "H12": {"success_at_t": curve(b), **(search_stats(p12) if "DEV" in nm else {})}, "paired_final": compare(a, b)}
    if "comp99" in nm:
        recs = [r for r in json.load(gzip.open(p12, "rt")) if r["root_id"] in want]
        E3[nm]["H12"].update({"n": len(recs), "exhausted": sum(r["exhausted"] for r in recs), "wall_mean": round(float(np.mean([r["wall_s"] for r in recs])), 2),
                              "n_evals_median": float(np.median([r["n_evals"] or 0 for r in recs])),
                              "t_final_found_median": round(float(np.median([r["inc"][-1][0] for r in recs if r["inc"]])), 2),
                              "returned_len": dict(sorted(collections.Counter(len(r["final"]["seq"] or []) for r in recs).items()))})
S["C_E3_depth"] = E3
# (D) panel f
PF = SCR / "pf/pairf.json.gz"
st = [json.loads(l) for l in open(SCR / "pf/stats.jsonl")]
ga, mc = roots(PF, "GA"), roots(PF, "B-ASSIGN")
D = {"setup": "Blackwell RTX PRO 5000, 4 fixed lanes CPUs 20-23, GA and B-ASSIGN paired per root in one process, batched scoring, 300 s",
     "GA": {"success_at_t": curve(ga), **search_stats(PF, "GA")}, "MCTS": {"success_at_t": curve(mc), **search_stats(PF, "B-ASSIGN")}, "paired_final": compare(ga, mc)}
for arm, key in (("GA", "GA"), ("B-ASSIGN", "MCTS")):
    rr = [x["r13"] for x in st if x["arm"] == arm]
    D[key]["counters_median"] = {k: float(np.median([x[k] for x in rr])) for k in ("assign_evals", "unique_assign", "forwards", "wall_s")}
    D[key]["counters_median"]["chunk_scores_x_unique"] = float(np.median([x["chunk_scores"].get("x_unique", 0) for x in rr]))
    D[key]["counters_sum"] = {k: int(sum(x[k] for x in rr)) for k in ("assign_evals", "unique_assign", "forwards")}
    D[key]["counters_sum"]["chunk_scores_x_unique"] = int(sum(x["chunk_scores"].get("x_unique", 0) for x in rr))
    D[key]["throughput"] = {"assign_evals_per_s": round(sum(x["assign_evals"] for x in rr) / sum(x["wall_s"] for x in rr), 2),
                            "chunk_scores_per_s": round(sum(x["chunk_scores"].get("x_unique", 0) for x in rr) / sum(x["wall_s"] for x in rr), 1)}
    D[key]["gpu_procs_start"] = dict(collections.Counter(x["gpu_procs_start"] for x in rr))
S["D_panel_f"] = D
Path(OUT / "STAGE2_ANALYSIS.json").write_text(json.dumps(S, indent=1, default=str))
K = ("succ_pes", "succ_opt", "unknown", "loss", "rescue", "rel_stops", "rel_fail_pes", "conv_stops", "wall_mean", "wall_median", "wall_p90")
for sec in ("A_E2b_confirmation", "B_comp99_replay"):
    print(sec, S[sec]["n"], S[sec]["labelled"], "/", S[sec]["incumbents"])
    for k, v in S[sec]["rules"].items():
        print("  ", k, {x: v[x] for x in K})
print(json.dumps(S["C_E3_depth"], indent=0, default=str)[:3000])
print(json.dumps(S["D_panel_f"], indent=0, default=str)[:3500])
