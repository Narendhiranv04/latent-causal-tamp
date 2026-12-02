#!/usr/bin/env python3
"""R12 Table I(g): ACTUAL simulated execution of every verified-successful @final plan (A ordered/singleton vs B assignment/chunked).
    $PY3D exec_actual.py work EXEC_DIR WORKERS CPU_LIST         -> EXEC_DIR/exec_actual.jsonl (resumable; one record per distinct plan key)
    $PY3D exec_actual.py report EXEC_DIR OUT_PREFIX              -> OUT_PREFIX_SUMMARY.json/.md, OUT_PREFIX_PER_PLAN.jsonl
Execution = the verifier's own independent continuous replay (compose3d_k45.evaluate_k45.replay, reproduced step-for-step, UNCHANGED physics):
fresh MuJoCo scene (SHELF66V3, xArm7, mujoco 3.16) settled at q_ready -> every stored relocation witness executed in plan order with the
teacher's run_plan (pick, transit, place, gripper close/open, settles) -> after every reset boundary of the plan's own bounds the stored
connector path back to q_ready executed + gripper open + checks (|dq| <= 0.02 rad, nothing displaced > 4 mm, cells kept, no contact) ->
the stored target witness (pick-place of t0 to the goal).  Controller (identical for both arms, the teacher's): position actuators with the
model's kp/kv plus velocity lead feed-forward (q_cmd = q + servo_lead * v), joint trajectories time-parameterised at PLAN_VMAX = 1.0 rad/s,
PLAN_AMAX = 1.5 rad/s^2 (CART_VMAX / CART_AMAX for Cartesian approach/retreat segments), the teacher's settle / wait step counts.
Measured per segment: SIMULATED time (MuJoCo data.time difference = physics steps x timestep) and wall time; success = replay ok (target
placed at the goal, every per-move / connector check passed).  Plans, witnesses and models are not changed (store read-only)."""
import collections, json, math, os, random, statistics as st, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent.parent), str(HERE.parent.parent.parent.parent / "compose3d_k45")]


def boot(store):
    import evaluate_k45 as EV
    EV.boot(store)
    EV.W["F"].Q._M["bc"].check_sequence = lambda steps, K=None: len(steps) + 1     # R11_EXT_12: no length cap (replay never re-checks)
    return EV


def run(job):
    import numpy as np
    EV = sys.modules["evaluate_k45"]
    W = EV.W; A, S, BP = W["A"], W["S"], W["BP"]
    rec = json.loads(Path(job["path"]).read_text())
    x, y = job["X"], job["Y"]
    t0w = time.time(); c0 = time.process_time()
    e = A.build(rec["objects"], rec["initial_cells"]); A.settle(e, rec["initial_cells"])
    expected = {k: tuple(v) for k, v in rec["initial_cells"].items()}
    segs = []

    def seg(kind, fn):
        ts, tw = float(e.data.time), time.time()
        r = fn()
        segs.append({"kind": kind, "sim_s": round(float(e.data.time) - ts, 4), "wall_s": round(time.time() - tw, 3), "ok": bool(r[0]["ok"] if isinstance(r, tuple) else r["ok"])})
        return r
    fail = None
    for s_ in x["trace"]:
        if s_["kind"] == "move":
            w = BP.witness(s_["witness"], W["base"])
            if float(abs(w["q"][0] - e.q_now()).max()) > EV.TOL_Q:
                fail = "DISCONNECTED_START"; break
            r = seg("move", lambda: BP.move(e, S, rec, s_["object"], tuple(s_["dest"]), w, s_["grasp_id"]))
            if not r["ok"]:
                fail = f"MOVE_{r.get('failure')}"; break
            expected[s_["object"]] = tuple(s_["dest"])
        else:
            z = np.load(Path(W["base"]) / "witnesses" / s_["witness"][:2] / f"{s_['witness']}.npz")
            c, _ = seg("reset", lambda: BP.connector(e, S, expected, path=z["connector_q"]))
            if not c["ok"]:
                fail = "CONNECTOR_FAILED"; break
    if fail is None:
        w = BP.witness(y["witness"], W["base"])
        if float(abs(w["q"][0] - e.q_now()).max()) > EV.TOL_Q:
            fail = "TARGET_DISCONNECTED_START"
        else:
            r = seg("target", lambda: BP.move(e, S, rec, "t0", tuple(rec["goal"]), w, y["grasp_id"]))
            fail = None if r["ok"] else f"TARGET_{r.get('failure')}"
    tot = lambda k: round(sum(s["sim_s"] for s in segs if k in (None, s["kind"])), 4)  # noqa: E731
    return {"key": job["key"], "exec_ok": fail is None, "failure": fail, "sim_total_s": tot(None), "sim_move_s": tot("move"), "sim_reset_s": tot("reset"),
            "sim_target_s": tot("target"), "resets": sum(s["kind"] == "reset" for s in segs), "segments": segs, "timestep": float(e.model.opt.timestep),
            "wall_s": round(time.time() - t0w, 2), "cpu_s": round(time.process_time() - c0, 2), "host": os.uname().nodename, "pid": os.getpid()}


def safe(job):
    try:
        return run(job)
    except Exception as ex:                                              # noqa: BLE001
        return {"key": job["key"], "exec_ok": False, "failure": f"EXCEPTION {type(ex).__name__}: {ex}"[:300], "host": os.uname().nodename}


