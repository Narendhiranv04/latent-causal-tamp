#!/usr/bin/env python3
"""R12 ordered-vs-assignment MCTS driver (planning side; public rows only; no evaluator file is opened -- audit hook).
    $PYG ova.py plan ROSTER CONFIG OUT.jsonl --arms A-ORDERED,B-ASSIGN --seed S --H 12 --horizon 300 [--shard i/n] [--roots a,b] [--audit-open F]
    python ova.py seal DIR            -> pilot.seal (PLANS / CHECKPOINTS at the predeclared time grid + final, sealed)
    $PY3D ova.py jobs DIR PRIVATE.json [CAP]  -> pilot.jobs (R11_EXT_12 contract: X_CHUNKED with the plan's own bounds + endpoint Y + replay)
Arms (primary controlled comparison; NO short-horizon production floor in either arm; no adaptive stop; same seed rule):
  A-ORDERED = ordered_mcts (singleton X / endpoint Y, partition [1]*m -> q_ref after every relocation)
  B-ASSIGN  = mcts_poc.mcts_ga unchanged (production LEGOLAS GA-MCTS: canonical assignments, p11 <= 3, exact chunk DP <= 8 (hcap), R11 pwfix)
Shared: frozen R10 main config (cVAE S1 top-4 pool, X/Y 3d_G1_hi_base_s2), H_eff = min(H_max, movers, vacant legal cells), MCTS config
{c 0.2, PW, pw_k 2, pw_alpha 0.5, batch 32, w_y 1, w_x 1, w_r .25, tau .1, y_prior_frac .5}, one deadline `horizon` (search + selection),
production NOOP gate + argmin selection; anytime incumbents are exact truncations of the same trace (timestamped sink)."""
from __future__ import annotations

import argparse, hashlib, json, math, os, resource, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent.parent
sys.path[:0] = [str(HERE), str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(KG / "r11"))
os.environ.setdefault("R11_MAX_INC", "0")                    # verify the time grid + final only (A3 convention)
os.environ.setdefault("R11_EXT", "1")                        # <= 12 relocations (R11_EXT_12 evaluator contract)
import pilot as PI  # noqa: E402  (R11 pilot: Tracer, seal, checkpoints, jobs)
import hcap as HC  # noqa: E402
import pwfix as PW  # noqa: E402

TR = PI.TR
ARMS = ("A-ORDERED", "B-ASSIGN")
MCFG = dict(PI.MCFG)                                         # {"c": 0.2, "expand": "PW"} on top of mcts_ga.MCFG
M_EXACT = 8
PROG_EVERY = 1.0


def _instrument(S, tr):
    """Instance-level evaluate wrapper: evaluation counter for the trace + a progress event at most every PROG_EVERY s (no model call)."""
    orig = S.evaluate
    last = [-1e9]

    def evaluate(xs):
        out = orig(xs)
        tr.n_evals += len(xs)
        now = time.perf_counter()
        if now - last[0] >= PROG_EVERY:
            last[0] = now
            tr.log({"type": "prog", "nodes": S.nodes, "iters": S.iters, "batches": S.fz.c.get("batches", 0),
                    "sets": len(S.sets) if hasattr(S, "sets") else len(S.evals)})
        return out
    S.evaluate = evaluate


def make_search(arm, tr, hold):
    import mcts_ga as MG
    import ordered_mcts as OM
    import planners as PL
    cls = OM.OSearch if arm == "A-ORDERED" else MG.Search

    def search(fz, row0, mode, cfg=None, log=None, sink=None):
        cfg = {**PL.CFG, **(cfg or {})}
        S = cls(fz, row0, cfg, sink)
        hold["S"] = S
        _instrument(S, tr)
        return S.run()
    return tr.sink_wrap(search, "ga")


