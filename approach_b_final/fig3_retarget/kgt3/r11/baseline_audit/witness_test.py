#!/usr/bin/env python3
"""Dev-only horizon test (oracle witnesses used for DIAGNOSIS only): step each known verified witness (K=1..5) through the analytical
baselines' physical layer (RealPhys over DISCO RepairEnv, carried state, no interim connector) + terminal check, then emit the benchmark
prediction line (contract.prediction).  Run from <wt>/analytical-baselines with R11_KMAX=12.  Prints one JSON per witness."""
import json, os, sys, time
sys.path.insert(0, os.getcwd())
from baselines.analytical import envs, contract
from baselines.analytical.phys import RealPhys
pub, raw, sel, wdir = sys.argv[1:5]
rows = {json.loads(l)["root_id"]: json.loads(l) for l in open(pub)}
rawp = json.load(open(raw)); S = json.load(open(sel))
E = envs.make_env("3d", wdir)
for K, d in sorted(S.items()):
    for rid, seq in d.items():
        row = rows[rid]; envs.load_root(E, row, rawp[rid]); ph = RealPhys(E, row, budget_s=600)
        t0 = time.process_time(); s = ph.reset(); done = 0; err = None
        for o, c in seq:
            s2 = ph.step(s, o, c)
            if s2 is None:
                err = f"step{done + 1}_failed"; break
            s, done = s2, done + 1
        z = ph.terminal(s) if err is None else None
        try:
            pred = contract.prediction(row, "REPAIR", seq) if err is None and z == 1 else None
        except AssertionError as e:
            pred, err = None, f"prediction:{e}"
        print(json.dumps({"K": int(K), "root_id": rid, "K_MAX": contract.K_MAX, "executed": done, "terminal_z": z, "err": err,
                          "returned_len": len(pred["moves"]) if pred else 0, "pred": pred, "INELIGIBLE": ph.n.get("fail_INELIGIBLE", 0),
                          "cpu_s": round(time.process_time() - t0, 1)}), flush=True)
