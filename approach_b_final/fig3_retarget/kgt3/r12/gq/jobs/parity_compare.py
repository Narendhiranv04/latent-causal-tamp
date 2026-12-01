#!/usr/bin/env python3
"""Planning-host parity (user decision 2026-12-01: plan elsewhere, verify on gvlab2). Compares a planning host's outputs on DEV roots with
the gvlab2 reference outputs of the same code/config.  Pair rule: identical (decision, ordered moves) required whenever BOTH runs ended
without hitting the CPU budget (termination not TIMEOUT/budget); budget-bound pairs are reported (CPU speed differs per host, timing is
reported per host) but cannot be required to match.  Also reports physical_calls equality on matched pairs.
    parity_compare.py OUT.json method:REF_GLOB:HOST_GLOB [...]     (globs of predictions jsonl; stats files next to them)"""
import glob, json, os, sys
def load(g):
    P = {}
    for f in glob.glob(g):
        st = {}
        sf = f.replace("predictions", "stats")
        if os.path.exists(sf):
            for l in open(sf):
                r = json.loads(l); st[r["root_id"]] = r
        for l in open(f):
            r = json.loads(l); P[r["root_id"]] = (r["decision"], [(m["object_id"], int(m["destination_cell"])) for m in r.get("moves", [])],
                                                  r.get("termination") or st.get(r["root_id"], {}).get("termination"), (st.get(r["root_id"], {}).get("phys") or {}).get("physical_calls"))
    return P
res, ok = {}, True
for spec in sys.argv[2:]:
    m, rg, hg = spec.split(":"); R, H = load(rg), load(hg); rows = []
    for rid in sorted(set(R) | set(H)):
        a, b = R.get(rid), H.get(rid)
        if a is None or b is None: rows.append((rid, "MISSING")); continue
        bud = any(str(x[2]).upper().startswith(("TIMEOUT", "BUDGET")) for x in (a, b))
        same = a[:2] == b[:2]
        rows.append((rid, "MATCH" if same else ("BUDGET_BOUND_DIFF" if bud else "MISMATCH"), a[2], b[2], a[3], b[3]))
    bad = [r for r in rows if r[1] in ("MISMATCH", "MISSING")]
    ok &= not bad
    res[m] = dict(n=len(rows), match=sum(r[1] == "MATCH" for r in rows), budget_bound_diff=sum(r[1] == "BUDGET_BOUND_DIFF" for r in rows), bad=bad, rows=rows)
res["PASS"] = ok
json.dump(res, open(sys.argv[1], "w"), indent=1)
print("PASS" if ok else "FAIL", {k: (v["n"], v["match"], v["budget_bound_diff"], len(v["bad"])) for k, v in res.items() if k != "PASS"})
sys.exit(0 if ok else 3)