def search_stats(arm, S):
    """Search-side counters (both arms; same names where the quantity is shared)."""
    if S is None:
        return None
    tm = {k: round(v, 3) for k, v in S.tm.items()}
    if arm == "A-ORDERED":
        st = S.stats()
        st.update(n_p11_orders=0, guidance_s=round(tm["prior_y"] + tm["prefetch"], 3), neural_eval_s=round(tm["eval_x"] + tm["eval_y"], 3),
                  dp_s=0.0, combine_s=tm["eval_combine"])
        return st
    from math import factorial
    ps = S.info.get("per_size", {})
    sizes = {int(k): v["evaluated"] for k, v in ps.items()}
    return {"n_evals": len(S.evals), "n_sets": len(S.evals), "n_orders": None, "n_p11_orders": sum(factorial(m) * n for m, n in sizes.items() if m <= 3),
            "iterations": S.iters, "nodes": S.nodes, "dead_selections": S.dead, "pw_unstick": S.__dict__.get("pw_unstick", 0),
            "scores": {**S.T.n, "dp_lookups": S.T.dp_lookups}, "timing": tm, "evaluated_by_size": sizes,
            "guidance_s": round(tm["prior_y"] + tm["prefetch"], 3), "neural_eval_s": round(tm["eval_y"] + tm["eval_short"] + tm["eval_need"], 3),
            "dp_s": tm["eval_dp"], "combine_s": 0.0}


def run_one(fz, row, arm, pcfg, cfg_json, H, horizon, seed, xcap=None):
    import mcts_ga as MG
    import ordered_mcts as OM
    t0 = time.perf_counter()
    cfg = {**pcfg, "wall_s": float(horizon), "t_end": t0 + float(horizon)}
    if xcap:                                                          # gate-only deterministic readout cap (never in the benchmark)
        cfg["x_unique"] = int(xcap)
    cfg, he = HC.cfg_h(cfg, row, H)
    tr = TR.Tracer(enabled=True)
    tr.fz, tr.t0 = fz, t0
    hold = {}
    c0 = time.process_time()
    if str(fz.dev).startswith("cuda"):
        fz.torch.cuda.reset_peak_memory_stats()
    mc = {**MCFG, "seed": int(seed)}
    fz.reset(); fz.caps = {}
    pn = fz.p_noop(row)                                               # PRE-SEARCH NOOP GATE (declared, both arms): planners.select returns NOOP
    if pn >= pcfg["rule"]["noop_gate"]:                               # iff p_noop(S0) >= gate, independently of every candidate -> the search
        if str(fz.dev).startswith("cuda"):                            # cannot change the decision; it is skipped (compute saving only)
            fz.torch.cuda.synchronize()
        w = round(time.perf_counter() - t0, 3)
        plan = {"arm": arm, "decision": "NOOP", "seq": None, "partition": None, "E": None, "kind": None, "p_noop": pn, "wall_s": w, "search_wall_s": 0.0,
                "select_wall_s": w, "deadline_overrun_s": 0.0, "budget_stop": False, "stop": None, "counters": dict(fz.c), "n_candidates": 0,
                "search_skipped": "PRE_SEARCH_NOOP_GATE"}
        return {"root_id": row["root_id"], "arm": arm, "seed": int(seed), "H_max": H, "H_eff": he, "horizon": horizon, "plan": plan, "floor": None,
                "fallback": "DISABLED", "n_seeds": 0, "events": [], "search": None, "mcfg": mc, "recon_final_ok": True,
                "resources": {"wall_s": w, "cpu_s": round(time.process_time() - c0, 2)}, "dp": None}
    fz.prop_mode = cfg_json["prop_GA"]
    try:
        if arm == "A-ORDERED":
            out = OM.plan(fz, row, None, cfg, mc, search_fn=make_search(arm, tr, hold))
        elif arm == "B-ASSIGN":
            out = MG.plan(fz, row, None, cfg, mc, search_fn=make_search(arm, tr, hold))
            out["arm"] = "B-ASSIGN"
        else:
            raise ValueError(arm)
    finally:
        fz.prop_mode = "S1"
    cpu = time.process_time() - c0
    keep = ("arm", "decision", "seq", "partition", "E", "kind", "long", "multi_chunk", "stop", "budget_stop", "wall_s", "floor_wall_s", "search_wall_s",
            "select_wall_s", "deadline_overrun_s", "cap_overrun", "counters", "floor_counters", "selection_readouts", "n_candidates", "incumbent_from_stop", "p_noop")
    plan = {k: out.get(k) for k in keep}
    info = out.get("info") or {}
    plan.update(mode=info.get("mode"), exhausted=info.get("exhausted"), per_size=info.get("per_size"), by_size=info.get("by_size"),
                assign_upper_bound=info.get("assign_upper_bound"), D4=info.get("D4"))
    res = {"wall_s": round(time.perf_counter() - t0, 3), "cpu_s": round(cpu, 2), "rss_peak_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
           "gpu_peak_mb": round(fz.torch.cuda.max_memory_allocated() / 2 ** 20, 1) if str(fz.dev).startswith("cuda") else None}
    rec = {"root_id": row["root_id"], "arm": arm, "seed": int(seed), "H_max": H, "H_eff": he, "horizon": horizon, "plan": plan, "floor": None,
           "fallback": "DISABLED", "n_seeds": 0, "events": tr.events, "search": search_stats(arm, hold.get("S")), "resources": res,
           "dp": {"m_exact": HC.ACTIVE.get("m_exact"), "beam": HC.ACTIVE.get("beam"), "top": HC.ACTIVE.get("top")}, "mcfg": mc}
    d, p = TR.select_offline(TR.state_at(tr.events), None, plan["p_noop"])
    rec["recon_final_ok"] = (d == plan["decision"] == "NOOP") or (p is not None and p["seq"] == plan["seq"] and p["partition"] == plan["partition"]) \
        or (p is None and plan["seq"] is None)
    return rec


