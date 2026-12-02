#!/usr/bin/env python3
"""R13 Phase C: controlled profiling of X/Y chunk scoring (frozen R10 models, sha-asserted; DEV gate roots only, never comp99).
    python bench.py plan  ROSTER CONFIG OUT.jsonl --roots a,b --xcap N      instrumented production GA-MCTS (ova B-ASSIGN = mcts_ga) with a
                                                                          deterministic readout cap: wall split into views.rebase / XY.make_view /
                                                                          XY.collate / net.coeffs (device-synchronised) / rest of eval_need / search
    python bench.py batch ROSTER CONFIG OUT.jsonl --roots a --xcap N        replays the recorded (scene U, chunks) batches of one capped run:
                                                                          per-scene scoring (production) vs cross-scene batched forward (K scenes / call)
Env as the R12 ova jobs (g2env.sh): R7_ROOT, R7_CVAE_3D, R7_Q2_SCALERS_3D, R10_STRICT=1, R7_SHA_*_3D, FIG3_BUNDLE; BENCH_DEV=cpu forces CPU
(laptop CPU lane), else cuda.  Single thread (OMP/MKL=1).  Nothing is written outside OUT."""
import json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = Path(os.environ.get("BENCH_KG", str(HERE.parent)))
OVA = KG / "r12" / "ordered_vs_assign"
sys.path[:0] = [str(HERE), str(OVA), str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(KG / "r11"))
os.environ.setdefault("R11_MAX_INC", "0"); os.environ.setdefault("R11_EXT", "1")
CPU = os.environ.get("BENCH_DEV") == "cpu"

import torch  # noqa: E402
torch.set_num_threads(1)
if CPU:                                                                 # map every hard-coded "cuda" to the CPU (laptop CPU lane only)
    def _fix(a):
        return "cpu" if (isinstance(a, str) and a.startswith("cuda")) or (isinstance(a, torch.device) and a.type == "cuda") else a
    _mto, _tto, _load = torch.nn.Module.to, torch.Tensor.to, torch.load
    torch.nn.Module.to = lambda self, *a, **k: _mto(self, *[_fix(x) for x in a], **{kk: _fix(v) for kk, v in k.items()})
    torch.Tensor.to = lambda self, *a, **k: _tto(self, *[_fix(x) for x in a], **{kk: _fix(v) for kk, v in k.items()})
    torch.nn.Module.cuda = lambda self, *a, **k: self
    torch.load = lambda *a, **k: _load(*a, **{**k, "map_location": "cpu"})
    _gen = torch.Generator
    torch.Generator = lambda device="cpu": _gen(device=_fix(device))
    _tz, _te, _tt = torch.zeros, torch.empty, torch.tensor
    for nm in ("zeros", "ones", "empty", "tensor", "arange", "full", "as_tensor", "randn", "rand", "zeros_like", "ones_like", "full_like", "eye", "linspace"):
        f = getattr(torch, nm)
        setattr(torch, nm, (lambda f: lambda *a, **k: f(*a, **{kk: _fix(v) for kk, v in k.items()}))(f))


def sync():
    if not CPU:
        torch.cuda.synchronize()
    return time.perf_counter()


T = {"rebase": 0.0, "make_view": 0.0, "collate": 0.0, "forward": 0.0, "need": 0.0, "score_calls": 0, "forward_calls": 0, "rebase_calls": 0}
REC = []                                                               # recorded need() batches (scene row, chunk list) for 'batch'


def instrument(fz, record=False):
    import views as V
    import xy as XY
    import compose as CP
    r0, mv0, co0 = V.rebase, XY.make_view, XY.collate

    def rebase(*a, **k):
        t = time.perf_counter(); out = r0(*a, **k); T["rebase"] += time.perf_counter() - t; T["rebase_calls"] += 1
        return out

    def make_view(*a, **k):
        t = time.perf_counter(); out = mv0(*a, **k); T["make_view"] += time.perf_counter() - t
        return out

    def collate(*a, **k):
        t = sync(); out = co0(*a, **k); T["collate"] += sync() - t
        return out
    V.rebase, XY.make_view, XY.collate = rebase, make_view, collate
    net = fz.net
    c0 = net.coeffs

    def coeffs(b):
        t = sync(); out = c0(b); T["forward"] += sync() - t; T["forward_calls"] += 1
        return out
    net.coeffs = coeffs
    n0 = CP.Scores.need

    def need(self, reqs):
        t = time.perf_counter()
        if record:
            by = {}
            for U, C in reqs:
                if (U, C) not in self.px:
                    by.setdefault(U, set()).add(C)
            for U in sorted(by, key=lambda u: json.dumps(sorted(u))):
                REC.append((sorted([list(a) for a in U]), [[list(a) for a in c] for c in sorted(by[U])]))
        out = n0(self, reqs); T["need"] += time.perf_counter() - t
        return out
    CP.Scores.need = need


