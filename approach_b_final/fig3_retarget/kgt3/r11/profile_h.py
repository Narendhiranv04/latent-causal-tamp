#!/usr/bin/env python3
"""R11.2 profiling only (no outcome, no physics): chunk-DP cost vs assignment size m on real DEV roots and frozen models.
    $PYG profile_h.py dp ROSTER CONFIG OUT.jsonl [--roots a,b,c] [--ms 4,5,6,7,8,9,10,11,12] [--exact-max 8] [--reps 2]
Per root: the GA / GA-MCTS initial S1 domain D (mcts_ga.domain, H = 12); for each m, `reps` deterministic legal assignments of size m
(sha-seeded draw of distinct objects / distinct destinations from D); for each assignment, a FRESH compose.Scores cache, then
EXACT compose.grouped_dp (requests(A) prefetch + DP; only m <= exact-max) and BEAM hcap.beam_dp (default beam / top): requested reads,
unique X readouts, scene batches, wall s, peak CUDA MB, |E_beam - E_exact| where both ran."""
from __future__ import annotations

import argparse, hashlib, json, random, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent
sys.path[:0] = [str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(HERE))
import hcap as HC  # noqa: E402


def draw(D, m, rng):
    objs = sorted(D)
    for _ in range(200):
        rng.shuffle(objs)
        A, used = [], set()
        for o in objs:
            ds = [d for d in D[o] if d not in used]
            if ds:
                d = rng.choice(ds); A.append((int(o), int(d))); used.add(d)
            if len(A) == m:
                return tuple(sorted(A))
    return None


def dp(a):
    import anytime as AT
    import compose as CP
    import mcts_ga as MG
    import views as V
    cfg_json, fz, _fzF, _ = AT.load_models(a.config)
    rows = AT.roster(a.roster)
    if a.roots:
        want = a.roots.split(",")
        rows = [r for r in rows if r[0] in want]
    ms = [int(x) for x in a.ms.split(",")]
    with open(a.out, "a") as f:
        for rid, row in rows:
            fz.prop_mode = cfg_json["prop_GA"]; fz.reset(); fz.caps = {}
            D, _ = MG.domain(fz, row, 12)
            for m in ms:
                for rep in range(a.reps):
                    rng = random.Random(hashlib.sha256(f"R11PROF|{rid}|{m}|{rep}".encode()).hexdigest())
                    A = draw(D, m, rng)
                    rec = {"root_id": rid, "m": m, "rep": rep, "n_objects_D": len(D), "n_actions_D": sum(len(v) for v in D.values()), "A": A}
                    if A is None:
                        rec["skip"] = "no legal assignment of this size in D"; f.write(json.dumps(rec) + "\n"); continue
                    for kind in ("EXACT", "BEAM"):
                        if kind == "EXACT" and m > a.exact_max:
                            rec["EXACT"] = {"skipped": f"m > exact_max {a.exact_max}", "requests_theoretical": CP.nx(m), "scenes_theoretical": 2 ** m}
                            continue
                        fz.reset(); fz.caps = {}
                        fz.torch.cuda.synchronize(); fz.torch.cuda.reset_peak_memory_stats()
                        T = CP.Scores(fz, row, V.rebase)
                        t0 = time.perf_counter()
                        if kind == "EXACT":
                            T.need(CP.requests(A)); r = CP.grouped_dp(T, A)
                        else:
                            r = HC.beam_dp(T, A, beam=HC.DEFAULTS["beam"], top=HC.DEFAULTS["top"])
                        fz.torch.cuda.synchronize()
                        rec[kind] = {"wall_s": round(time.perf_counter() - t0, 4), "requested": T.n["requested"], "x_unique": T.n["x_unique"], "scenes": T.n["scenes"],
                                     "gpu_peak_mb": round(fz.torch.cuda.max_memory_allocated() / 2 ** 20, 1), "F": r[0] if r else None,
                                     "partition": r[2] if r else None}
                    if "F" in rec.get("EXACT", {}) and rec["EXACT"]["F"] is not None and rec["BEAM"]["F"] is not None:
                        rec["dF_beam_minus_exact"] = rec["BEAM"]["F"] - rec["EXACT"]["F"]
                    f.write(json.dumps(rec) + "\n"); f.flush()
                    print(rid, m, rep, {k: rec[k].get("wall_s") for k in ("EXACT", "BEAM") if k in rec}, rec.get("dF_beam_minus_exact"), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("roster"); ap.add_argument("config"); ap.add_argument("out")
    ap.add_argument("--roots", default=None); ap.add_argument("--ms", default="4,5,6,7,8,9,10,11,12")
    ap.add_argument("--exact-max", type=int, default=8); ap.add_argument("--reps", type=int, default=2)
    a = ap.parse_args()
    {"dp": dp}[a.cmd](a)
