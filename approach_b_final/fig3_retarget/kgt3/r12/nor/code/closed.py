#!/usr/bin/env python3
"""R12 primary NOR: closed-loop native retrieval (Ren & Qureshi ICRA'24 Sec. III-E) on the common physical layer.

Loop (NOR_CLOSED_V1, frozen before any dev outcome):
  for step t = 0 .. H_max:
    goal test = the target-reachability check of the paper, here the benchmark's terminal query from the CARRIED state (free-gripper
                connector to q_ref + target Y; RealPhys.terminal) -> success: NOOP (t = 0) / REPAIR (executed prefix); stop
    t == H_max -> LOOP_LIMIT (paper: limit 5 -> failure; common contract H_max = 12)
    OSNet p over eligible objects (movable, not yet moved) -> objects in descending p;  for the first MAX_OBJ objects:
      RPNet cost over the legal destinations (originally-empty, free, not the goal) -> cells in ascending cost; for the first MAX_REG:
        execute the relocation physically from the carried state (RealPhys.step = DISCO stage-2 RepairEnv 3D transition, H_max lifted)
        EXECUTED -> next step;  planning failure (NO_PLAN_FOUND / capped UNKNOWN: nothing executed; the paper's "if the path exists")
        -> next candidate;  execution failure (GRASP_FAILED / EXECUTION_NOT_VERIFIED: the world was disturbed) -> EXECUTION_FAILURE stop
    no candidate executable -> NO_EXECUTABLE_RELOCATION stop
  Budget: 300 CPU-s of the whole process (planner + physics + networks), call cap 45 s, wall 4 x budget (same as the analytical layer).
  Every terminal query, transition and network call is counted; anytime = CPU-s at which the goal test first succeeded.
Decision: success -> NOOP / REPAIR; otherwise ABSTAIN (no plan is committed).  Public rows only; the raw record is scrubbed by envs.load_root.
MAX_OBJ = 2, MAX_REG = 3 (paper silent on retries; our interpretation, disclosed).

    closed.py run PUBLIC.jsonl RAW_PATHS.json MODELDIR OUT_DIR [--part i/k] [--budget 300] [--script WITNESS.jsonl]
--script: positive-control mode for the implementation gates only: the scripted witness moves replace OSNet/RPNet (never in evaluation).
Run with cwd = <wt>/analytical-baselines, env3d python, ANALYTICAL_WORKTREES, R11_KMAX=12 and NOR_TORCH_SITE (torch site-packages)."""
from __future__ import annotations

import argparse, hashlib, importlib.util, json, os, resource, sys, time
from pathlib import Path

if os.environ.get("NOR_TORCH_SITE"):
    sys.path.append(os.environ["NOR_TORCH_SITE"])
import numpy as np

HERE = Path(__file__).resolve().parent
MAX_OBJ, MAX_REG = 2, 3
PROTO = "NOR_CLOSED_V1"
EXEC_FAIL = {"GRASP_FAILED", "EXECUTION_NOT_VERIFIED"}   # RepairEnv 3D: the only failures raised AFTER run_plan started (world disturbed);
# every other failure kind (NO_PLAN_FOUND / negative planner kinds / capped UNKNOWN / ILLEGAL / INELIGIBLE) executed nothing


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


G = _load("nor_graph", HERE / "graph.py")
sys.modules["graph"] = G                       # networks.py does `import graph as G` (constants only)
NW = _load("nor_networks", HERE / "networks.py")
sys.modules.pop("graph", None)

sys.path.insert(0, os.getcwd())
from baselines.analytical import envs  # noqa: E402
from baselines.analytical.contract import K_MAX, legality, prediction, public_row  # noqa: E402
from baselines.analytical.phys import Exhausted, RealPhys  # noqa: E402


