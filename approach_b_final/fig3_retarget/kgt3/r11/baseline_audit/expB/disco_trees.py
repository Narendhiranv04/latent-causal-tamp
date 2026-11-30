#!/usr/bin/env python3
"""Exp B DISCO-Grid deeper MCTS experience on independent long TRAIN roots (gvlab, DISCO venv, CPU, 1 thread per tree).
Unchanged DISCO PW-MCTS (k=2, alpha=.3, C=1.5, B=2, geometric reward) with the frozen R1 policy+value as prior (= the R1-round protocol:
fresh trees from the distilled prior), max_depth = H (DISCO_H, variable-horizon grammar of learned_varH), max_sim_calls, iterations.
Rows: public view (contracts.view3d) + raw record; no label field is read by the search.
    disco_trees.py ROOTS.txt OUT_DIR --H 6 --calls 64 --iters 48 --seed 0 [--workers 1 --cpu-lo 0]"""
import argparse, hashlib, json, os, sys, time
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("roots"); ap.add_argument("out"); ap.add_argument("--H", type=int, default=6)
ap.add_argument("--calls", type=int, default=64); ap.add_argument("--iters", type=int, default=48); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--workers", type=int, default=1); ap.add_argument("--cpu-lo", type=int, default=0)
ap.add_argument("--model", default="/scratch/nav/disco_grid/final_merged/training/3d_R1_ALL_succonly_s0")
a = ap.parse_args()
os.environ["DISCO_H"] = str(a.H); os.environ["OMP_NUM_THREADS"] = "1"
CODE = Path(__file__).resolve().parent.parent / "disco_varH"
sys.path[:0] = [str(CODE), os.environ.get("ABF_CODE", "/scratch/nav/approachb_final/code")]


def one(path):
    import torch
    torch.set_num_threads(1)
    import contracts as CT, env as E, mcts as M, policy as P, distill as DS
    rec = json.loads(Path(path).read_text()); rid = rec["ids"]["root_id"]
    sd = Path(a.out) / rid
    if (sd / "tree.json").exists():
        return json.loads((sd / "tree.json").read_text()).get("summary", {})
    row = {"root_id": rid, "domain": "3d", "inputs": CT.view3d(rec), "split": "TRAIN", "K_legacy": None, "masks": {}}
    env = E.RepairEnv("3d", witness_dir=Path(a.out) / "_witness"); env._rows_by_id = {rid: row}; env._raw_by_id = {rid: rec}
    md = Path(a.model)
    pol, pck = P.load_policy_checkpoint(md / "policy.pt", device="cpu")
    val = DS.load_value_checkpoint(md / "value.pt", device="cpu")[0]
    prop = P.PolicyProposalWrapper("3d", pol, pck["scalers"], device="cpu", mode="distilled", value_model=val)
    seed = int(hashlib.sha256(f"tree|3d|{rid}|{a.seed}".encode()).hexdigest()[:8], 16) % (2 ** 31 - 1)
    m = M.DISCOMCTS(env=env, proposal=prop, C=1.5, k=2.0, alpha=0.3, max_depth=a.H, expansion_budget_B=2, reward_mode="geometric", seed=seed)
    t0, c0 = time.time(), time.process_time()
    s = m.run_search(root_id=rid, iterations=a.iters, max_sim_calls=a.calls, save_dir=sd)
    s.update({"root_id": rid, "H": a.H, "wall_s_driver": round(time.time() - t0, 1), "cpu_s_driver": round(time.process_time() - c0, 1)})
    (sd / "driver_summary.json").write_text(json.dumps(s, default=str))
    return s


if __name__ == "__main__":
    roots = [l.strip() for l in open(a.roots) if l.strip()]
    Path(a.out).mkdir(parents=True, exist_ok=True)
    if a.workers == 1:
        os.sched_setaffinity(0, {a.cpu_lo})
        for p in roots:
            print(json.dumps(one(p), default=str)[:600], flush=True)
    else:
        import multiprocessing as mp
        os.sched_setaffinity(0, set(range(a.cpu_lo, a.cpu_lo + a.workers)))
        with mp.get_context("spawn").Pool(a.workers, maxtasksperchild=1) as pool:
            for s in pool.imap_unordered(one, roots):
                print(json.dumps(s, default=str)[:600], flush=True)