def load(cfg):
    import learn as LN
    cfg_json = json.loads(Path(cfg).read_text())["3d"]
    fz, net = LN.load("3d", cfg_json["spec"]); fz.net = net
    if CPU:
        fz.dev = "cpu"
    return fz, cfg_json


def plan(a, record=False):
    import ova as OV
    import anytime as AT
    import hcap as HC
    import pwfix as PW
    fz, cfg_json = load(a.config)
    instrument(fz, record)
    if os.environ.get("BENCH_BSCORE") == "1":                          # R13 batched X scoring (installed after the timers: need() is wrapped)
        import bscore as BS
        import compose as CP
        n_wrapped = CP.Scores.need

        def need_b(self, reqs, _w=n_wrapped):
            t = time.perf_counter(); BS.need_batched(self, reqs); T["need"] += time.perf_counter() - t
        CP.Scores.need = need_b
    pcfg = {"rule": {**AT.PL.CFG["rule"]}, "rec": dict(AT.PL.CFG["rec"])}
    rows = [r for r in AT.roster(a.roster) if r[0] in set(a.roots.split(","))]
    out = []
    with HC.install(OV.M_EXACT, None, None), PW.install(True):
        fz.reset(); fz.caps = {}; fz.p_noop(rows[0][1])                 # untimed warm-up (as ova)
        for rid, row in rows:
            for k in T:
                T[k] = 0 if isinstance(T[k], int) else 0.0
            c0 = time.process_time(); t0 = sync()
            r = OV.run_one(fz, row, "B-ASSIGN", pcfg, cfg_json, 12, a.horizon, 0, a.xcap)
            w = sync() - t0
            p, s = r["plan"], r["search"] or {}
            sc = s.get("scores") or {}
            rec = {"root_id": rid, "host": os.uname().nodename, "bscore": os.environ.get("BENCH_BSCORE") == "1", "dev": "cpu" if CPU else torch.cuda.get_device_name(0), "conc": int(os.environ.get("BENCH_CONC", "1")),
                   "xcap": a.xcap, "wall_s": round(w, 3), "cpu_s": round(time.process_time() - c0, 2), "n_evals": s.get("n_evals"), "E": p.get("E"), "seq": p.get("seq"),
                   "x_unique_need": sc.get("x_unique"), "scenes": sc.get("scenes"), "counters": p.get("counters"), "timing": s.get("timing"),
                   "split_s": {k: round(v, 4) if isinstance(v, float) else v for k, v in T.items()}}
            X = sc.get("x_unique") or 0
            if X:
                rec["ms_per_readout_need"] = round(1000 * T["need"] / X, 4)
                rec["ms_per_scene_need"] = round(1000 * T["need"] / max(1, sc.get("scenes") or 1), 3)
            out.append(rec)
            print(json.dumps({k: rec[k] for k in ("root_id", "wall_s", "n_evals", "x_unique_need", "scenes", "split_s", "ms_per_readout_need")}), flush=True)
    with open(a.out, "a") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    return fz


def batch(a):
    """Cross-scene batching upper bound: same (U, chunks) work, K scenes per forward."""
    import views as V
    import xy as XY
    fz = plan(a, record=True)
    rows = dict(__import__("anytime").roster(a.roster))
    row0 = rows[a.roots.split(",")[0]]
    reqs = REC[: a.nmax]
    inp0 = row0["inputs"]
    P = lambda inp, c: tuple(inp["cell_xy"][str(int(c))])  # noqa: E731
    res = {"root_id": row0["root_id"], "n_scenes": len(reqs), "n_readouts": sum(len(c) for _, c in reqs), "dev": "cpu" if CPU else torch.cuda.get_device_name(0), "K": {}}
    for K in (1, 4, 16, 64):
        t_view = t_fw = t_col = t_cpu = 0.0
        t0 = sync()
        for i in range(0, len(reqs), K):
            grp = reqs[i:i + K]
            views = []
            ta = time.perf_counter()
            for U, Cs in grp:
                S = V.rebase(row0, U)
                inp = S["inputs"]
                xs = [[(int(o), P(inp, d)) for o, d in c] for c in Cs]
                v, _, xm = XY.make_view(S["root_id"], inp["xy0"], inp["attrs"], inp["tid"], inp["goal"], inp["base"], inp["ctx"], [], xs, XY._NoGeo)
                views.append(v)
            tb = sync()
            b, _ = XY.collate(views, device=fz.dev, dtype=torch.float32)
            tc = sync()
            with torch.inference_mode():
                C = fz.net.coeffs(b)
            td = sync()
            _ = (C["b"].double().cpu(), C["a"].double().cpu(), C["w"].double().cpu())
            te = sync()
            t_view += tb - ta; t_col += tc - tb; t_fw += td - tc; t_cpu += te - td
        W = sync() - t0
        res["K"][K] = {"wall_s": round(W, 4), "ms_per_scene": round(1000 * W / len(reqs), 4), "ms_per_readout": round(1000 * W / res["n_readouts"], 4),
                       "view_s": round(t_view, 4), "collate_s": round(t_col, 4), "forward_s": round(t_fw, 4), "to_cpu_s": round(t_cpu, 4)}
        print(K, json.dumps(res["K"][K]), flush=True)
    with open(a.out, "a") as f:
        f.write(json.dumps({"batch": res}) + "\n")


