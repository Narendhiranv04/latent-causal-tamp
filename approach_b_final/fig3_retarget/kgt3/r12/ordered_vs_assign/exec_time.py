#!/usr/bin/env python3
"""R12 Table I(g): PHYSICAL EXECUTION time of the returned plans (A ordered/singleton vs B assignment/chunked), separate from planning time.
    python exec_time.py jobs EXPORT_DIR PRIVATE.json OUT_DIR        -> deduplicated R11_EXT_12 jobs for every @final REPAIR plan (seeds 0-2) of the
                                                                       paper cohorts (comp99 + test370 corrective K1-K3), each with its OWN bounds
    $PY3D phys_ext.py work OUT_DIR/jobs.json OUT_DIR/phys.jsonl 4 20 100000 50   (ONE host, fresh FIG3_STORE: deterministic re-verification)
    $PY3D exec_time.py time OUT_DIR STORE PRIVATE.json OUT_PREFIX    -> EXEC_TIME_*.json / .md
Executed motion = every joint path the verifier planned and executed: each relocation's pick/transit/place path (X move witness 'q'), every
return to q_ref (X connector witness 'connector_q', one per reset boundary) and the final target pick/place (Y witness 'q').
Time parameterisation (ONE scheme, both arms): xArm7 joint limits, v_max = 3.14 rad/s (180 deg/s) and a_max = 10 rad/s^2 on every joint;
each witness path is executed as ONE rest-to-rest motion along its joint waypoints: path speed limited so no joint exceeds v_max
(duration_cruise = sum_i max_j |dq_ij| / v_max) plus a trapezoidal ramp at start and stop (t_ramp = v_max / a_max each, triangular when the
path is too short).  Waypoints are the verifier's own (no re-planning, no smoothing).  Path length: joint-space (sum of L2 |dq|, rad).
Re-verification outcome vs the registry outcome of the same plan: OUT_DIR/registry_extract.jsonl.gz if present (mismatches listed).\nEE path length is NOT reported (forward kinematics of the teacher model not loaded here; stated as a limitation)."""
import collections, glob, json, math, random, statistics as st, sys
from pathlib import Path

VMAX, AMAX = 3.14, 10.0


def seg_time(q):
    import numpy as np
    q = np.asarray(q, float)
    if len(q) < 2:
        return 0.0, 0.0
    d = np.abs(np.diff(q, axis=0))
    L = float(d.max(axis=1).sum())                                  # slowest-joint path parameter (rad)
    jl = float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum())
    dr = VMAX * VMAX / AMAX                                         # distance used by accel + decel ramps
    t = 2 * math.sqrt(L / AMAX) if L < dr else L / VMAX + VMAX / AMAX
    return t, jl