class Phys(RealPhys):
    """RealPhys that also remembers the last transition's failure kind (planning vs execution failure)."""

    def _step(self, s, o, d):
        sr = self.env.transition(s, (o, d))
        self.last_kind = None if sr.status == "EXECUTED" else ("UNKNOWN" if sr.status == "UNRESOLVED" else str(sr.failure_kind))
        acc = sr.accounting or {}
        if acc.get("grasp_attempts_reported"):
            self.n["grasp_attempts"] += int(acc["grasp_attempts_reported"])
        if sr.status == "EXECUTED":
            return sr.next_state
        self.n["fail_" + str(sr.failure_kind)] += 1
        return "UNKNOWN" if sr.status == "UNRESOLVED" else None

    def step_kind(self, state, o, d):
        """-> (next state | None, kind): EXECUTED / ILLEGAL (contract, never sent to physics) / NO_PLAN_FOUND / UNKNOWN (capped) /
        GRASP_FAILED / EXECUTION_NOT_VERIFIED / ...; cached failures keep their original kind."""
        if not hasattr(self, "kinds"):
            self.kinds = {}
        il0, u0 = self.n["illegal_rejected"], self.n["transition_unknown"]
        self.last_kind = None
        k = (self.key(state), int(o), int(d))
        nxt = self.step(state, o, d)
        if nxt is not None:
            return nxt, "EXECUTED"
        if self.n["illegal_rejected"] > il0:
            return None, "ILLEGAL"
        if self.n["transition_unknown"] > u0:
            self.last_kind = "UNKNOWN"
        if self.last_kind is not None:
            self.kinds[k] = self.last_kind
        return None, self.kinds.get(k, "UNKNOWN")


def load_models(mdir, dev="cpu"):
    import torch
    torch.set_num_threads(1)
    mdir = Path(mdir)
    out = {}
    for k, cls in (("os", NW.OSNet), ("rp", NW.RPNet)):
        ck = torch.load(mdir / f"{k}.pt", map_location=dev)
        c = ck["cfg"]
        m = cls(c["d"], c[f"{k}_layers"]).to(dev)
        m.load_state_dict(ck["state"])
        out[k] = m.eval()
    out["hash"] = hashlib.sha256(b"".join((mdir / f"{k}.pt").read_bytes() for k in ("os", "rp"))).hexdigest()
    out["goal"] = not (mdir / "NO_GOAL").exists()
    return out


def net_rank(inp, prefix, Mo, calls):
    """-> (objects in descending OSNet p, fn(o) -> legal cells in ascending RPNet cost, p dict)."""
    import torch
    dom = "3d"
    sc = G.scene(inp, dom, prefix, goal=Mo["goal"])
    tm = np.zeros(G.NMAX[dom] + 2, bool)
    tm[inp["tid"]] = True
    f = lambda a, dt=torch.float32: torch.as_tensor(np.asarray(a)[None], dtype=dt)  # noqa: E731
    X, M, C, E, TM = f(sc["X"]), f(sc["M"], torch.bool), f(sc["C"]), f(sc["elig"], torch.bool), f(tm, torch.bool)
    elig = [int(i) for i in np.flatnonzero(sc["elig"])]
    with torch.no_grad():
        p, _ = Mo["os"](X, M, E, TM)
    calls["osnet"] += 1
    p = p[0].numpy()
    objs = sorted(elig, key=lambda i: (-p[i], i))
    cells = G.apply(inp, prefix)
    legal = G.legal_dests(inp, cells)

    def dests(o):
        with torch.no_grad():
            c = Mo["rp"](X, M, C, torch.tensor([o]), TM)[0].numpy()
        calls["rpnet"] += 1
        return sorted(legal, key=lambda q: (float(c[q]), q))
    return objs, dests, {int(i): round(float(p[i]), 4) for i in elig}


