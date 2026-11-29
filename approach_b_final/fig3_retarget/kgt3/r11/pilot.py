#!/usr/bin/env python3
"""R11.2 bounded pilot driver: budget-only, no-early-stop traced planning -> seal -> sealed checkpoint incumbents -> evaluator jobs.
Planner side reads ONE public-only roster through r6.public_roots('r10comp') (R10.1 schema assertions); no private file is opened (audit hook).
    $PYG pilot.py plan ROSTER CONFIG OUT.jsonl --arms REC-A1,REC-PERM,GA-MCTS --H 12 --horizon 300 [--shard i/n] [--roots a,b] [--trace 1]
                       [--mexact 6 --beam 8 --top 5] [--xcap N] [--audit-open F] [--tag T]
    python pilot.py seal DIR                     -> DIR/PLANS.jsonl + SEAL (all parts), CHECKPOINTS.jsonl + SEAL (predeclared schedule)
    $PY3D pilot.py jobs DIR PRIVATE.json [CAP]   -> DIR/jobs.json (+SEAL) / selection.json: deduplicated X_CHUNKED + endpoint-Y jobs for every sealed
                                                    checkpoint incumbent (exact (root, ordered names, bounds) identity) + bounded matched
                                                    local temporary-task jobs (Y0 = Y_TARGET at the pre-action scene, X+YC = X_CHUNKED(group) from it)
    python pilot.py compare A.jsonl B.jsonl      -> flag-off vs flag-on plan parity (decision, seq, partition, E, readout counters)
Arms (budget-only reference policies; no adaptive stop):  REC-A1 = REC-ORDERED with the frozen R8C/R10 config (A1, m = 0.10, ANC64);
REC-PERM = same with the permissive diagnostic (trace.Tracer(permissive=True)); GA-MCTS = mcts_ga frozen config (c 0.2, PW, seed 0).
All at H_eff = min(H_max, eligible movers, vacant legal cells), one deadline `horizon` s (floor + search + selection inside), exact chunk DP for
m <= m_exact and the declared beam DP above (hcap)."""
from __future__ import annotations

import argparse, collections, hashlib, json, os, resource, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent
sys.path[:0] = [str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(HERE))                                   # appended: the stdlib `trace` module is never shadowed
import hcap as HC  # noqa: E402
import pwfix as PW  # noqa: E402
TR = None


def _tr():
    """kgt3/r11/trace.py loaded by path under the private name r11_trace (no shadowing of the stdlib module `trace`)."""
    import importlib.util
    if "r11_trace" not in sys.modules:
        sp = importlib.util.spec_from_file_location("r11_trace", HERE / "trace.py")
        m = importlib.util.module_from_spec(sp); sys.modules["r11_trace"] = m; sp.loader.exec_module(m)
    return sys.modules["r11_trace"]


TR = _tr()
POLICY = json.loads(Path(os.environ["R11_POLICY"]).read_text()) if os.environ.get("R11_POLICY") else None

TIMES = (1, 2, 5, 10, 20, 30, 60, 120, 180, 300)            # predeclared checkpoint times (s, from plan start)
EVALS = (16, 64, 256, 1024, 4096)                            # predeclared GA-MCTS evaluation-count checkpoints
MAX_INC = 24                                                 # distinct incumbents verified per (root, arm) at most (even subsample, declared)
MCFG = {"c": 0.2, "expand": "PW"}                            # MCTS_PROTOCOL_FREEZE.json config d3451a3badf2 (seed added per run)