def jobs(exp, priv, out):
    PV = json.loads(Path(priv).read_text())
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    jb, sel, seen = [], [], set()
    for f in sorted(glob.glob(f"{exp}/comp99_s*.jsonl") + glob.glob(f"{exp}/test370_s*.jsonl")):
        for l in open(f):
            r = json.loads(l)
            if r["method"] not in ("A@final", "B@final"):
                continue
            pv = PV[r["root_id"]]
            K = f"L{pv['L_ref']}" if pv.get("track") == "BENCH_COMP_3D" else f"K{pv['K_legacy']}"
            if K not in ("K1", "K2", "K3", "L4", "L5"):
                continue
            base = {"root_id": r["root_id"], "arm": r["method"][0], "seed": r["seed"], "cohort": r["cohort"], "K": K, "decision": r["decision"],
                    "plan_wall_s": r.get("plan_wall_s"), "t_incumbent_s": r.get("t_incumbent_s")}
            if r["decision"] != "REPAIR" or not r["moves"]:
                sel.append({**base, "job": None}); continue
            order = [[m["object_id"], [m["destination_cell"] // 6, m["destination_cell"] % 6]] for m in r["moves"]]
            key = f"R12EXEC|{r['root_id']}|{json.dumps(order)}|{json.dumps(r['bounds'])}"
            sel.append({**base, "job": key, "m": len(order), "bounds": r["bounds"]})
            if key not in seen:
                seen.add(key)
                jb.append({"key": key, "root_id": r["root_id"], "path": pv["path"], "kind": "X_CHUNKED", "order": order, "bounds": r["bounds"],
                           "y": {"target": "t0", "goal": pv["goal"]}})
    (out / "jobs.json").write_text(json.dumps(jb)); (out / "selection.json").write_text(json.dumps(sel))
    print(len(jb), "jobs", len(sel), "rows")


def wit(store, h):
    import numpy as np
    f = Path(store) / "witnesses" / h[:2] / f"{h}.npz"
    return np.load(f, allow_pickle=True) if f.exists() else None


def exec_of(r, store):
    """-> dict(exec_s, move_s, reset_s, target_s, resets, joint_path_rad, missing) from the verifier's recorded witnesses."""
    o = {"move_s": 0.0, "reset_s": 0.0, "target_s": 0.0, "resets": 0, "joint_path_rad": 0.0, "missing": 0}
    for t in (r.get("X") or {}).get("trace") or []:
        w = wit(store, t.get("witness") or "")
        if w is None:
            o["missing"] += 1; continue
        if t.get("kind") == "connector":
            q = w["connector_q"] if "connector_q" in w.files else w["q"]; k = "reset_s"; o["resets"] += 1
        else:
            q = w["q"]; k = "move_s"
        tt, jl = seg_time(q); o[k] += tt; o["joint_path_rad"] += jl
    y = r.get("Y") or {}
    if y.get("witness"):
        w = wit(store, y["witness"])
        if w is None:
            o["missing"] += 1
        else:
            tt, jl = seg_time(w["q"] if "q" in w.files else w["connector_q"]); o["target_s"] += tt; o["joint_path_rad"] += jl
    o["exec_s"] = o["move_s"] + o["reset_s"] + o["target_s"]
    return o


def ok(r):
    return (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1


def boot_ci(d, B=4000):
    if not d:
        return None
    rng = random.Random(0); n = len(d)
    m = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return [round(m[int(.025 * B)], 2), round(m[int(.975 * B) - 1], 2)]


def timing(outd, store, priv, prefix):
    outd = Path(outd)
    ph = {}
    for l in open(outd / "phys.jsonl"):
        r = json.loads(l)
        if not r.get("censored"):
            ph[r["key"]] = r
    sel = json.loads((outd / "selection.json").read_text())
    rows = []
    for s in sel:
        r = ph.get(s["job"]) if s["job"] else None
        e = exec_of(r, store) if r else None
        rows.append({**s, "verified": r is not None, "success": bool(r and ok(r)),
                     "x_ok": bool(r and (r.get("X") or {}).get("x") == 1), **({k: round(v, 3) if isinstance(v, float) else v for k, v in e.items()} if e else {})})
    reg = {}                                                        # registry outcome of the SAME plan (original verification), if supplied
    rf = outd / "registry_extract.jsonl.gz"
    if rf.exists():
        import gzip
        for l in gzip.open(rf, "rt"):
            if '@final"' not in l:
                continue
            x = json.loads(l)
            if x.get("arm") in ("A@final", "B@final"):
                reg[(x["root_id"], x["arm"][0], x["seed"])] = x["outcome"]
    mm = collections.Counter()
    for r in rows:
        o = reg.get((r["root_id"], r["arm"], r["seed"]))
        r["registry_outcome"] = o
        if r["job"] and r["verified"] and o is not None:
            r["mismatch"] = (o == "success") != r["success"]
            mm["mismatch" if r["mismatch"] else "match"] += 1
        elif r["job"] and r["verified"]:
            mm["no_registry_row"] += 1
    Path(f"{prefix}_PER_PLAN.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    S = {"scheme": {"robot": "xArm7 (verifier robot)", "v_max_rad_s": VMAX, "a_max_rad_s2": AMAX, "profile": "rest-to-rest per witness path, slowest-joint "
                    "speed-limited cruise + trapezoidal/triangular ramps", "waypoints": "verifier witnesses (unchanged)"},
         "contract": "R11_EXT_12 re-verification with each plan's own bounds, one host", "groups": {}}

    def agg(R, key):
        v = [r[key] for r in R if r.get(key) is not None]
        return {"n": len(v), "mean": round(st.mean(v), 2), "median": round(st.median(v), 2)} if v else None
    for scope in ("success_only", "all_attempted_x_ok"):
        for K in ("ALL", "K1", "K2", "K3", "L4", "L5"):
            g = {}
            for a in "AB":
                R = [r for r in rows if r["arm"] == a and r["verified"] and (K == "ALL" or r["K"] == K) and (r["success"] if scope == "success_only" else r["x_ok"])]
                g[a] = {k: agg(R, k) for k in ("exec_s", "move_s", "reset_s", "target_s", "resets", "joint_path_rad", "m", "plan_wall_s", "t_incumbent_s")}
            pa = {}
            for r in rows:
                if r["verified"] and (K == "ALL" or r["K"] == K) and (r["success"] if scope == "success_only" else r["x_ok"]):
                    pa.setdefault((r["root_id"], r["seed"]), {})[r["arm"]] = r["exec_s"]
            d = [v["A"] - v["B"] for v in pa.values() if "A" in v and "B" in v]
            g["paired_A_minus_B_exec_s"] = {"n": len(d), "mean": round(st.mean(d), 2) if d else None, "median": round(st.median(d), 2) if d else None, "ci95": boot_ci(d)}
            S["groups"][f"{scope}|{K}"] = g
    S["counts"] = dict(collections.Counter((r["arm"], r["verified"], r["success"]) for r in rows).items()).__repr__()
    S["reverify_vs_registry"] = {"counts": dict(mm), "registry_file": str(rf) if rf.exists() else None,
                                 "mismatched_rows": [{k: r[k] for k in ("root_id", "arm", "seed", "K", "success", "registry_outcome")} for r in rows if r.get("mismatch")]}
    S["missing_witnesses"] = sum(r.get("missing", 0) for r in rows)
    Path(f"{prefix}_SUMMARY.json").write_text(json.dumps(S, indent=1))
    md = ["# R12 Table I(g): physical execution time, A (ordered singleton) vs B (assignment, chunked)", "", f"Scheme: {json.dumps(S['scheme'])}", "",
          "| scope | K | A exec s (med/mean, n) | B exec s (med/mean, n) | A resets med | B resets med | A joint path rad med | B joint path rad med | paired A-B exec s mean [95% CI] (n) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for k, g in S["groups"].items():
        sc, K = k.split("|")
        f = lambda a, x: "--" if not g[a][x] else f"{g[a][x]['median']}/{g[a][x]['mean']} ({g[a][x]['n']})"  # noqa: E731
        m = lambda a, x: "--" if not g[a][x] else g[a][x]["median"]  # noqa: E731
        p = g["paired_A_minus_B_exec_s"]
        md.append(f"| {sc} | {K} | {f('A', 'exec_s')} | {f('B', 'exec_s')} | {m('A', 'resets')} | {m('B', 'resets')} | {m('A', 'joint_path_rad')} | {m('B', 'joint_path_rad')} | {p['mean']} {p['ci95']} ({p['n']}) |")
    Path(f"{prefix}_SUMMARY.md").write_text("\n".join(md) + "\n")
    md.append(f"\nRe-verification vs registry (same plan, same contract): {dict(mm)}")
    Path(f"{prefix}_SUMMARY.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[-12:]))


if __name__ == "__main__":
    {"jobs": jobs, "time": timing}[sys.argv[1]](*sys.argv[2:])
