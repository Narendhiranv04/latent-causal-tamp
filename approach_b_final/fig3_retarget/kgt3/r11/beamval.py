#!/usr/bin/env python3
"""R11 beam-DP validation on the REAL pilot search paths (model-only; no physics).
    $PYG beamval.py run ROSTER CONFIG OUT.jsonl TRACE.jsonl [TRACE2 ...] [--per-root 30] [--mmax 8]
For every GA-MCTS trajectory: the BEAM-evaluated sets with m <= mmax (exact DP still tractable) -> the top-10 by beam energy plus a
deterministic sha sample up to `per-root` are re-scored with the EXACT compose.grouped_dp (shared per-root Scores cache; the same Y_global
as logged).  Per set: energy regret E_beam - E_exact (>= 0 by construction), order / partition recovery.  Per checkpoint (TIMES + final):
does the incumbent change if the re-scored sets carry their exact energy (search path held fixed -> an off-policy DIAGNOSTIC; an online
m_exact comparison is `bw.sh beamcmp`)."""
from __future__ import annotations

import argparse, hashlib, json, math, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent
sys.path[:0] = [str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(HERE))
TIMES = (5, 10, 20, 30, 60, 120, 180, 300)


def run(a):
    import anytime as AT
    import compose as CP
    import views as V
    cfg_json, fz, _f, _ = AT.load_models(a.config)
    rows = dict(AT.roster(a.roster))
    with open(a.out, "a") as f:
        for tf in a.traces:
            for line in open(tf):
                r = json.loads(line)
                if r["arm"] != "GA-MCTS":
                    continue
                rid = r["root_id"]; row = rows[rid]
                ev = [e for e in r["events"] if e["type"] == "eval" and e["E"] is not None]
                beam = [e for e in ev if e["dp"] == "BEAM" and e["m"] <= a.mmax]
                top = sorted(beam, key=lambda e: e["E"])[:10]
                rest = sorted([e for e in beam if e not in top], key=lambda e: hashlib.sha256(f"R11BV|{rid}|{e['set_id']}".encode()).hexdigest())
                pick = top + rest[:max(0, a.per_root - len(top))]
                fz.prop_mode = cfg_json["prop_GA"]; fz.reset(); fz.caps = {}
                T = CP.Scores(fz, row, V.rebase)
                ex = {}
                t0 = time.perf_counter()
                for e in pick:
                    A = [tuple(x) for x in e["set"]]
                    T.need(CP.requests(A))
                    F, o, p = CP.grouped_dp(T, A)
                    E = F - math.log(max(CP.EPS, e["y_global"]))
                    ex[e["set_id"]] = {"m": e["m"], "E_beam": e["E"], "E_exact": E, "regret": e["E"] - E, "order_same": o == e["seq"], "partition_same": p == e["partition"],
                                       "top10": e in top}
                wall = time.perf_counter() - t0
                cps = {}
                for t in [x for x in TIMES if x <= r["horizon"]] + [None]:
                    S = [e for e in ev if t is None or e["t"] <= t]
                    if not S:
                        continue
                    b = min(S, key=lambda e: (round(e["E"], 12), e["m"]))
                    x = min(S, key=lambda e: (round(ex[e["set_id"]]["E_exact"] if e["set_id"] in ex else e["E"], 12), e["m"]))
                    cps["final" if t is None else f"t{t}"] = {"same_incumbent": b["set_id"] == x["set_id"], "E_beam_inc": b["E"],
                                                               "E_exact_inc": ex[x["set_id"]]["E_exact"] if x["set_id"] in ex else x["E"], "m_beam": b["m"], "m_exact": x["m"]}
                out = {"root_id": rid, "trace": Path(tf).name, "H_eff": r["H_eff"], "n_eval": len(ev), "n_beam_le_mmax": len(beam),
                       "n_beam_total": sum(e["dp"] == "BEAM" for e in ev), "n_rescored": len(pick), "rescore_wall_s": round(wall, 2), "x_unique": T.n["x_unique"],
                       "sets": ex, "checkpoints": cps}
                f.write(json.dumps(out) + "\n"); f.flush()
                rg = [v["regret"] for v in ex.values()]
                print(rid, len(beam), len(pick), round(max(rg), 4) if rg else None, cps.get("final"), flush=True)


def cmp(a):
    """Online m_exact comparison (same roots / H / horizon): incumbents at TIMES + final, energies, lengths, n_evals, beam share."""
    import importlib.util
    sp = importlib.util.spec_from_file_location("r11_trace", HERE / "trace.py"); TR = importlib.util.module_from_spec(sp); sp.loader.exec_module(TR)
    A = {r["root_id"]: r for r in map(json.loads, open(a.traces[0]))}
    B = {r["root_id"]: r for r in map(json.loads, open(a.traces[1]))}
    rows = []
    for rid in sorted(set(A) & set(B)):
        ra, rb = A[rid], B[rid]
        pts = {}
        for t in [x for x in TIMES if x <= ra["horizon"]] + [None]:
            ca = TR.select_offline(TR.state_at(ra["events"], t=t), ra["floor"], ra["plan"]["p_noop"])[1]
            cb = TR.select_offline(TR.state_at(rb["events"], t=t), rb["floor"], rb["plan"]["p_noop"])[1]
            pts["final" if t is None else f"t{t}"] = {"same": (ca or {}).get("seq") == (cb or {}).get("seq") and (ca or {}).get("partition") == (cb or {}).get("partition"),
                                                       "E_exact8": (ca or {}).get("E"), "E_beam6": (cb or {}).get("E"), "m_exact8": (ca or {}).get("m"), "m_beam6": (cb or {}).get("m")}
        eb = [e for e in rb["events"] if e["type"] == "eval"]
        rows.append({"root_id": rid, "H_eff": ra["H_eff"], "n_evals_exact8": ra["plan"]["n_evals"], "n_evals_beam6": rb["plan"]["n_evals"],
                     "beam_evals": sum(e["dp"] == "BEAM" for e in eb), "points": pts})
    out = {"n": len(rows), "final_same": sum(r["points"]["final"]["same"] for r in rows), "rows": rows,
           "final_dE_beam6_minus_exact8": [round(r["points"]["final"]["E_beam6"] - r["points"]["final"]["E_exact8"], 4) for r in rows if r["points"]["final"]["E_beam6"] is not None and r["points"]["final"]["E_exact8"] is not None]}
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("n", "final_same", "final_dE_beam6_minus_exact8")}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("roster"); ap.add_argument("config"); ap.add_argument("out"); ap.add_argument("traces", nargs="+")
    ap.add_argument("--per-root", type=int, default=30); ap.add_argument("--mmax", type=int, default=8)
    a = ap.parse_args()
    {"run": run, "cmp": cmp}[a.cmd](a)