def jl(p):
    return [json.loads(l) for l in open(p)] if Path(p).exists() else []


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run_one(fz, fzF, row, arm, pcfg, cfg_json, H, horizon, trace_on, xcap=None):
    import mcts_ga as MG
    import planners as PL
    import r53
    t0 = time.perf_counter()
    cfg = {**pcfg, "wall_s": float(horizon), "t_end": t0 + float(horizon)}
    if xcap:
        cfg["x_unique"] = int(xcap)
    cfg, he = HC.cfg_h(cfg, row, H)
    pf = POLICY or {}
    rc = {"coef": pf["models"]["Y0-CAL"]["coef"], "theta": pf["operating_points"]["REC-CAL|theta"]["selected_theta"]} if arm == "REC-CAL" else None
    st = {"coef": pf["models"]["G-CAL"]["coef"], "tau": pf["operating_points"]["G-CAL|GA-MCTS"]["selected_tau"], "times": list(TIMES)} if arm == "GA-MCTS-ADAPT" else None
    tr = TR.Tracer(enabled=trace_on or bool(rc or st), permissive=(arm == "REC-PERM"), rec_cal=rc, stop=st)
    fl_rec = {}
    f0 = r53.floor_fn(fzF, row)

    def floor(t_end):
        r = f0(t_end); fl_rec["t"] = round(time.perf_counter() - t0, 4); fl_rec["seq"] = (r or {}).get("seq")
        tr.floor_seq = fl_rec["seq"]
        return r
    c0 = time.process_time()
    if str(fz.dev).startswith("cuda"):
        fz.torch.cuda.reset_peak_memory_stats()
    with tr.install(fz):
        if arm in ("REC-A1", "REC-PERM", "REC-CAL"):
            fz.prop_mode = cfg_json["prop_REC"]
            orig = PL.rec
            PL.rec = tr.sink_wrap(orig, "rec")
            try:
                out = PL.plan(fz, row, "REC-ORDERED", floor, cfg)
            finally:
                PL.rec = orig
        elif arm in ("GA-MCTS", "GA-MCTS-ADAPT"):
            fz.prop_mode = cfg_json["prop_GA"]
            out = MG.plan(fz, row, floor, cfg, {**MCFG, "seed": 0}, search_fn=tr.sink_wrap(MG.search, "ga"))
        elif arm == "GA":
            fz.prop_mode = cfg_json["prop_GA"]
            orig = PL.ga
            PL.ga = tr.sink_wrap(orig, "ga")
            try:
                out = PL.plan(fz, row, "GA", floor, cfg)
            finally:
                PL.ga = orig
        else:
            raise ValueError(arm)
    fz.prop_mode = "S1"
    cpu = time.process_time() - c0
    fe = None
    if fl_rec.get("seq"):
        x = fz.score(row, [fl_rec["seq"]])[0]                               # cache hit: planners.select already re-scored the floor
        fe = {"seq": fl_rec["seq"], "partition": [len(fl_rec["seq"])], "E": -__import__("math").log(max(1e-8, x["p11"])), "kind": "production_floor"}
    keep = ("arm", "decision", "seq", "partition", "E", "kind", "long", "multi_chunk", "stop", "budget_stop", "wall_s", "floor_wall_s", "search_wall_s",
            "select_wall_s", "deadline_overrun_s", "cap_overrun", "counters", "floor_counters", "selection_readouts", "n_candidates", "incumbent_from_stop", "p_noop")
    plan = {k: out.get(k) for k in keep}
    info = out.get("info") or {}
    plan.update(mode=info.get("mode"), exhausted=info.get("exhausted"), dead_selections=info.get("dead_selections"), scores=info.get("scores"), per_size=info.get("per_size"), n_evals=info.get("n_evals"),
                iterations=info.get("iterations"), nodes=info.get("nodes"), timing=info.get("timing"), rec_stop=info.get("stop"),
                rec_counters=info.get("counters"), rec_pool=info.get("pool"))
    seeds = [s["seed"] for s in (out.get("tree") or {}).get("children", [])] if arm.startswith("REC") else []
    if trace_on:
        for e in tr.events:                                                 # REC: seed index of every candidate (seed-prefix checkpoints)
            if e["type"] == "cand" and e["c"] and e["c"].get("seed") is not None:
                e["c"]["seed_ix"] = next((i for i, s in enumerate(seeds) if [list(x) for x in s] == [list(x) for x in e["c"]["seed"]]), None)
    res = {"wall_s": round(time.perf_counter() - t0, 3), "cpu_s": round(cpu, 2), "rss_peak_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
           "gpu_peak_mb": round(fz.torch.cuda.max_memory_allocated() / 2 ** 20, 1) if str(fz.dev).startswith("cuda") else None}
    rec_extra = {"stop_event": tr.stop_event, "policy_sha": (POLICY or {}).get("sha256")}
    rec = {**rec_extra, "root_id": row["root_id"], "arm": arm, "H_max": H, "H_eff": he, "horizon": horizon, "trace_on": trace_on, "plan": plan, "floor": fe,
           "t_floor": fl_rec.get("t"), "n_seeds": len(seeds), "events": tr.events if trace_on else None, "resources": res,
           "dp": {"m_exact": HC.ACTIVE.get("m_exact"), "beam": HC.ACTIVE.get("beam"), "top": HC.ACTIVE.get("top")}}
    if trace_on:                                                            # reconstruction at the end must equal the planner's own pick
        d, p = TR.select_offline(TR.state_at(tr.events), fe, plan["p_noop"])
        rec["recon_final_ok"] = (d == plan["decision"] == "NOOP") or (p is not None and p["seq"] == plan["seq"] and p["partition"] == plan["partition"]) \
            or (p is None and plan["seq"] is None)
    return rec


