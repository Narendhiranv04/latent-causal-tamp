#!/usr/bin/env python3
"""R11 pilot analysis (evaluator side, AFTER plans / checkpoints / jobs are sealed).  EXPLORATORY: development / exposed roots only.
    $PY3D analyze.py pilot DIR PRIVATE.json OUT.json [RESOURCES.jsonl]
Outcome per verified job (unchanged contract): SUCCESS iff X = 1 and endpoint Y = 1 and continuous replay = 1; other outcomes keep the guard
taxonomy (CERTIFIED_INFEASIBLE / BUDGET_NO_PLAN / OPERATIONAL_FAILURE / UNRESOLVED / ERROR / CENSORED); plans with > 6 relocations are
UNVERIFIABLE_CONTRACT_GT6 (teacher bd_core.MAX_ACTIONS = 7); NO_REPAIR = NOOP / ABSTAIN.  Only SUCCESS counts as verified success; UNKNOWN-
like statuses are never negatives (reported separately in transitions)."""
from __future__ import annotations

import collections, json, math, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent
sys.path[:0] = [str(KG), str(KG.parent), str(KG.parent.parent)]


def jl(p):
    return [json.loads(l) for l in open(p)] if Path(p).exists() else []


def q(xs, p):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, max(0, int(math.ceil(p * len(xs)) - 1)))] if xs else None


def summ(xs):
    xs = [x for x in xs if x is not None]
    return {"n": len(xs), "mean": round(statistics.mean(xs), 3) if xs else None, "median": q(xs, .5), "p90": q(xs, .9), "max": max(xs) if xs else None}


def outcome(r):
    import guard as GD
    xo = GD.outcome(r, "X")
    if xo != "SUCCESS":
        return xo
    yo = GD.outcome(r, "Y") if r.get("Y") else "NO_Y"
    if yo != "SUCCESS":
        return "Y_" + yo
    return "SUCCESS" if (r.get("REPLAY") or {}).get("replay") == 1 else "REPLAY_FAIL"