def plan(a):
    import anytime as AT
    opened = set()
    if a.audit_open:
        sys.addaudithook(lambda ev, args: opened.add(str(args[0])) if ev == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)) else None)
    import learn as LN
    cfg_json = json.loads(Path(a.config).read_text())["3d"]
    fz, net = LN.load("3d", cfg_json["spec"]); fz.net = net          # no floor model is loaded (fallback disabled in both arms)
    pcfg = {"rule": {**AT.PL.CFG["rule"]}, "rec": dict(AT.PL.CFG["rec"])}
    rows = AT.roster(a.roster)
    if a.roots:
        want = set(a.roots.split(","))
        rows = [r for r in rows if r[0] in want]
    i_, n_ = (int(x) for x in a.shard.split("/"))
    arms = a.arms.split(",")
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["root_id"], r["arm"]) for r in PI.jl(out)}
    warm = False
    with HC.install(M_EXACT, None, None), PW.install(True), open(out, "a") as f:
        for k_, (rid, row) in enumerate(rows):
            if k_ % n_ != i_:
                continue
            if not warm:                                                  # untimed CUDA warm-up (declared)
                fz.reset(); fz.caps = {}; fz.p_noop(row); warm = True
            h = int(hashlib.sha256(f"R12OVA|{a.seed}|{rid}".encode()).hexdigest(), 16)
            order = arms[h % len(arms):] + arms[:h % len(arms)]
            for arm in order:
                if (rid, arm) in done:
                    continue
                r = run_one(fz, row, arm, pcfg, cfg_json, a.H, a.horizon, a.seed, a.xcap)
                r["tag"] = a.tag; r["host"] = os.uname().nodename; r["utc_end"] = time.strftime("%FT%TZ", time.gmtime())
                f.write(json.dumps(r, default=str) + "\n"); f.flush()
                p = r["plan"]
                print(rid, arm, p["decision"], len(p["seq"] or []), p["wall_s"], p.get("exhausted"), (r["search"] or {}).get("n_evals"), r["recon_final_ok"], flush=True)
    if a.audit_open:
        Path(a.audit_open).write_text(json.dumps(sorted(opened), indent=0))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("args", nargs="*")
    ap.add_argument("--arms", default="A-ORDERED,B-ASSIGN"); ap.add_argument("--H", type=int, default=12); ap.add_argument("--horizon", type=float, default=300.0)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--shard", default="0/1"); ap.add_argument("--roots", default=None)
    ap.add_argument("--audit-open", default=None); ap.add_argument("--tag", default="ova"); ap.add_argument("--xcap", type=int, default=None)
    a = ap.parse_args()
    if a.cmd == "plan":
        a.roster, a.config, a.out = a.args[:3]
        plan(a)
    elif a.cmd == "seal":
        PI.seal(a.args[0])
    elif a.cmd == "jobs":
        PI.jobs(*a.args)
