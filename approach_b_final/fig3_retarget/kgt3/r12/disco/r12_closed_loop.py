#!/usr/bin/env python3
"""R12 DISCO primary inference: native closed-loop deployment (DISCO App. B.1 / F.2, Eq. 11) on the common physical layer.

At every state: (1) goal test G(s) = env.terminal_query (free-gripper connector to q_ref, then target Y; the environment signal that
ends a DISCO episode); success -> commit (NOOP at the root, else REPAIR with the executed sequence).  (2) Otherwise sample B = 32
distinct legal (object, destination) actions from pi_theta and rank them by Q_phi (ties: policy probability); execute the top one in
the physical layer.  If its motion planning fails (no plan, nothing executed) the next-ranked candidate is tried (cuRobo-in-the-loop
analogue; our interpretation where the paper is silent); an execution failure (GRASP_FAILED / EXECUTION_NOT_VERIFIED) ends the
episode (the world was disturbed).  (3) Stop without a plan at H_max executed actions, when no candidate is executable, or when the
300 CPU-s administrative planning budget is exhausted -> ABSTAIN with the termination reason.  No search, no lookahead simulation,
no learned STOP, no horizon input.  Every physical call counts toward planning cost.  Anytime success at 30/60/120/300 CPU-s is the
CPU time at which the goal test succeeded.
    r12_closed_loop.py --model-dir DIR --public PUB.jsonl --raw-paths RAW.json --out PRED.jsonl --seed S [--budget 300 --B 32]
    [--roots IDS.txt] [--part i/n]"""
import argparse, hashlib, json, os, resource, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r12_common as RC  # noqa: E402

EXEC_FAIL = {"GRASP_FAILED", "EXECUTION_NOT_VERIFIED"}
ANYTIME = (30, 60, 120, 300)


