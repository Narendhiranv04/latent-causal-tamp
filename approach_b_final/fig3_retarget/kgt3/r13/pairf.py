#!/usr/bin/env python3
"""R13 panel (f), Option 1 (user decision 2026-12-02 ~12:50 IST): GA vs MCTS (ova B-ASSIGN = production GA-MCTS) PAIRED per root in ONE
process on ONE lane, both with the adopted batched X scoring (bscore), same frozen R10 models (sha-asserted), same cVAE pools, H_max 12
(hcap, exact chunk DP <= 8), no floor, NOOP gate, 300 s budget, tracer, seal/export (R11_EXT_12 verifier).  Arm order alternates by root
hash.  The expansion calls are unchanged.  Per run it records, besides the ova record:
  r13.assign_evals      assignment (energy) evaluations = grouped-DP calls (|A| > 3) + short-set evaluations (|A| <= 3, short_options)
  r13.unique_assign     distinct assignments evaluated
  r13.chunk_scores      unique X chunk readouts (Scores.n x_unique) / requested / cache hits / scenes
  r13.forwards          network forwards (fz.c batches: X need + Y + short + prior), x_unique / y_unique of the model wrapper
  r13.gpu_procs_start, r13.load1_start, lane cpu, concurrency label (env R13_CONC)
    R13_OVA=<ova dir> $PYG pairf.py ROSTER CONFIG OUT.jsonl --roots a,b,... [--horizon 300]"""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OVA = Path(os.environ["R13_OVA"]); KG = OVA.parent.parent
sys.path[:0] = [str(HERE), str(OVA), str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(KG / "r11"))
import ova as OV  # noqa: E402
import planners as PL  # noqa: E402
import compose as CP  # noqa: E402
import bscore as BS  # noqa: E402

GA0, MS0 = PL.ga, OV.make_search
C = {}


def hooks():
    gdp, so, init = CP.grouped_dp, PL.short_options, CP.Scores.__init__

    def grouped_dp(T, A, *a, **k):
        C["dp"] += 1; C["sets"].add(frozenset(tuple(x) for x in CP._t(A)))
        return gdp(T, A, *a, **k)

    def short_options(fz, row0, orders, *a, **k):
        C["short"] += 1
        if orders:
            C["sets"].add(frozenset(tuple(map(int, x)) for x in orders[0]))
        return so(fz, row0, orders, *a, **k)

    def sinit(self, *a, **k):
        init(self, *a, **k); C["T"].append(self)
    CP.grouped_dp, PL.short_options, CP.Scores.__init__ = grouped_dp, short_options, sinit
    import mcts_ga as MG                                              # mcts_ga / planners bound the names at import: rebind there too
    MG.CP.grouped_dp = grouped_dp
    PL.CP.grouped_dp = grouped_dp


def gpu_procs():
    try:
        return len([l for l in subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"], capture_output=True, text=True,
                                               timeout=20).stdout.splitlines() if l.strip()])
    except Exception:
        return None


def main(a):
    import anytime as AT
    import hcap as HC
    import pwfix as PW
    import learn as LN
    hooks()
    cfg_json = json.loads(Path(a.config).read_text())["3d"]
    fz, net = LN.load("3d", cfg_json["spec"]); fz.net = net
    pcfg = {"rule": {**AT.PL.CFG["rule"]}, "rec": dict(AT.PL.CFG["rec"])}
    rows = AT.roster(a.roster)
    want = a.roots.split(","); rows = sorted([r for r in rows if r[0] in set(want)], key=lambda r: want.index(r[0]))
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["root_id"], r["arm"]) for r in (json.loads(l) for l in open(out))} if out.exists() else set()
    warm = False
    with HC.install(OV.M_EXACT, None, None), PW.install(True), BS.install(True), open(out, "a") as f:
        for rid, row in rows:
            if not warm:
                fz.reset(); fz.caps = {}; fz.p_noop(row); warm = True
            h = int(hashlib.sha256(f"R13PAIRF|{rid}".encode()).hexdigest(), 16)
            for arm in (("GA", "B-ASSIGN") if h % 2 else ("B-ASSIGN", "GA")):
                if (rid, arm) in done:
                    continue
                C.clear(); C.update(dp=0, short=0, sets=set(), T=[])
                OV.make_search = (lambda arm_, tr, hold: tr.sink_wrap(GA0, "ga")) if arm == "GA" else MS0
                g0, l0 = gpu_procs(), os.getloadavg()[0]
                r = OV.run_one(fz, row, "B-ASSIGN", pcfg, cfg_json, a.H, a.horizon, 0, None)
                OV.make_search = MS0
                if arm == "GA":
                    r["arm"] = "GA"; r["plan"]["arm"] = "GA"; r["seed"] = None; r["mcfg"] = None
                tn = {}
                for T in C["T"]:
                    for k, v in T.n.items():
                        tn[k] = tn.get(k, 0) + v
                c = r["plan"].get("counters") or {}
                r["r13"] = {"assign_evals": C["dp"] + C["short"], "dp_calls": C["dp"], "short_evals": C["short"], "unique_assign": len(C["sets"]),
                            "chunk_scores": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in tn.items()},
                            "forwards": c.get("batches"), "x_unique_model": c.get("x_unique"), "y_unique_model": c.get("y_unique"),
                            "wall_s": r["plan"]["wall_s"], "gpu_procs_start": g0, "gpu_procs_end": gpu_procs(), "load1_start": round(l0, 2),
                            "lane_cpu": os.environ.get("R13_CPU"), "conc_label": os.environ.get("R13_CONC"), "bscore": True, "maxq": BS.MAXQ}
                r["tag"] = "r13_pairf"; r["host"] = os.uname().nodename; r["utc_end"] = time.strftime("%FT%TZ", time.gmtime())
                f.write(json.dumps(r, default=str) + "\n"); f.flush()
                p = r["plan"]
                print(rid, arm, p["decision"], len(p["seq"] or []), p["wall_s"], p.get("exhausted"), r["r13"]["assign_evals"], r["r13"]["unique_assign"],
                      r["r13"]["chunk_scores"].get("x_unique"), r["r13"]["forwards"], g0, flush=True)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("roster"); ap.add_argument("config"); ap.add_argument("out")
    ap.add_argument("--roots", required=True); ap.add_argument("--H", type=int, default=12); ap.add_argument("--horizon", type=float, default=300.0)
    main(ap.parse_args())