def plan(a):
    import anytime as AT
    opened = set()
    if a.audit_open:
        sys.addaudithook(lambda ev, args: opened.add(str(args[0])) if ev == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)) else None)
    cfg_json, fz, fzF, pcfg = AT.load_models(a.config)
    rows = AT.roster(a.roster)
    if a.roots:
        want = set(a.roots.split(","))
        rows = [r for r in rows if r[0] in want]
    i_, n_ = (int(x) for x in a.shard.split("/"))
    arms = a.arms.split(",")
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["root_id"], r["arm"]) for r in jl(out)}
    warm = False
    with HC.install(a.mexact, a.beam, a.top), PW.install(bool(a.pwfix)), open(out, "a") as f:
        for k_, (rid, row) in enumerate(rows):
            if k_ % n_ != i_:
                continue
            if not warm:                                                    # untimed CUDA warm-up (declared, as in mcts_poc.anytime)
                fz.reset(); fz.caps = {}; fz.p_noop(row); fzF.reset(); fzF.p_noop(row); warm = True
            h = int(hashlib.sha256(f"R11P|{rid}".encode()).hexdigest(), 16)
            order = arms[h % len(arms):] + arms[:h % len(arms)]           # rotate arm order per root (interleaved timing)
            for arm in order:
                if (rid, arm) in done:
                    continue
                r = run_one(fz, fzF, row, arm, pcfg, cfg_json, a.H, a.horizon, bool(a.trace), a.xcap)
                r["tag"] = a.tag; r["pw_fix"] = bool(a.pwfix)
                s = json.dumps(r, default=str)
                r["resources"]["record_bytes"] = len(s)
                f.write(json.dumps(r, default=str) + "\n"); f.flush()
                p = r["plan"]
                print(rid, arm, p["decision"], len(p["seq"] or []), p["wall_s"], p.get("exhausted"), p.get("n_evals"), r.get("recon_final_ok"), flush=True)
    if a.audit_open:
        Path(a.audit_open).write_text(json.dumps(sorted(opened), indent=0))


