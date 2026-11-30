#!/usr/bin/env python3
"""Summarise closed-loop NOR runs (+ optional phys_ext verification) per model and stratum.
    dev_summary.py OUT.json STRATA.json RUN_DIR [RUN_DIR ...] [--verify VERIFY.jsonl[,..]]
STRATA.json: {root_id: stratum label (K0/K1/K2/K3/NONE/L4/L5/...)}.  Success = closed-loop decision NOOP/REPAIR (own goal test) and,
when verification records are given, REPAIR additionally verified X = Y = replay = 1 by R11_EXT_12 (NOOP on K0 is the benchmark's
non-corrective success; corrective strata count REPAIR only)."""
import collections, glob, json, sys

out, strata = sys.argv[1], json.load(open(sys.argv[2]))
args = sys.argv[3:]
ver = {}
if "--verify" in args:
    i = args.index("--verify")
    for f in args[i + 1].split(","):
        for l in open(f):
            r = json.loads(l)
            rp = r.get("REPLAY") or {}
            ver[r["key"]] = int((r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and rp.get("replay") == 1)
    args = args[:i]
res = {}
for d in args:
    P = [json.loads(l) for f in sorted(glob.glob(f"{d}/predictions*.jsonl")) for l in open(f)]
    S = {json.loads(l)["root_id"]: json.loads(l) for f in sorted(glob.glob(f"{d}/stats*.jsonl")) for l in open(f)}
    by = collections.defaultdict(lambda: collections.Counter())
    lens, term, cpu = collections.Counter(), collections.Counter(), []
    for p in P:
        st = strata.get(p["root_id"], "?")
        g = by[st]
        g["n"] += 1
        s = S.get(p["root_id"], {})
        term[s.get("termination", "?")] += 1
        cpu.append(s.get("phys", {}).get("cpu_s", 0))
        if p["decision"] == "REPAIR":
            lens[len(p["moves"])] += 1
            order = [[m["object_id"], [int(m["destination_cell"]) // 6, int(m["destination_cell"]) % 6]] for m in p["moves"]]
            key = f"R12NOR|{p['root_id']}|{json.dumps(order)}"
            ok = ver.get(key, None) if ver else 1
            g["repair"] += 1
            g["repair_verified"] += int(ok == 1)
            g["repair_unverified"] += int(ok is None)
        elif p["decision"] == "NOOP":
            g["noop"] += 1
        else:
            g["abstain"] += 1
        for t in s.get("trace", []):
            for a in t.get("attempts") or []:
                g["attempts"] += 1; g["attempt_" + a[2]] += 1
            if t.get("goal_test") is not None:
                g["goal_tests"] += 1; g["goal_true"] += int(t["goal_test"] == 1)
    res[d.rstrip("/").split("/")[-1]] = {"n": len(P), "by_stratum": {k: dict(v) for k, v in sorted(by.items())},
                                          "returned_lengths": dict(sorted(lens.items())), "termination": dict(term),
                                          "cpu_s_mean": round(sum(cpu) / max(len(cpu), 1), 1), "cpu_s_total": round(sum(cpu), 1)}
json.dump(res, open(out, "w"), indent=1)
print(json.dumps(res, indent=1))
