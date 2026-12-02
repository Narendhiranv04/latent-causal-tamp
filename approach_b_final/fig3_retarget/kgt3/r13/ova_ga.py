#!/usr/bin/env python3
"""R13 E4 (panel f): the plain GA planner under EXACTLY the R12 ova B-ASSIGN (production GA-MCTS) configuration, so GA vs MCTS differ only in
the search: same driver (ova.run_one: NOOP gate, R10 models sha-asserted, H_eff = min(H_max 12, movers, vacant cells) via hcap, exact chunk DP
<= 8, no K<=3 floor, one deadline, selection), same tracer (anytime incumbents = exact truncations), same seal / checkpoints / inbox export.
Only change: the search function passed to planners.plan('GA') is the ORIGINAL planners.ga (AUTO: EXACT when the envelope fits, else BOUNDED)
instead of mcts_ga.search.  GA is seed-free (deterministic up to timing).
    $PYG ova_ga.py plan ROSTER CONFIG OUT.jsonl --H 12 --horizon 300 [--roots a,b] [--audit-open F] [--tag T]   (env: R13_OVA = ova code dir)"""
import hashlib, json, os, sys, time
from pathlib import Path

OVA = Path(os.environ["R13_OVA"])
KG = OVA.parent.parent
sys.path[:0] = [str(OVA), str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(KG / "r11"))
import ova as OV  # noqa: E402

import planners as PL  # noqa: E402
GA0 = PL.ga                                                         # original planners.ga, captured before any swap


def make_search(arm, tr, hold):
    return tr.sink_wrap(GA0, "ga")


def main(a):
    import anytime as AT
    import hcap as HC
    import pwfix as PW
    import learn as LN
    OV.make_search = make_search
    cfg_json = json.loads(Path(a.config).read_text())["3d"]
    fz, net = LN.load("3d", cfg_json["spec"]); fz.net = net
    pcfg = {"rule": {**AT.PL.CFG["rule"]}, "rec": dict(AT.PL.CFG["rec"])}
    rows = AT.roster(a.roster)
    if a.roots:
        want = set(a.roots.split(",")); rows = [r for r in rows if r[0] in want]
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["root_id"], r["arm"]) for r in (json.loads(l) for l in open(out))} if out.exists() else set()
    opened = set()
    if a.audit_open:
        sys.addaudithook(lambda ev, args: opened.add(str(args[0])) if ev == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)) else None)
    warm = False
    with HC.install(OV.M_EXACT, None, None), PW.install(True), open(out, "a") as f:
        for rid, row in rows:
            if (rid, "GA") in done:
                continue
            if not warm:
                fz.reset(); fz.caps = {}; fz.p_noop(row); warm = True
            r = OV.run_one(fz, row, "B-ASSIGN", pcfg, cfg_json, a.H, a.horizon, 0, None)   # B-ASSIGN branch = MG.plan(search_fn=make_search(...))
            r["arm"] = "GA"; r["plan"]["arm"] = "GA"; r["seed"] = None; r["mcfg"] = None
            r["tag"] = a.tag; r["host"] = os.uname().nodename; r["utc_end"] = time.strftime("%FT%TZ", time.gmtime())
            f.write(json.dumps(r, default=str) + "\n"); f.flush()
            p = r["plan"]
            print(rid, "GA", p["decision"], len(p["seq"] or []), p["wall_s"], p.get("exhausted"), p.get("mode"), r["recon_final_ok"], flush=True)
    if a.audit_open:
        Path(a.audit_open).write_text(json.dumps(sorted(opened), indent=0))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("roster"); ap.add_argument("config"); ap.add_argument("out")
    ap.add_argument("--H", type=int, default=12); ap.add_argument("--horizon", type=float, default=300.0); ap.add_argument("--roots", default=None)
    ap.add_argument("--audit-open", default=None); ap.add_argument("--tag", default="r13_e4_ga")
    main(ap.parse_args())