# ---------------------------------------------------------------------------------------------------- sealing + checkpoints
def checkpoints(r):
    """Sealed incumbents of one (root, arm) trajectory at the predeclared schedule (times, eval counts, REC seed prefixes, every distinct
    incumbent change up to MAX_INC) -> list of {point, t, n_evals, decision, seq, partition, E, m, cid}."""
    ev, pl = r["events"] or [], r["plan"]
    pts = []
    cand_ev = [e for e in ev if e["type"] == "cand"]
    def at(tag, t=None, n=None, seeds=None):
        d, c = TR.select_offline(TR.state_at(ev, t=t, n_evals=n, seeds=seeds), r["floor"], pl["p_noop"])
        pts.append({"point": tag, "t": t, "n_evals": n, "seeds": seeds, "decision": d, "seq": c["seq"] if c else None, "partition": c["partition"] if c else None,
                    "E": c["E"] if c else None, "m": len(c["seq"]) if c else 0, "kind": c.get("kind") if c else None})
    for t in TIMES:
        if t <= r["horizon"]:
            at(f"t{t}", t=t)
    if r["arm"] == "GA-MCTS":
        for n in EVALS:
            at(f"n{n}", n=n)
    if r["arm"].startswith("REC"):
        for s in range(r["n_seeds"]):
            at(f"seed{s}", seeds=s)
    at("final")
    inc, last = [], None                                                    # every distinct incumbent along the trajectory
    for e in cand_ev:
        d, c = TR.select_offline(TR.state_at(ev, t=e["t"]), r["floor"], pl["p_noop"])
        k = json.dumps([c["seq"], c["partition"]]) if c else d
        if k != last:
            inc.append((e["t"], e["n_evals"])); last = k
    mi = int(os.environ.get("R11_MAX_INC", MAX_INC))                    # A3: MIXED / fresh evaluation verifies the time grid + final only (0)
    if len(inc) > mi:
        inc = [inc[round(i * (len(inc) - 1) / (mi - 1))] for i in range(mi)] if mi > 1 else []
    for t, n in inc:
        at(f"inc@{t}", t=t)
    return pts


def seal(d):
    d = Path(d)
    recs = {}
    for f in sorted(d.glob("trace_*.jsonl")):
        for r in jl(f):
            k = (r["root_id"], r["arm"])
            assert k not in recs, f"duplicate {k}"
            recs[k] = r
    pf = d / "PLANS.jsonl"
    with open(pf, "w") as f:
        for k in sorted(recs):
            r = recs[k]
            f.write(json.dumps({"root_id": r["root_id"], "arm": r["arm"], "H_eff": r["H_eff"], "plan": {x: r["plan"][x] for x in ("decision", "seq", "partition", "E", "kind", "wall_s", "stop", "p_noop")},
                                "recon_final_ok": r.get("recon_final_ok")}) + "\n")
    cf = d / "CHECKPOINTS.jsonl"
    with open(cf, "w") as f:
        for k in sorted(recs):
            f.write(json.dumps({"root_id": k[0], "arm": k[1], "points": checkpoints(recs[k])}) + "\n")
    for p in (pf, cf):
        Path(str(p) + ".SEAL").write_text(sha(p))
    traces = {f.name: sha(f) for f in sorted(d.glob("trace_*.jsonl"))}
    (d / "TRACES.SEAL.json").write_text(json.dumps(traces, indent=1))
    print("sealed", len(recs), sha(pf), sha(cf))


