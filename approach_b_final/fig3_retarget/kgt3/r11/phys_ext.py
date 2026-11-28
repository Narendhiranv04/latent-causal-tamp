#!/usr/bin/env python3
"""R11 SEPARATE evaluator extension (Amendment 1 item 3): up to 12 corrective relocations + the final target action.

Audit of the unchanged evaluator path (physical3d.job -> evaluate_k45.run_xb / y_target / replay; SHELF66V3 teacher):
  * the ONLY length-dependent check is bd_core.check_sequence(steps) inside run_xb: len(steps) + 1 <= MAX_ACTIONS (= 7) and "t0 is never
    relocated" (MAX_REDUNDANT applies only when a verified K is passed, which run_xb never does);
  * per-action planning (A.query / run_plan), cell / z checks, "no other object moved" checks, connector (q_ref) planning at every declared
    boundary, target query from the achieved state and continuous replay are per-step loops with no length constant;
  * generator-side limits (MAX_MOVABLE, MAX_NECESSARY) are not on the evaluation path.
Extension: in each worker, after the unchanged EV.boot, bd_core.check_sequence is replaced (worker-process only; the teacher files and the
frozen R10 teacher are never modified) by an R11 contract check: <= MAX_RELOC_R11 = 12 relocations, t0 never relocated, distinct objects (move-once),
distinct destinations.  Everything else is the unchanged physical3d.job.  Records carry contract='R11_EXT_12'.
    $PY3D phys_ext.py work JOBS.json OUT.jsonl WORKERS CPU_LO MAX_JOBS MAX_CPU_H"""
from __future__ import annotations

import json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent
sys.path[:0] = [str(FIG), str(FIG.parent / "compose3d_k45")]
import physical3d as P3  # noqa: E402
import evaluate_k45 as EV  # noqa: E402

MAX_RELOC_R11 = 12


def check_r11(steps, K=None):
    objs = [o for o, _ in steps]
    if "t0" in objs:
        raise ValueError("T is moved last, once, by the task itself")
    if len(steps) > MAX_RELOC_R11:
        raise ValueError(f"{len(steps)} relocations > {MAX_RELOC_R11} (R11 extension)")
    if len(set(objs)) != len(objs) or len({tuple(d) for _, d in steps}) != len(steps):
        raise ValueError("move-once / distinct destinations violated")
    return len(steps) + 1


def boot_ext(store):
    EV.boot(store)
    EV.W["F"].Q._M["bc"].check_sequence = check_r11


def job(j):
    r = P3.job(j)
    r["contract"] = "R11_EXT_12"
    return r


def work(jobs_file, outp, workers, cpu_lo, max_jobs, max_cpu_h):
    import multiprocessing as mp
    out = Path(outp)
    prior = [json.loads(l) for l in open(out)] if out.exists() else []
    used = {"jobs": len(prior), "cpu_s": sum(p.get("cpu_s", 0) for p in prior)}
    todo = [j for j in json.loads(Path(jobs_file).read_text()) if j["key"] not in {p["key"] for p in prior}]
    os.sched_setaffinity(0, set(range(int(cpu_lo), int(cpu_lo) + int(workers))))
    pool = mp.get_context("spawn").Pool(int(workers), initializer=boot_ext, initargs=(os.environ["FIG3_STORE"],), maxtasksperchild=10)
    running, f, i = {}, open(out, "a"), 0
    while True:
        for k, (ar, t) in list(running.items()):
            if ar.ready():
                r = ar.get(); running.pop(k); f.write(json.dumps(r) + "\n"); f.flush(); used["jobs"] += 1; used["cpu_s"] += r.get("cpu_s", 0)
                print(time.strftime("%H:%M:%S"), k, (r.get("X") or {}).get("x"), (r.get("Y") or {}).get("y"), (r.get("REPLAY") or {}).get("replay"), r.get("cpu_s"), flush=True)
        cpu_h = (used["cpu_s"] + sum(time.time() - t for _, t in running.values())) / 3600
        if cpu_h >= float(max_cpu_h) - 0.02:
            pool.terminate(); break
        if i < len(todo) and len(running) < int(workers) and used["jobs"] + len(running) < int(max_jobs):
            j = todo[i]; i += 1; running[j["key"]] = (pool.apply_async(job, (j,)), time.time()); continue
        if not running:
            break
        time.sleep(2)
    for k, (_, t) in running.items():
        f.write(json.dumps({"key": k, "censored": True, "cpu_s": round(time.time() - t, 1)}) + "\n")
    print("P3D_DONE", json.dumps(used), "undispatched", len(todo) - i, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "work":
        work(*sys.argv[2:8])
