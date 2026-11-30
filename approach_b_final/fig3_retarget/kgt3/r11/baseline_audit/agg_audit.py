#!/usr/bin/env python3
"""Baseline-audit aggregation (evaluator side): corrected vs original success on the 117 long roots (BENCH_COMP 99 + fresh long 18).
Success = X = Y = replay = 1 under R11_EXT_12 (exact-key lookup over every baseline phys ledger).  Wilson 95% CIs, exact McNemar
(sign) p for corrected vs original on the same roots.   python3 agg_audit.py OUT.json"""
import collections, glob, json, math, sys
W = "/home/projects/long-horizon/naren_workspace/r11"
def jl(p):
    try: return [json.loads(l) for l in open(p)]
    except FileNotFoundError: return []
PH = {}
for f in [f"{W}/baselines/phys_b.jsonl", f"{W}/baselines/phys_fresh.jsonl"] + glob.glob(f"{W}/bl_audit/**/phys_*.jsonl", recursive=True):
    for r in jl(f):
        if not r.get("censored"): PH.setdefault(r["key"], r)
ok = lambda r: (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1
ROOTS = [json.loads(l)["root_id"] for l in open(f"{W}/bl_audit/rerun/public_rerun.jsonl")]
COMP = {json.loads(l)["root_id"] for l in open(f"{W}/baselines/input/public_comp.jsonl")}
def wilson(k, n, z=1.96):
    if not n: return None
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]
def outcomes(sel, method, roots):
    o = {}
    for s in sel:
        if s["method"] != method or s["root_id"] not in roots: continue
        if s["status"] == "NO_REPAIR": o[s["root_id"]] = (0, 0, "no_repair")
        else:
            r = PH.get(s["job"]); o[s["root_id"]] = (None if r is None else int(ok(r)), s.get("m", 0),
                 "unverified" if r is None else ("success" if ok(r) else ("fail_X" if (r.get("X") or {}).get("x") != 1 else "fail_Y" if (r.get("Y") or {}).get("y") != 1 else "fail_replay")))
    return o
orig = json.load(open(f"{W}/baselines/jobs_b2_selection.json")) + json.load(open(f"{W}/baselines/jobs_fresh_selection.json"))
new = {}
for f in glob.glob(f"{W}/bl_audit/rerun/jobs_rerun_selection.json") + [f"{W}/bl_audit/expA/jobs_expA_selection.json", f"{W}/bl_audit/reap/jobs_reap_selection.json"] + sorted(glob.glob(f"{W}/bl_audit/expB/jobs_*_selection.json")):
    new[f] = jl(f) and json.load(open(f))
newsel = [s for v in new.values() for s in (v or [])]
R = set(ROOTS); res = {}
pairs = [("em4m", "em4m"), ("mosegman", "mosegman"), ("msmcts", "msmcts"), ("disco_s0", "disco_s0"), ("disco_s1", None), ("disco_s2", None), ("nor", "nor"), ("reap", "reap"),
         ("disco_expB_s0", "disco_s0"), ("disco_expB_s1", None), ("disco_expB_s2", None), ("nor_expB_s0", "nor"), ("nor_expB_s1", None), ("nor_expB_s2", None), ("reap_expB", "reap"), ("reap_ctrl12h", "reap"), ("reap_expB_origh", "reap")]
for m, om in pairs:
    N = outcomes(newsel, m, R); O = outcomes(orig, om, R) if om else {}
    if m == "reap":                                   # REAP is natively variable-length: BENCH_COMP rows are the original ones, fresh long are new
        N = {**O, **N}
    row = {}
    for lab, D in (("corrected", N), ("original", O)):
        if not D: continue
        for sub, rs in (("all117", R), ("comp99", R & COMP), ("fresh_long18", R - COMP)):
            v = [D[r] for r in rs if r in D]; k = sum(1 for x in v if x[0] == 1)
            row[f"{lab}|{sub}"] = {"n": len(v), "succ": k, "unverified": sum(1 for x in v if x[0] is None), "wilson": wilson(k, len(v)),
                                   "max_len": max([x[1] for x in v] or [0]), "len_hist": dict(sorted(collections.Counter(x[1] for x in v).items())),
                                   "decomp": dict(collections.Counter(x[2] for x in v))}
    if N and O:
        c = [r for r in R if r in N and r in O]; g = sum(N[r][0] == 1 and O[r][0] != 1 for r in c); l = sum(O[r][0] == 1 and N[r][0] != 1 for r in c)
        row["paired"] = {"n": len(c), "gain": g, "loss": l, "p_sign": min(1.0, 2 * sum(math.comb(g + l, i) for i in range(min(g, l) + 1)) / 2 ** (g + l)) if g + l else None}
    res[m] = row
json.dump(res, open(sys.argv[1], "w"), indent=1)
for m, row in res.items():
    print(m, {k: (v["succ"], v["n"], v["unverified"], v["max_len"]) for k, v in row.items() if k != "paired"}, row.get("paired"))
