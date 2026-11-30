"""R12 NOR regression tests (no physics): horizon cap (defect D2), native closed-loop termination, retry rule, no-oracle inputs.
    cd <worktree> && python3 -m pytest -q approach_b_final/fig3_retarget/kgt3/r12/nor/tests
The closed-loop tests drive closed.run_root with a toy physical layer (same interface as RealPhys)."""
import importlib, importlib.util, json, os, subprocess, sys
from pathlib import Path

import numpy as np
import pytest

CODE = Path(__file__).resolve().parents[1] / "code"
WT = Path(__file__).resolve().parents[7]                     # .claude/worktrees
ANALYTICAL = WT / "analytical-baselines"
sys.path.insert(0, str(CODE))


def _graph(h):
    env = {**os.environ, "NOR_H": str(h)}
    out = subprocess.run([sys.executable, "-c", "import graph as G; print(G.H_NOR)"], cwd=CODE, env=env, capture_output=True, text=True)
    return int(out.stdout.strip())


def _inp(n=8):
    """Synthetic public 3D row: target t0 at cell 14, n movable objects, goal 35."""
    ids = ["t0"] + [f"o{i:02d}" for i in range(n)]
    cells0 = [14] + [0, 1, 2, 3, 4, 5, 6, 7][:n]
    cell_xy = {str(c): [0.3 + (c // 6) * 0.05, -0.125 + (c % 6) * 0.05] for c in range(36)}
    return {"ids": ids, "tid": 0, "cells0": cells0, "xy0": [cell_xy[str(c)] for c in cells0], "goal_cell": 35, "goal": cell_xy["35"],
            "legal_cells": list(range(36)), "cell_xy": cell_xy, "attrs": [[0.02, 0.02, 0.02, 0.1, 0.0]] * (n + 1),
            "base": [0.0, 0.0], "ctx": [0.0] * 6, "grid": [6, 6]}


def test_horizon_default_is_hmax_and_parity_flag():
    assert _graph(12) == 12
    env = {k: v for k, v in os.environ.items() if k != "NOR_H"}
    out = subprocess.run([sys.executable, "-c", "import graph as G; print(G.H_NOR)"], cwd=CODE, env=env, capture_output=True, text=True)
    assert int(out.stdout.strip()) == 12, "R12 default must be H_max = 12"
    assert _graph(3) == 3


def test_is_legal_accepts_long_prefixes():
    import graph as G
    inp = _inp()
    pre = [(i + 1, 20 + i) for i in range(6)]
    assert G.H_NOR == 12
    assert G.is_legal(inp, "3d", pre) is None                     # R11 adaptation rejected len > 3 ("LENGTH")
    assert G.is_legal(inp, "3d", pre[:1] + [(1, 30)]) == "OBJECT_MOVED_TWICE"
    assert G.is_legal(inp, "3d", [(0, 30)]) == "IMMOVABLE_OBJECT"       # target never moves
    assert G.is_legal(inp, "3d", [(1, 35)]) == "ILLEGAL_DESTINATION"    # goal cell
    assert G.is_legal(inp, "3d", [(1, 2)]) == "ILLEGAL_DESTINATION"     # originally occupied


def test_openloop_diagnostic_rolls_past_three():
    import torch
    import graph as G
    import policy as P

    class Pick:                                             # deterministic stand-in networks
        def __init__(self, kind): self.kind = kind
        def __call__(self, X, M, *a):
            if self.kind == "os":
                E = a[0]
                p = E.float() / E.float().sum(); return p, p
            if self.kind == "rp":
                return torch.arange(36, dtype=torch.float32)[None]
            return torch.full((1,), -10.0)                   # STOP never fires
    Mo = {"os": Pick("os"), "rp": Pick("rp"), "st": Pick("st"), "T": 1.0, "hash": "x", "goal": True}
    r = P.predict_one({"root_id": "r", "domain": "3d", "inputs": _inp()}, Mo, "no_stop")
    assert len(r["rollout"]) == 8 and r["decision"] == "REPAIR"   # 8 movable objects, H = 12: rollout limited by objects, not by 3


# --------------------------------------------------------------------------- closed loop (toy physics)
class ToyPhys:
    """Interface of closed.Phys. goal_after: number of executed moves after which the goal test succeeds (None = never).
    plan_fail: set of (o, d) whose planning fails; exec_fail: set of (o, d) whose execution fails."""

    def __init__(self, goal_after=None, plan_fail=(), exec_fail=(), budget_steps=None):
        self.goal_after, self.plan_fail, self.exec_fail = goal_after, set(plan_fail), set(exec_fail)
        self.n = {"transition_calls": 0, "terminal_queries": 0, "transition_unknown": 0}
        self.budget_steps = budget_steps
        self._cpu = 0.0

    class S:
        def __init__(self, prefix): self.prefix = prefix

    def reset(self): return self.S([])
    def prefix(self, s): return list(s.prefix)
    def cpu(self): return self._cpu
    def stats(self): return {"cpu_s": self._cpu, "physical_calls": sum(self.n.values())}

    def terminal(self, s):
        self.n["terminal_queries"] += 1; self._cpu += 1
        if self.budget_steps is not None and self.n["terminal_queries"] > self.budget_steps:
            import closed
            raise closed.Exhausted("cpu")
        return int(self.goal_after is not None and len(s.prefix) >= self.goal_after)

    def step_kind(self, s, o, d):
        self.n["transition_calls"] += 1; self._cpu += 1
        if (o, d) in self.plan_fail:
            return None, "NO_PLAN_FOUND"
        if (o, d) in self.exec_fail:
            return None, "GRASP_FAILED"
        return self.S(s.prefix + [(o, d)]), "EXECUTED"


@pytest.fixture
def closed(monkeypatch):
    if not ANALYTICAL.exists():
        pytest.skip("analytical-baselines worktree not present")
    monkeypatch.chdir(ANALYTICAL)
    monkeypatch.setenv("R11_KMAX", "12"); monkeypatch.setenv("NOR_H", "12")
    for m in [k for k in sys.modules if k.startswith("baselines") or k in ("closed", "nor_graph", "nor_networks")]:
        sys.modules.pop(m)
    sys.path.insert(0, str(ANALYTICAL))
    C = importlib.import_module("closed")
    monkeypatch.setattr(C.envs, "load_root", lambda *a, **k: None)
    # the local analytical worktree predates R11_KMAX; use the R11 contract actually deployed (baseline_audit/orig/contract.py)
    spec = importlib.util.spec_from_file_location("r11_contract", WT / "r12/approach_b_final/fig3_retarget/kgt3/r11/baseline_audit/orig/contract.py")
    K = importlib.util.module_from_spec(spec); spec.loader.exec_module(K)
    assert K.K_MAX == 12
    monkeypatch.setattr(C, "legality", K.legality); monkeypatch.setattr(C, "prediction", K.prediction)
    return C


def _run(C, monkeypatch, toy, H=12):
    monkeypatch.setattr(C, "Phys", lambda *a, **k: toy)

    def rank(inp, prefix, Mo, calls):          # object order 1..8 not yet moved, cells ascending (legal ones only)
        calls["osnet"] += 1
        moved = {o for o, _ in prefix}
        objs = [o for o in range(1, 9) if o not in moved]
        cells = C.G.legal_dests(inp, C.G.apply(inp, prefix))
        return objs, (lambda o: cells), {}
    monkeypatch.setattr(C, "net_rank", rank)
    return C.run_root(None, {"root_id": "r", "domain": "3d", "inputs": _inp()}, None, {"hash": "h"}, 300.0, H)


def test_goal_at_root_is_noop(closed, monkeypatch):
    pred, st = _run(closed, monkeypatch, ToyPhys(goal_after=0))
    assert pred["decision"] == "NOOP" and st["termination"] == "GOAL_REACHED" and st["phys"]["physical_calls"] == 1


def test_goal_after_five_moves_returns_length_five(closed, monkeypatch):
    pred, st = _run(closed, monkeypatch, ToyPhys(goal_after=5))
    assert pred["decision"] == "REPAIR" and len(pred["moves"]) == 5 and st["termination"] == "GOAL_REACHED"


def test_plan_failure_tries_next_region_then_object(closed, monkeypatch):
    toy = ToyPhys(goal_after=1, plan_fail={(1, 8), (1, 9), (1, 10)})     # first 3 regions of object 1 fail -> object 2, region 8
    pred, st = _run(closed, monkeypatch, toy)
    assert pred["moves"][0]["object_index"] == 2 and pred["moves"][0]["destination_cell"] == 8
    assert [a[2] for a in st["trace"][0]["attempts"]] == ["NO_PLAN_FOUND"] * 3 + ["EXECUTED"]


def test_execution_failure_stops(closed, monkeypatch):
    pred, st = _run(closed, monkeypatch, ToyPhys(goal_after=1, exec_fail={(1, 8)}))
    assert pred["decision"] == "ABSTAIN" and st["termination"] == "EXECUTION_FAILURE"


def test_loop_limit_and_budget(closed, monkeypatch):
    pred, st = _run(closed, monkeypatch, ToyPhys(goal_after=None), H=4)
    assert pred["decision"] == "ABSTAIN" and st["termination"] == "LOOP_LIMIT" and st["n_executed"] == 4
    pred, st = _run(closed, monkeypatch, ToyPhys(goal_after=None, budget_steps=2))
    assert pred["decision"] == "ABSTAIN" and st["termination"].startswith("BUDGET")


def test_no_oracle_fields_read():
    src = (CODE / "closed.py").read_text()
    for k in ("K_legacy", "labels", "witness", "masks", "verified_K"):
        assert f'["{k}"]' not in src and f"'{k}'" not in src