# ---------------------------------------------------------------------------------------------------- evaluator jobs (after the seal)
def jobs(d, private, cap=5000, local_per_root=6):
    """PRIVATE.json: {root_id: {"path": root file on the execution host, "goal": [r, c]}} (evaluator only; written by the relay)."""
    import r6                                                               # adds r3 / r24 (jobs24) to sys.path
    import jobs24 as J24
    d = Path(d)
    for p in ("PLANS.jsonl", "CHECKPOINTS.jsonl"):
        assert sha(d / p) == (d / (p + ".SEAL")).read_text().strip(), f"{p} not sealed"
    PV = json.loads(Path(private).read_text())
    recs = {}
    for f in sorted(d.glob("trace_*.jsonl")):
        for r in jl(f):
            if r["root_id"] in PV:                                          # roots excluded from the final private index are never evaluated
                recs[(r["root_id"], r["arm"])] = r
    seen, jb, sel = {}, [], []
    for c in jl(d / "CHECKPOINTS.jsonl"):
        rid = c["root_id"]
        if rid not in PV:                                                   # root excluded from the final private index (e.g. fresh slot-order rule): never evaluated
            continue
        r = recs[(rid, c["arm"])]
        for p in c["points"]:
            base = {"root_id": rid, "arm": c["arm"], "point": p["point"], "seq": p["seq"], "partition": p["partition"], "decision": p["decision"], "m": p["m"]}
            if p["decision"] != "REPAIR" or not p["seq"]:
                sel.append({**base, "status": "NO_REPAIR"}); continue
            lim = 12 if os.environ.get("R11_EXT") == "1" else 6               # R11_EXT=1: separate R11 evaluator extension (phys_ext.py, <= 12 relocations)
            if len(p["seq"]) > lim:                                        # historical contract: bd_core.MAX_ACTIONS = 7 (<= 6 relocations + target)
                sel.append({**base, "status": f"UNVERIFIABLE_CONTRACT_GT{lim}"}); continue
            ids = _ids(r, d)
            b = r6.bounds(p["partition"])
            k = (rid, J24.nk(J24.names("3d", ids, p["seq"])), J24.nk(b))
            key = f"R11P|{rid}|{json.dumps(p['seq'])}|{json.dumps(b)}"
            if k in seen:
                sel.append({**base, "status": "SAME_AS", "job": seen[k]}); continue
            if len(jb) >= int(cap):
                sel.append({**base, "status": "NOT_RUN_BUDGET"}); continue
            seen[k] = key
            jb.append({"key": key, "root_id": rid, "arm": c["arm"], "path": PV[rid]["path"], "kind": "X_CHUNKED", "order": J24.names("3d", ids, p["seq"]),
                       "bounds": b, "y": {"target": "t0", "goal": PV[rid]["goal"]}})
            sel.append({**base, "status": "QUEUED", "job": key})
    loc = local_jobs(recs, PV, d, local_per_root)
    jf, sf, lf = d / "jobs.json", d / "selection.json", d / "jobs_local.json"
    jf.write_text(json.dumps(jb, indent=1)); sf.write_text(json.dumps(sel, indent=1)); lf.write_text(json.dumps(loc, indent=1))
    for p in (jf, sf, lf):
        Path(str(p) + ".SEAL").write_text(sha(p))
    print(json.dumps({"queued": len(jb), "local": len(loc), "by": dict(collections.Counter(s["status"] for s in sel))}))


def _ids(r, d):
    import r6
    if not hasattr(_ids, "rows"):
        os.environ["R10_PUBLIC"] = str(d / "PUBLIC.jsonl")
        _ids.rows = {rid: row for rid, row in r6.public_roots("r10comp")}
    return _ids.rows[r["root_id"]]["inputs"]["ids"]