def work(d, workers, cpus):
    import multiprocessing as mp
    d = Path(d)
    ph = [json.loads(l) for l in open(d / "phys.jsonl")]
    jobs = {j["key"]: j for j in json.loads((d / "jobs.json").read_text())}
    out = d / "exec_actual.jsonl"
    done = {json.loads(l)["key"] for l in open(out)} if out.exists() else set()
    todo = [{**jobs[r["key"]], "X": r["X"], "Y": r["Y"]} for r in ph if not r.get("censored") and (r.get("REPLAY") or {}).get("replay") == 1
            and (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and r["key"] not in done]
    os.sched_setaffinity(0, {int(c) for c in cpus.split(",")})
    with open(d / "host.txt", "a") as f:
        f.write(f"exec_actual start={time.strftime('%FT%TZ', time.gmtime())} host={os.uname().nodename} cpus={cpus} workers={workers} todo={len(todo)} "
                f"load={open('/proc/loadavg').read().split()[:3]}\n")
    with mp.get_context("spawn").Pool(int(workers), initializer=boot, initargs=(str(d / "store"),), maxtasksperchild=20) as pool, open(out, "a") as f:
        for r in pool.imap_unordered(safe, todo):
            f.write(json.dumps(r) + "\n"); f.flush()
    with open(d / "host.txt", "a") as f:
        f.write(f"exec_actual end={time.strftime('%FT%TZ', time.gmtime())}\n")


def boot_ci(v, B=4000):
    if not v:
        return None
    rng = random.Random(0); n = len(v)
    m = sorted(sum(v[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return [round(m[int(.025 * B)], 2), round(m[int(.975 * B) - 1], 2)]


def report(d, prefix):
    d = Path(d)
    ex = {}
    for l in open(d / "exec_actual.jsonl"):
        r = json.loads(l); ex[r["key"]] = r
    sel = json.loads((d / "selection.json").read_text())
    ph = {json.loads(l)["key"]: json.loads(l) for l in open(d / "phys.jsonl")}
    rows = []
    for s in sel:
        if not s["job"]:
            continue
        p = ph.get(s["job"]) or {}
        ver = (p.get("X") or {}).get("x") == 1 and (p.get("Y") or {}).get("y") == 1 and (p.get("REPLAY") or {}).get("replay") == 1
        e = ex.get(s["job"])
        rows.append({**{k: s[k] for k in ("root_id", "arm", "seed", "cohort", "K", "m", "bounds", "plan_wall_s", "t_incumbent_s")}, "verified_success": ver,
                     "executed": e is not None, **({k: e.get(k) for k in ("exec_ok", "failure", "sim_total_s", "sim_move_s", "sim_reset_s", "sim_target_s", "resets", "wall_s")} if e else {})})
    Path(f"{prefix}_PER_PLAN.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    flag = [r for r in rows if r["verified_success"] and r["executed"] and not r["exec_ok"]]
    S = {"method": __doc__.split("Execution = ")[1].split("Measured")[0].strip(), "flag_verified_but_execution_failed": flag, "groups": {}}

    def agg(R, k):
        v = [r[k] for r in R if r.get(k) is not None]
        return {"n": len(v), "mean": round(st.mean(v), 2), "median": round(st.median(v), 2)} if v else None
    for K in ("ALL", "K1", "K2", "K3", "L4", "L5"):
        g = {}
        for a in "AB":
            R = [r for r in rows if r["arm"] == a and r.get("exec_ok") and (K == "ALL" or r["K"] == K)]
            g[a] = {k: agg(R, k) for k in ("sim_total_s", "sim_move_s", "sim_reset_s", "sim_target_s", "resets", "m", "wall_s", "plan_wall_s", "t_incumbent_s")}
        pa = {}
        for r in rows:
            if r.get("exec_ok") and (K == "ALL" or r["K"] == K):
                pa.setdefault((r["root_id"], r["seed"]), {})[r["arm"]] = r["sim_total_s"]
        dd = [v["A"] - v["B"] for v in pa.values() if len(v) == 2]
        g["paired_A_minus_B_sim_s"] = {"n": len(dd), "mean": round(st.mean(dd), 2) if dd else None, "median": round(st.median(dd), 2) if dd else None, "ci95": boot_ci(dd)}
        S["groups"][K] = g
    S["counts"] = {f"{a}|verified={v}|executed={x}|ok={o}": n for (a, v, x, o), n in collections.Counter((r["arm"], r["verified_success"], r["executed"], r.get("exec_ok")) for r in rows).items()}
    Path(f"{prefix}_SUMMARY.json").write_text(json.dumps(S, indent=1))
    md = ["# R12 Table I(g): ACTUAL simulated execution (MuJoCo, verifier controller), success-only paired plans", "",
          "| K | A sim exec s med/mean (n) | B sim exec s med/mean (n) | A resets med | B resets med | A reset s med | B reset s med | paired A-B s mean [95% CI] (n) |", "|---|---|---|---|---|---|---|---|"]
    for K, g in S["groups"].items():
        f = lambda a, k: "--" if not g[a][k] else f"{g[a][k]['median']}/{g[a][k]['mean']} ({g[a][k]['n']})"  # noqa: E731
        m = lambda a, k: "--" if not g[a][k] else g[a][k]["median"]  # noqa: E731
        p = g["paired_A_minus_B_sim_s"]
        md.append(f"| {K} | {f('A', 'sim_total_s')} | {f('B', 'sim_total_s')} | {m('A', 'resets')} | {m('B', 'resets')} | {m('A', 'sim_reset_s')} | {m('B', 'sim_reset_s')} | {p['mean']} {p['ci95']} ({p['n']}) |")
    md.append(f"\nVerified-success plans whose actual execution FAILED: {len(flag)}")
    Path(f"{prefix}_SUMMARY.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    {"work": work, "report": report}[sys.argv[1]](*sys.argv[2:])