def eq(a):
    """Equivalence + timing: the same capped production planner with production Scores.need vs bscore.need_batched (alternating order)."""
    import ova as OV
    import anytime as AT
    import hcap as HC
    import pwfix as PW
    import mcts_ga as MG
    import compose as CP
    import bscore as BS
    fz, cfg_json = load(a.config)
    pcfg = {"rule": {**AT.PL.CFG["rule"]}, "rec": dict(AT.PL.CFG["rec"])}
    rows = [r for r in AT.roster(a.roster) if r[0] in set(a.roots.split(","))]
    hold = {}
    init0 = MG.Search.__init__

    def init(self, *x, **k):
        init0(self, *x, **k); hold["S"] = self
    MG.Search.__init__ = init
    out = []
    with HC.install(OV.M_EXACT, None, None), PW.install(True):
        fz.reset(); fz.caps = {}; fz.p_noop(rows[0][1])
        for rid, row in rows:
            res = {}
            for mode in (("orig", "batched") if hash(rid) % 2 else ("batched", "orig")):
                with BS.install(mode == "batched"):
                    t0 = sync(); c0 = time.process_time()
                    r = OV.run_one(fz, row, "B-ASSIGN", pcfg, cfg_json, 12, a.horizon, 0, a.xcap)
                    w = sync() - t0
                S = hold["S"]; sc = S.T.n
                res[mode] = {"wall_s": round(w, 3), "cpu_s": round(time.process_time() - c0, 2), "E": r["plan"]["E"], "seq": r["plan"]["seq"],
                             "partition": r["plan"]["partition"], "n_evals": len(S.evals), "need_wall_s": round(sc["wall_s"], 4), "x_unique": sc["x_unique"],
                             "scenes": sc["scenes"], "forwards": fz.c["batches"], "stop": r["plan"]["stop"], "T": S.T, "evals": list(S.evals)}
            o, b = res["orig"], res["batched"]
            com = set(o["T"].px) & set(b["T"].px)
            dpx = max((abs(o["T"].px[k] - b["T"].px[k]) for k in com), default=0.0)
            same_sets = o["evals"] == b["evals"]
            ndp = ndiff = 0; dd = []
            for A in o["evals"]:
                if len(A) > 3 and all(k in o["T"].px and k in b["T"].px for k in CP.requests(A)):
                    ro, rb = CP.grouped_dp(o["T"], A), CP.grouped_dp(b["T"], A); ndp += 1
                    if (ro is None) != (rb is None) or (ro and (ro[1] != rb[1] or ro[2] != rb[2] or abs(ro[0] - rb[0]) > 1e-6)):
                        ndiff += 1
                        dd.append({"A": [list(x) for x in A], "orig": ro, "batched": rb,
                                   "E_set_in_trace": None})
            rec = {"root_id": rid, "dev": "cpu" if CPU else torch.cuda.get_device_name(0), "host": os.uname().nodename, "xcap": a.xcap,
                   "conc_note": os.environ.get("BENCH_NOTE", ""), "same_plan": o["seq"] == b["seq"] and o["partition"] == b["partition"],
                   "abs_dE": abs((o["E"] or 0) - (b["E"] or 0)), "same_evaluated_sets_in_order": same_sets, "px_common": len(com), "max_abs_dpx": dpx,
                   "dp_compared": ndp, "dp_diff(order|partition|F>1e-6)": ndiff, "dp_diff_detail": dd,
                   **{f"{m}_{k}": res[m][k] for m in ("orig", "batched") for k in ("wall_s", "cpu_s", "need_wall_s", "x_unique", "scenes", "forwards", "n_evals", "stop")}}
            rec["need_speedup"] = round(o["need_wall_s"] / max(1e-9, b["need_wall_s"]), 3)
            rec["readouts_per_forward"] = [round(o["x_unique"] / max(1, o["forwards"]), 1), round(b["x_unique"] / max(1, b["forwards"]), 1)]
            out.append(rec); print(json.dumps(rec), flush=True)
    with open(a.out, "a") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("roster"); ap.add_argument("config"); ap.add_argument("out")
    ap.add_argument("--roots", required=True); ap.add_argument("--xcap", type=int, default=3000); ap.add_argument("--horizon", type=float, default=600.0)
    ap.add_argument("--nmax", type=int, default=512)
    a = ap.parse_args()
    if a.cmd == "plan":
        plan(a)
    elif a.cmd == "eq":
        eq(a)
    else:
        batch(a)
