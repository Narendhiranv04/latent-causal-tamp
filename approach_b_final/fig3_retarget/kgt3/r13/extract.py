#!/usr/bin/env python3
"""R13 Phase A input: compact per-root anytime timelines from EXISTING sealed GA-MCTS traces (read-only; no planner/model call).
    python extract.py OUT.json.gz COHORT SRC [SRC...]      SRC = trace .tgz | .jsonl | .jsonl.gz
Per root (arm GA-MCTS / GA-MCTS-ADAPT only):
  inc  = [(t, n_evals, E, m, seq, partition)] at every incumbent change (argmin planners.ckey over candidates + floor, = trace.select_offline)
  it   = [(t, n_evals, n_evaluated_sets_m>=4, n_evaluated_sets_m>=5)] at every assignment evaluation / MCTS iteration ('eval' + 'tree' events) and search end -> the check grid
  end  = search end time; exhausted; wall_s; decision; p_noop; H_eff; stop (as run)."""
import gzip, io, json, sys, tarfile
from pathlib import Path


def ckey(c):
    return (round(c["E"], 12), len(c["seq"]), len(c["partition"]), json.dumps(c["seq"]))


def records(src):
    s = str(src)
    if s.endswith(".tgz") or s.endswith(".tar.gz"):
        with tarfile.open(s) as t:
            for m in t:
                if m.isfile() and m.name.endswith(".jsonl"):
                    for l in t.extractfile(m):
                        yield l
    else:
        op = gzip.open if s.endswith(".gz") else open
        with op(s, "rb") as f:
            for l in f:
                yield l


def compact(r):
    fl = r.get("floor")
    L, inc, last, it = [], [], None, []
    if fl and fl.get("seq"):
        inc.append((r["t_floor"], 0, fl["E"], len(fl["seq"]), fl["seq"], fl["partition"])); last = ckey(fl)
    ne, tend, nl4, nl5 = 0, None, 0, 0
    for e in r["events"]:
        ne = e.get("n_evals", ne) or ne
        if e["type"] == "eval":
            nl4 += e.get("m", 0) >= 4; nl5 += e.get("m", 0) >= 5
        if e["type"] in ("tree", "eval"):
            if not it or e["n_evals"] != it[-1][1] or e["t"] - it[-1][0] > 0.05:
                it.append((e["t"], e["n_evals"], nl4, nl5))
        elif e["type"] == "search_end":
            tend = e["t"]; it.append((e["t"], e["n_evals"], nl4, nl5))
        elif e["type"] == "cand":
            if e["op"] == "append":
                L.append(e["c"])
            else:
                L[e["i"]] = e["c"]
            pool = [c for c in L if c and c["seq"]] + ([fl] if fl and fl.get("seq") else [])
            if pool:
                b = min(pool, key=ckey)
                if ckey(b) != last:
                    inc.append((e["t"], e["n_evals"], b["E"], len(b["seq"]), b["seq"], b["partition"])); last = ckey(b)
    p = r["plan"]
    return {"root_id": r["root_id"], "arm": r["arm"], "H_eff": r.get("H_eff"), "decision": p["decision"], "p_noop": p.get("p_noop"),
            "final": {"seq": p["seq"], "partition": p["partition"], "E": p["E"]}, "wall_s": p["wall_s"], "exhausted": bool(p.get("exhausted")),
            "stop": p.get("stop"), "t_floor": r.get("t_floor"), "end": tend, "inc": inc, "it": it, "n_evals": p.get("n_evals"),
            "x_unique": (p.get("counters") or {}).get("x_unique")}


def main():
    out, coh, srcs = sys.argv[1], sys.argv[2], sys.argv[3:]
    R = []
    for s in srcs:
        for l in records(s):
            head = l[:600].decode("utf8", "replace")
            if '"arm": "GA-MCTS"' not in head and '"arm": "GA-MCTS-ADAPT"' not in head and '"GA-MCTS' not in l.decode("utf8", "replace")[:4000]:
                continue
            r = json.loads(l)
            if r["arm"] not in ("GA-MCTS", "GA-MCTS-ADAPT"):
                continue
            c = compact(r); c["cohort"] = coh; c["src"] = Path(s).name
            R.append(c)
    with gzip.open(out, "wt") as f:
        json.dump(R, f)
    print(coh, len(R), "records", {a: sum(r["arm"] == a for r in R) for a in ("GA-MCTS", "GA-MCTS-ADAPT")})


if __name__ == "__main__":
    main()