def run_root(E, row, path, Mo, budget, H, script=None, call_cap=45.0):
    envs.load_root(E, row, path)
    ph = Phys(E, row, budget_s=budget, wall_s=4 * budget, call_cap_s=call_cap)
    inp = row["inputs"]
    calls = {"osnet": 0, "rpnet": 0}
    trace, reached_cpu, term, decision, prefix, s = [], None, None, "ABSTAIN", [], None
    try:
        s = ph.reset()
        for t in range(H + 1):
            z = ph.terminal(s)
            trace.append({"t": t, "goal_test": z, "cpu": round(ph.cpu(), 2)})
            if z == 1:
                reached_cpu, term = ph.cpu(), "GOAL_REACHED"
                decision = "NOOP" if t == 0 else "REPAIR"
                break
            if t == H:
                term = "LOOP_LIMIT"
                break
            pre = ph.prefix(s)
            if script is not None:
                if t >= len(script):
                    term = "SCRIPT_END"
                    break
                objs, dests, pmap = [script[t][0]], (lambda o, _d=script[t][1]: [_d]), {}
            else:
                objs, dests, pmap = net_rank(inp, pre, Mo, calls)
            if not objs or not G.legal_dests(inp, G.apply(inp, pre)):
                term = "NO_ELIGIBLE_ACTION"
                break
            att, nxt, stop = [], None, None
            for o in objs[:MAX_OBJ]:
                for d in dests(o)[:MAX_REG]:
                    nxt, kind = ph.step_kind(s, o, d)
                    att.append([o, d, "EXECUTED" if nxt is not None else kind])
                    if nxt is not None:
                        break
                    if kind in EXEC_FAIL:
                        stop = "EXECUTION_FAILURE"
                        break
                if nxt is not None or stop:
                    break
            trace[-1].update(attempts=att, p_top=sorted(pmap.items(), key=lambda kv: -kv[1])[:3])
            if stop:
                term = stop
                break
            if nxt is None:
                term = "NO_EXECUTABLE_RELOCATION"
                break
            s = nxt
    except Exhausted as e:
        term = f"BUDGET_{e}"
    except Exception as e:  # noqa: BLE001
        import traceback
        term = f"ERROR:{type(e).__name__}:{str(e)[:200]}"
        trace.append({"trace": traceback.format_exc()[-1200:]})
    executed = [tuple(int(x) for x in m) for m in ph.prefix(s)] if s is not None else []
    prefix = executed
    if decision == "REPAIR" and (not prefix or legality(inp, "3d", prefix) is not None):
        decision, term = "ABSTAIN", f"WITHHELD_ILLEGAL:{prefix}"
    st = ph.stats()
    pred = prediction(row, decision, prefix if decision == "REPAIR" else (), method="nor_closed" + ("_script" if script else ""),
                      model_hash=Mo["hash"] if Mo else None, protocol=PROTO, h_max=H, budget_cpu_s=budget, termination=term,
                      decided_cpu_s=round(reached_cpu, 3) if reached_cpu is not None else None, timing_s={"total": st["cpu_s"]})
    stats = {"root_id": row["root_id"], "decision": decision, "termination": term, "prefix": [list(m) for m in prefix],
             "n_executed": len(executed), "net_calls": calls, "phys": st, "trace": trace,
             "reached_cpu_s": reached_cpu, "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}
    return pred, stats


def main():
    a = argparse.ArgumentParser()
    a.add_argument("cmd")
    a.add_argument("public"); a.add_argument("raw_paths"); a.add_argument("mdir"); a.add_argument("out")
    a.add_argument("--part"); a.add_argument("--budget", type=float, default=300.0); a.add_argument("--script")
    a.add_argument("--roots")
    a.add_argument("--call-cap", type=float, default=45.0, help="per-call CPU cap (45 = common analytical layer; gates only may raise it)")
    args = a.parse_args()
    H = G.H_NOR
    assert K_MAX >= H, f"physical layer K_MAX={K_MAX} < H_max={H}"
    out = Path(args.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    rows = [public_row(json.loads(l)) for l in open(args.public)]
    rows = [r for r in rows if r["domain"] == "3d"]
    if args.roots:
        keep = set(args.roots.split(",")); rows = [r for r in rows if r["root_id"] in keep]
    if args.part:
        i, k = map(int, args.part.split("/"))
        rows = [r for r in rows if int(hashlib.sha256(r["root_id"].encode()).hexdigest(), 16) % k == i]
    paths = json.loads(Path(args.raw_paths).read_text())
    scripts = {json.loads(l)["root_id"]: json.loads(l)["moves"] for l in open(args.script)} if args.script else None
    Mo = None if scripts is not None else load_models(args.mdir)
    E = envs.make_env("3d", str(out / "witnesses"))
    E.backend.boot()
    tag = f"_{args.part.replace('/', 'of')}" if args.part else ""
    pp, sp = out / f"predictions{tag}.jsonl", out / f"stats{tag}.jsonl"
    done = {json.loads(l)["root_id"] for l in open(pp)} if pp.exists() else set()
    for r in rows:
        if r["root_id"] in done or (scripts is not None and r["root_id"] not in scripts):
            continue
        pred, st = run_root(E, r, paths[r["root_id"]], Mo, args.budget, H, scripts[r["root_id"]] if scripts else None, args.call_cap)
        with open(sp, "a") as f:
            f.write(json.dumps(st) + "\n")
        with open(pp, "a") as f:
            f.write(json.dumps(pred) + "\n")
        print(f"{time.strftime('%H:%M:%S')} {r['root_id']} {pred['decision']} {st['termination']} m={len(st['prefix'])} "
              f"cpu={st['phys']['cpu_s']} calls={st['phys']['physical_calls']}", flush=True)


if __name__ == "__main__":
    main()