def local_jobs(recs, PV, d, per_root):
    """Matched local temporary-task evidence for REC traces (both REC arms; deduplicated by exact scene/task/group identity).
    Per root: up to `per_root` temporary tasks (deterministic sha order over depth-1 then deeper tasks that had a scored repair call), each with
    Y0 (Y_TARGET at the pre-action hypothetical scene) and, for its top admitted group and its top NON-admitted group by p11, an X_CHUNKED job
    of the group from that scene with the temporary-task Y (-> X and Y_C)."""
    import r6  # noqa: F401
    import jobs24 as J24
    out, seen = [], set()
    by = collections.defaultdict(list)
    for (rid, arm), r in recs.items():
        if not arm.startswith("REC"):
            continue
        for e in r["events"] or []:
            if e["type"] == "temp_task" and e.get("repairs_call") and e["repairs_call"].get("cands"):
                by[rid].append((arm, e))
    for rid, L in sorted(by.items()):
        ids = _ids({"root_id": rid}, d)
        rec = json.loads(Path(PV[rid]["path"]).read_text())
        L = sorted(L, key=lambda t: (t[1]["depth"], hashlib.sha256(f"R11L|{rid}|{t[1]['scene']}|{t[0]}".encode()).hexdigest()))
        n = 0
        for arm, e in L:
            if n >= per_root:
                break
            sk = (rid, e["scene"])
            if sk in seen:
                continue
            seen.add(sk); n += 1
            cells = {k: list(v) for k, v in rec["initial_cells"].items()}
            for o, c in e["prefix"]:
                cells[ids[o]] = [c // 6, c % 6]
            A, dd = ids[e["task"][0]], [e["task"][1] // 6, e["task"][1] % 6]
            base = {"root_id": rid, "arm": arm, "temp_id": e["id"], "scene": e["scene"], "depth": e["depth"], "y0_model": e.get("y0"), "path": PV[rid]["path"]}
            out.append({**base, "key": f"R11L|Y0|{rid}|{e['scene']}", "kind": "Y_TARGET", "cells": cells, "target": A, "goal": dd})
            cs = e["repairs_call"]["cands"]
            picks = [next((q for q in cs if q["admitted"]), None), next((q for q in cs if not q["admitted"]), None)]
            for tag, q in zip(("ADM", "REJ"), picks):
                if q is None:
                    continue
                out.append({**base, "key": f"R11L|XC|{rid}|{e['scene']}|{json.dumps(q['g'])}", "kind": "X_CHUNKED", "cells0": cells,
                            "order": J24.names("3d", ids, q["g"]), "bounds": [len(q["g"])], "y": {"target": A, "goal": dd}, "group_tag": tag,
                            "model": {k: q[k] for k in ("p11", "py", "px", "dY", "a1", "admitted", "rank_p11")}})
    return out


def compare(a, b):
    A = {(r["root_id"], r["arm"]): r for r in jl(a)}
    B = {(r["root_id"], r["arm"]): r for r in jl(b)}
    rows, ok = [], 0
    for k in sorted(set(A) & set(B)):
        pa, pb = A[k]["plan"], B[k]["plan"]
        ca = {x: v for x, v in (pa.get("counters") or {}).items() if x != "cache_hits"}
        cb = {x: v for x, v in (pb.get("counters") or {}).items() if x != "cache_hits"}
        same = pa["decision"] == pb["decision"] and pa["seq"] == pb["seq"] and pa["partition"] == pb["partition"] and \
            (pa["E"] is None and pb["E"] is None or abs((pa["E"] or 0) - (pb["E"] or 0)) <= 1e-6) and ca == cb
        to = bool(pa.get("budget_stop") or pb.get("budget_stop"))
        rows.append({"root_id": k[0], "arm": k[1], "identical": same, "timeout_any": to, "a": [pa["decision"], pa["seq"], pa["E"]], "b": [pb["decision"], pb["seq"], pb["E"]],
                     "counters_equal": ca == cb})
        ok += same
    print(json.dumps({"n": len(rows), "identical": ok, "non_identical": [r for r in rows if not r["identical"]]}, indent=1, default=str))
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("args", nargs="*")
    ap.add_argument("--arms", default="REC-A1,REC-PERM,GA-MCTS"); ap.add_argument("--H", type=int, default=12); ap.add_argument("--horizon", type=float, default=300.0)
    ap.add_argument("--shard", default="0/1"); ap.add_argument("--roots", default=None); ap.add_argument("--trace", type=int, default=1)
    ap.add_argument("--mexact", type=int, default=None); ap.add_argument("--beam", type=int, default=None); ap.add_argument("--top", type=int, default=None)
    ap.add_argument("--xcap", type=int, default=None); ap.add_argument("--audit-open", default=None); ap.add_argument("--tag", default="pilot")
    ap.add_argument("--pwfix", type=int, default=1)
    a = ap.parse_args()
    if a.cmd == "plan":
        a.roster, a.config, a.out = a.args[:3]
        plan(a)
    elif a.cmd == "seal":
        seal(a.args[0])
    elif a.cmd == "jobs":
        jobs(*a.args)
    elif a.cmd == "compare":
        compare(*a.args)