def pilot(d, private, out, resources=None):
    d = Path(d)
    PV = json.loads(Path(private).read_text())
    traces = {}
    for f in sorted(d.glob("trace_*.jsonl")):
        for r in jl(f):
            traces[(r["root_id"], r["arm"])] = r
    sel = json.loads((d / "selection.json").read_text())
    R = {r["key"]: r for r in jl(d / "phys.jsonl")}
    by_job = {k: outcome(r) for k, r in R.items()}
    job_of = {s["job"]: s for s in sel if s.get("job")}
    status = {}
    for s in sel:
        k = (s["root_id"], s["arm"], s["point"])
        st = s["status"]
        if st in ("QUEUED", "SAME_AS"):
            status[k] = by_job.get(s["job"], "UNRUN")
        else:
            status[k] = st
    meta = {}
    for rid, p in PV.items():
        rec = json.loads(Path(p["path"]).read_text())
        L = len(((rec.get("k45") or {}).get("witness") or {}).get("order") or []) or None
        meta[rid] = {"track": p["track"], "L_ref": L}
    import split_audit as SA
    _, ix = SA.load()
    for rid in meta:
        if rid in ix:
            meta[rid]["K_legacy"] = str(ix[rid]["K_legacy"])
    stratum = lambda rid: (f"DEV_L{meta[rid]['L_ref']}" if meta[rid]["track"] == "DEV_EXPOSED" else f"VAL_K{meta[rid].get('K_legacy')}")  # noqa: E731
    arms = sorted({a for _, a in traces})
    cps = {(c["root_id"], c["arm"]): c["points"] for c in jl(d / "CHECKPOINTS.jsonl")}
    res = {"label": "R11 PILOT -- EXPLORATORY (exposed DEV + STOP_DEV VAL roots; no policy selected)", "n_roots": len({r for r, _ in traces}), "arms": {}}
    for arm in arms:
        T = [traces[k] for k in sorted(traces) if k[1] == arm]
        A = {"n": len(T), "decisions": dict(collections.Counter(t["plan"]["decision"] for t in T)),
             "returned_len": dict(sorted(collections.Counter(len(t["plan"]["seq"] or []) for t in T).items())),
             "H_eff": dict(sorted(collections.Counter(t["H_eff"] for t in T).items())), "wall_s": summ([t["plan"]["wall_s"] for t in T]),
             "cpu_s": summ([t["resources"]["cpu_s"] for t in T]), "gpu_peak_mb": summ([t["resources"]["gpu_peak_mb"] for t in T]),
             "record_kb": summ([t["resources"].get("record_bytes", 0) / 1024 for t in T]), "budget_stop": sum(bool(t["plan"]["budget_stop"]) for t in T),
             "exhausted": sum(bool(t["plan"].get("exhausted")) for t in T), "stops": dict(collections.Counter(str(t["plan"]["stop"])[:40] for t in T)),
             "recon_final_ok": sum(bool(t.get("recon_final_ok")) for t in T), "x_unique": summ([(t["plan"]["counters"] or {}).get("x_unique") for t in T])}
        inc_t, n_inc = [], []
        for t in T:
            ev = [e for e in t["events"] if e["type"] == "cand"]
            pts = cps[(t["root_id"], arm)]
            inc = [p for p in pts if p["point"].startswith("inc@")]
            n_inc.append(len(inc)); inc_t.append(max((p["t"] for p in inc), default=None))
        A["n_incumbent_changes"] = summ(n_inc); A["t_last_incumbent_change_s"] = summ(inc_t)
        if arm == "GA-MCTS":
            A["n_evals"] = summ([t["plan"]["n_evals"] for t in T])
            A["evals_by_size"] = dict(sorted(collections.Counter(e["m"] for t in T for e in t["events"] if e["type"] == "eval").items()))
            A["eval_dp_kind"] = dict(collections.Counter(e["dp"] for t in T for e in t["events"] if e["type"] == "eval"))
        else:
            tt = [e for t in T for e in t["events"] if e["type"] == "temp_task"]
            A["temp_tasks"] = {"n": len(tt), "per_root": summ([sum(e["type"] == "temp_task" for e in t["events"]) for t in T]),
                               "depth": dict(sorted(collections.Counter(e["depth"] for e in tt).items())), "why": dict(collections.Counter(str(e.get("why")) for e in tt)),
                               "with_repair_call": sum(bool(e.get("repairs_call")) for e in tt),
                               "groups_scored": summ([e["repairs_call"]["n_groups"] for e in tt if e.get("repairs_call")]),
                               "a1_admissible": summ([e["repairs_call"]["n_a1"] for e in tt if e.get("repairs_call")]),
                               "admitted": summ([e["repairs_call"]["n_admitted"] for e in tt if e.get("repairs_call")]),
                               "y0": summ([e.get("y0") for e in tt])}
        # verified trajectories
        V = {}
        for t in T:
            pts = cps[(t["root_id"], arm)]
            V[t["root_id"]] = [(p["point"], p["t"], p["m"], status.get((t["root_id"], arm, p["point"]))) for p in pts]
        A["final_outcomes"] = dict(collections.Counter(next(s for pt, _, _, s in V[r] if pt == "final") for r in V))
        A["final_success"] = sum(next(s for pt, _, _, s in V[r] if pt == "final") == "SUCCESS" for r in V)
        A["final_success_by_stratum"] = {}
        for r in V:
            k = stratum(r); c = A["final_success_by_stratum"].setdefault(k, [0, 0])
            c[0] += next(s for pt, _, _, s in V[r] if pt == "final") == "SUCCESS"; c[1] += 1
        tp = [p for p in ("t1", "t2", "t5", "t10", "t20", "t30", "t60", "t120", "t180", "t300", "final") if all(any(pt == p for pt, *_ in V[r]) for r in V)]
        A["success_at_time"] = {p: sum(next(s for pt, _, _, s in V[r] if pt == p) == "SUCCESS" for r in V) for p in tp}
        A["unknown_at_time"] = {p: sum(next(s for pt, _, _, s in V[r] if pt == p) not in ("SUCCESS", "NO_REPAIR") and not str(next(s for pt, _, _, s in V[r] if pt == p)).startswith(("CERTIFIED", "BUDGET", "OPERATIONAL", "Y_", "REPLAY"))
                                    for r in V) for p in tp}
        trans = collections.Counter()
        for r in V:                                                           # consecutive time checkpoints along ONE trajectory
            st = [next(s for pt, _, _, s in V[r] if pt == p) for p in tp]
            for a_, b_ in zip(st, st[1:]):
                trans[(cls(a_), cls(b_))] += 1
        A["time_transitions"] = {f"{a}->{b}": n for (a, b), n in sorted(trans.items())}
        rescue_harm = collections.Counter()
        for r in V:
            st = [cls(next(s for pt, _, _, s in V[r] if pt == p)) for p in tp]
            for i, p in enumerate(tp[:-1]):
                rescue_harm[(p, st[i], st[-1])] += 1
        A["now_vs_final"] = {}
        for p in tp[:-1]:
            A["now_vs_final"][p] = {f"{a}->{b}": rescue_harm[(p, a, b)] for a in ("S", "F", "U", "N") for b in ("S", "F", "U", "N") if rescue_harm[(p, a, b)]}
        if arm.startswith("REC"):                                              # REC continuation over seeds (prefix of the seed loop)
            sv = collections.Counter()
            for r in V:
                fin = cls(next(s for pt, _, _, s in V[r] if pt == "final"))
                for pt, _, _, s in V[r]:
                    if pt.startswith("seed"):
                        sv[(int(pt[4:]), cls(s), fin)] += 1
            A["seed_prefix_vs_final"] = {f"seed{i}:{a}->{b}": n for (i, a, b), n in sorted(sv.items())}
        A["verified_len_success"] = dict(sorted(collections.Counter(m for r in V for pt, _, m, s in V[r] if pt == "final" and s == "SUCCESS").items()))
        res["arms"][arm] = A
    # verification cost
    cpu = [r.get("cpu_s") for r in R.values() if r.get("cpu_s") is not None]
    by_len = collections.defaultdict(list)
    for s in sel:
        if s.get("status") == "QUEUED" and s["job"] in R:
            by_len[s["m"]].append(R[s["job"]].get("cpu_s"))
    res["verification"] = {"jobs": len(R), "cpu_s": summ(cpu), "cpu_s_by_len": {m: summ(v) for m, v in sorted(by_len.items())},
                           "status_counts": dict(collections.Counter(s["status"] for s in sel)), "outcomes": dict(collections.Counter(by_job.values())),
                           "jobs_per_root": round(len(R) / max(1, res["n_roots"]), 2)}
    res["local"] = local(d)
    if resources:
        RR = jl(resources)
        res["resources"] = {"cpu_h": round(sum(r["cpu_s"] for r in RR) / 3600, 3), "gpu_process_h": round(sum(r["wall_s"] for r in RR if r["gpu"]) / 3600, 3),
                            "by_label": {r["label"]: {"wall_s": r["wall_s"], "cpu_s": r["cpu_s"], "gpu": r["gpu"]} for r in RR}}
    res["strata"] = dict(collections.Counter(stratum(r) for r in meta))
    Path(out).write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({a: {k: v for k, v in x.items() if k in ("final_success", "success_at_time", "returned_len", "decisions")} for a, x in res["arms"].items()}, indent=1))


