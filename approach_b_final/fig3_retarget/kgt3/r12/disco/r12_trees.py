#!/usr/bin/env python3
"""R12 DISCO training-only PW-MCTS collection (native DISCO search: k 2, alpha .3, C 1.5, B 2 per expansion, progress reward,
goal test G(s) = env.terminal_query at every visited vertex, absorbing on success; max depth H_max = 12).
Round 1 prior: P0 (mode p0, no value -> unvisited children scored by the progress reward).  Round 2 prior: distilled P1/Q1 (value).
One tree per root, CPU, 1 thread per tree, resumable per root (a root with tree.json is skipped; a root dir without tree.json
from an interrupted run is moved aside to <root>.interrupted.<n> and restarted cold -> no silently repeated physics in one tree).
    r12_trees.py ROOTS.txt OUT_DIR --iters 24 --calls 32 [--p0 P0.pt | --model DIR] --tag R1 --workers W --cpus 0,1,2
ROOTS.txt lines: 'snap:<root_id>' (historical snapshot TRAIN root) or a root json path; optional '<entry> <calls>' overrides calls."""
import argparse, hashlib, json, os, sys, time
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("roots"); ap.add_argument("out")
ap.add_argument("--iters", type=int, default=24); ap.add_argument("--calls", type=int, default=32)
ap.add_argument("--p0"); ap.add_argument("--model"); ap.add_argument("--tag", required=True); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--workers", type=int, default=1); ap.add_argument("--cpus", default="0")
a = ap.parse_args()
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r12_common as RC  # noqa: E402


def one(job):
    entry, calls = job
    import torch
    torch.set_num_threads(1)
    import data as D, mcts as M
    [(rid, row, rec)] = RC.load_rows([entry])
    sd = Path(a.out) / rid
    if (sd / "tree.json").exists() and (sd / "driver_summary.json").exists():
        return json.loads((sd / "driver_summary.json").read_text())
    claim = Path(a.out) / f".claim_{rid}"          # several drivers may share one list/out dir (lanes added later): first claim wins
    try:
        fd = os.open(claim, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, f"{os.uname().nodename} {os.getpid()}".encode()); os.close(fd)
    except FileExistsError:
        host, pid = claim.read_text().split()
        alive = host == os.uname().nodename and Path(f"/proc/{pid}").exists()
        if alive:
            return {"root_id": rid, "skipped_claimed_by": f"{host}:{pid}"}
        claim.write_text(f"{os.uname().nodename} {os.getpid()}")
    if sd.exists():
        n = len(list(Path(a.out).glob(f"{rid}.interrupted.*")))
        sd.rename(Path(a.out) / f"{rid}.interrupted.{n}")
    env = RC.make_env(Path(a.out) / "_witness", rid, row, rec)
    prop = RC.load_proposal(model_dir=a.model, p0=a.p0)
    seed = int(hashlib.sha256(f"R12|{a.tag.split('_')[0]}|3d|{rid}|{a.seed}".encode()).hexdigest()[:8], 16) % (2 ** 31 - 1)  # driver-suffix-free: same seed whichever driver claims the root
    m = M.DISCOMCTS(env=env, proposal=prop, C=1.5, k=2.0, alpha=0.3, max_depth=D.H_MAX, expansion_budget_B=2, reward_mode="geometric", seed=seed)
    t0, c0 = time.time(), time.process_time()
    s = m.run_search(root_id=rid, iterations=a.iters, max_sim_calls=calls, save_dir=sd)
    lens = sorted({len(v) for v in s.get("verified_solutions", [])})
    s.update({"root_id": rid, "tag": a.tag, "H": D.H_MAX, "stop_mode": D.STOP_MODE, "hfeat": D.HFEAT, "calls_cap": calls, "iters_cap": a.iters,
              "prior": a.p0 or a.model, "solution_lengths": lens, "wall_s_driver": round(time.time() - t0, 1),
              "cpu_s_driver": round(time.process_time() - c0, 1), "host": os.uname().nodename, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    tmp = sd / "driver_summary.json.tmp"; tmp.write_text(json.dumps(s, default=str)); os.replace(tmp, sd / "driver_summary.json")
    claim.unlink(missing_ok=True)
    return s


if __name__ == "__main__":
    jobs = []
    for l in open(a.roots):
        p = l.split()
        if p:
            jobs.append((p[0], int(p[1]) if len(p) > 1 else a.calls))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    cpus = [int(c) for c in a.cpus.split(",")]
    log = open(Path(a.out) / f"driver_{a.tag}.jsonl", "a")
    if a.workers == 1:
        os.sched_setaffinity(0, {cpus[0]})
        it = map(one, jobs)
    else:
        import multiprocessing as mp
        os.sched_setaffinity(0, set(cpus))
        pool = mp.get_context("spawn").Pool(a.workers, maxtasksperchild=1)
        it = pool.imap_unordered(one, jobs)
    for s in it:
        if "skipped_claimed_by" in s:
            continue
        keep = {k: s.get(k) for k in ("root_id", "found_verified_solution", "successful_terminal_nodes", "solution_lengths", "total_sim_calls",
                                     "sim_transition_calls", "sim_terminal_calls", "failed_transition_attempts", "feasible_relocation_edges",
                                     "completed_iterations", "cumulative_cpu_s", "host", "utc")}
        log.write(json.dumps(keep) + "\n"); log.flush(); print(json.dumps(keep), flush=True)