def episode(env, rid, prop, seed, budget, B):
    import numpy as np, data as D
    c0, t0 = time.process_time(), time.time()
    cpu = lambda: time.process_time() - c0  # noqa: E731
    st = env.reset(rid, seed=seed)
    seq, steps, calls = [], [], {"transition": 0, "terminal": 0, "planner": 0, "transition_plan_fail": 0}
    p0c, v0c = prop.policy_calls, prop.value_calls
    decision, reason, t_goal = "ABSTAIN", None, None
    for depth in range(D.H_MAX + 1):
        if cpu() >= budget:
            reason = "BUDGET"; break
        g = env.terminal_query(st, evaluate_y_on_x_fail=False)
        calls["terminal"] += 1; calls["planner"] += g.planner_calls
        steps.append({"depth": depth, "goal_status": g.status, "z": g.z_outcome, "x": g.x_terminal, "y": g.y_target,
                      "goal_phase": g.failed_phase, "cpu_s": round(cpu(), 2)})
        if g.status == "DECIDED" and g.success:
            decision = "NOOP" if not seq else "REPAIR"; reason = "GOAL"; t_goal = cpu(); break
        if depth == D.H_MAX:
            reason = "HORIZON"; break
        obs = env.observe(st)
        if not obs.eligible_objects or not obs.legal_destinations:
            reason = "NO_FEASIBLE_ACTION"; break
        rng = np.random.default_rng(int(hashlib.sha256(f"r12cl|{rid}|{seed}|{depth}".encode()).hexdigest()[:8], 16))
        samp = prop.sample_candidates(obs, B=B, rng=rng)
        cands, probs = samp["candidates"], samp["probs"]
        q = prop.score_actions_q(obs, cands) if prop.value_model is not None else np.zeros(len(cands))
        order = sorted(range(len(cands)), key=lambda i: (round(float(q[i]), 6), float(probs[i])), reverse=True)
        tried, moved = [], False
        for i in order:
            if cpu() >= budget:
                break
            act = (int(cands[i][0]), int(cands[i][1]))
            sr = env.transition(st, act)
            calls["transition"] += 1; calls["planner"] += sr.planner_calls
            tried.append({"a": list(act), "q": round(float(q[i]), 4), "status": sr.status, "kind": sr.failure_kind})
            if sr.status == "EXECUTED" and sr.next_state is not None:
                st = sr.next_state; seq.append(act); moved = True; break
            if sr.failure_kind in EXEC_FAIL:
                reason = "EXECUTION_FAILURE:" + sr.failure_kind; break
            calls["transition_plan_fail"] += 1
        steps[-1]["tried"] = tried; steps[-1]["n_candidates"] = len(cands)
        if reason:
            break
        if not moved:
            reason = "BUDGET" if cpu() >= budget else "NO_EXECUTABLE_CANDIDATE"; break
    return {"decision": decision, "reason": reason, "seq": seq, "cpu_s": round(cpu(), 2), "wall_s": round(time.time() - t0, 2),
            "cpu_at_goal": None if t_goal is None else round(t_goal, 2),
            "anytime_success": {str(b): bool(t_goal is not None and t_goal <= b) for b in ANYTIME},
            "calls": calls, "policy_calls": prop.policy_calls - p0c, "value_calls": prop.value_calls - v0c, "steps": steps}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True); ap.add_argument("--public", required=True); ap.add_argument("--raw-paths", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--budget", type=float, default=300.)
    ap.add_argument("--B", type=int, default=32); ap.add_argument("--roots"); ap.add_argument("--part", default="0/1")
    ap.add_argument("--witness", default=None); ap.add_argument("--method", default="DISCO-R12")
    a = ap.parse_args()
    import torch
    torch.set_num_threads(1)
    import data as D
    rows = RC.load_public(a.public, a.raw_paths)
    if a.roots:
        keep = {l.strip() for l in open(a.roots) if l.strip()}
        rows = [r for r in rows if r[0] in keep]
    i, n = map(int, a.part.split("/"))
    rows = [r for k, r in enumerate(sorted(rows, key=lambda r: r[0])) if k % n == i]
    prop = RC.load_proposal(model_dir=a.model_dir)
    md = Path(a.model_dir)
    model_hash = hashlib.sha256((RC.sha256_file(md / "policy.pt") + RC.sha256_file(md / "value.pt")).encode()).hexdigest()
    done = {json.loads(l)["root_id"] for l in open(a.out)} if Path(a.out).exists() else set()
    wit = Path(a.witness or (str(a.out) + ".witness"))
    with open(a.out, "a") as f:
        for rid, row, raw in rows:
            if rid in done:
                continue
            env = RC.make_env(wit, rid, row, raw)
            o = episode(env, rid, prop, a.seed, a.budget, a.B)
            ids = row["inputs"]["ids"]
            moves = [{"object_id": ids[o_], "object_index": int(o_), "destination_cell": int(d_)} for o_, d_ in o["seq"]] if o["decision"] == "REPAIR" else []
            rec = {"root_id": rid, "domain": "3d", "decision": o["decision"], "moves": moves, "method": a.method, "model_hash": model_hash,
                   "model_dir": str(md), "seed": a.seed, "B_test": a.B, "budget_cpu_s": a.budget, "H_max": D.H_MAX,
                   "stop_mode": D.STOP_MODE, "horizon_feature": D.HFEAT, "inference_mode": "closed_loop_goal_test",
                   "termination": o["reason"], "executed_seq": [list(x) for x in o["seq"]], "returned_length": len(moves),
                   "cpu_s": o["cpu_s"], "wall_s": o["wall_s"], "cpu_at_goal": o["cpu_at_goal"], "anytime_success": o["anytime_success"],
                   "physical_calls": o["calls"], "policy_calls": o["policy_calls"], "value_calls": o["value_calls"],
                   "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), "host": os.uname().nodename,
                   "step_traces": o["steps"]}
            f.write(json.dumps(rec) + "\n"); f.flush()


if __name__ == "__main__":
    main()