def cls(s):
    if s == "SUCCESS":
        return "S"
    if s in ("NO_REPAIR",):
        return "N"
    if s is None or s in ("UNRUN", "UNVERIFIABLE_CONTRACT_GT6", "NOT_RUN_BUDGET", "ERROR", "CENSORED", "NO_OUTCOME") or "UNRESOLVED" in str(s):
        return "U"
    return "F"


def local(d):
    """Matched local temporary-task evidence: physical Y0 vs model y0; group X / Y_C vs model; transitions for admitted vs rejected."""
    import guard as GD
    J = json.loads((d / "jobs_local.json").read_text()) if (d / "jobs_local.json").exists() else []
    R = {r["key"]: r for f in sorted(d.glob("phys_local*.jsonl")) for r in jl(f) if not r.get("censored")}   # split run: phys_local + _A + _B
    y0 = {}
    for j in J:
        if j["kind"] == "Y_TARGET" and j["key"] in R:
            y0[(j["root_id"], j["scene"])] = (GD.outcome(R[j["key"]], "Y"), j["y0_model"])
    rows = []
    for j in J:
        if j["kind"] != "X_CHUNKED" or j["key"] not in R:
            continue
        r = R[j["key"]]
        xo, yo = GD.outcome(r, "X"), (GD.outcome(r, "Y") if r.get("Y") else None)
        Y0 = y0.get((j["root_id"], j["scene"]), (None, None))[0]
        rows.append({"tag": j["group_tag"], "Y0": Y0, "X": xo, "YC": yo, **j["model"], "y0_model": j["y0_model"], "depth": j["depth"]})
    b = lambda o: 1 if o == "SUCCESS" else (0 if o in ("CERTIFIED_INFEASIBLE", "BUDGET_NO_PLAN", "OPERATIONAL_FAILURE") else None)  # noqa: E731
    out = {"n_tasks_Y0": len(y0), "n_groups": len(rows), "Y0_outcomes": dict(collections.Counter(v[0] for v in y0.values())),
           "y0_model_vs_Y0": [[v[1], b(v[0])] for v in y0.values()], "by_tag": {}}
    for tag in ("ADM", "REJ"):
        S = [r for r in rows if r["tag"] == tag]
        tr = collections.Counter(f"{b(r['Y0'])}->{b(r['YC']) if b(r['X']) == 1 else ('X0' if b(r['X']) == 0 else 'XU')}" for r in S)
        out["by_tag"][tag] = {"n": len(S), "X": dict(collections.Counter(r["X"] for r in S)), "transitions_Y0_to_YC": dict(tr),
                              "a1_true": sum(r["a1"] for r in S), "dY_model": summ([r["dY"] for r in S]),
                              "pairs_model": [[r["py"], r["px"], r["dY"], b(r["X"]), b(r["YC"]), b(r["Y0"])] for r in S]}
    return out


if __name__ == "__main__":
    {"pilot": lambda: pilot(*sys.argv[2:])}[sys.argv[1]]()
