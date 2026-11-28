"""R11.2 unit tests (fake deterministic model; no GPU, no physics): beam DP == exact DP inside its exactness envelope, hcap install/restore and
no N_X prefetch above m_exact, H_eff clamp, flag-off == unmodified code path, flag-on plan parity (GA-MCTS / GA under planners.plan), trace
completeness (every evaluated set logged once), offline checkpoint reconstruction == the planner's own pick, no evaluator tokens in traces,
no physical / teacher module imported by the planner-side R11 modules, permissive admission hook restores recursive.admits."""
from __future__ import annotations

import hashlib, importlib.util, itertools, json, math, sys
from pathlib import Path

import pytest

R11 = Path(__file__).resolve().parents[1]
KG = R11.parent
sys.path[:0] = [str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(R11))
import compose as CP  # noqa: E402
import planners as PL  # noqa: E402
import recursive as RC  # noqa: E402
import mcts_ga as MG  # noqa: E402
import hcap as HC  # noqa: E402

sp = importlib.util.spec_from_file_location("r11_trace", R11 / "trace.py")
TR = importlib.util.module_from_spec(sp); sys.modules["r11_trace"] = TR; sp.loader.exec_module(TR)
TID = 99


class FakeFz:
    dev = "cpu"

    def __init__(self, D):
        self.D, self.c, self.caps = D, {"x_unique": 0, "y_unique": 0}, {}

    def reset(self):
        self.c = {"x_unique": 0, "y_unique": 0}

    def proposals(self, row, el):
        return {o: list(self.D.get(o, [])) for o in el}

    def _h(self, *a):
        return int.from_bytes(hashlib.sha256(json.dumps(a, default=str).encode()).digest()[:4], "big") / 2 ** 32

    def score(self, S, seqs):
        self.c["x_unique"] += len(seqs)
        return [{"px": 0.2 + 0.79 * self._h("x", S, s), "p11": 0.05 + 0.9 * self._h("p", S, s), "py": 0.5} for s in seqs]

    def y_global(self, row0, E):
        self.c["y_unique"] += len(E)
        return [0.1 + 0.89 * self._h("y", sorted(map(tuple, e))) for e in E]

    def p_noop(self, row):
        return 0.01


@pytest.fixture
def patched(monkeypatch):
    monkeypatch.setattr(PL.V, "eligible", lambda row0, *a, **k: sorted(o for o in row0["D"] if o != TID))
    monkeypatch.setattr(PL.V, "legal_seq", lambda row0, seq, H: len(seq) <= H and all(o != TID for o, _ in seq))
    monkeypatch.setattr(PL.V, "rebase", lambda row0, U, **k: json.dumps(sorted(map(list, U))))
    return PL


def row(D):
    return {"domain": "3d", "root_id": "r", "D": D}


D7 = {0: [10, 11], 1: [11, 12], 2: [13], 3: [10, 14], 4: [15, 16], 5: [17, 18], 6: [19], TID: [20]}
INF = {"wall_s": 1e9}


# 1 beam DP exactness envelope ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("m", [4, 5, 6])
def test_beam_dp_equals_exact_when_unpruned(patched, m):
    fz = FakeFz(D7)
    A = [(o, D7[o][0]) for o in range(m)]
    T = CP.Scores(fz, row(D7), PL.V.rebase)
    T.need(CP.requests(A))
    ex = CP.grouped_dp(T, A)
    T2 = CP.Scores(fz, row(D7), PL.V.rebase)
    bm = HC.beam_dp(T2, A, beam=10 ** 6, top=m)
    assert bm[1] == ex[1] and bm[2] == ex[2] and abs(bm[0] - ex[0]) < 1e-12


def test_beam_dp_bounded_is_admissible_and_cheaper(patched):
    fz = FakeFz(D7)
    A = [(o, D7[o][0]) for o in range(7)]
    T = CP.Scores(fz, row(D7), PL.V.rebase)
    r = HC.beam_dp(T, A, beam=4, top=3)
    F, o, p = r
    assert sorted(map(tuple, o)) == sorted(A) and max(p) <= 3 and max(p) >= 2 and sum(p) == 7
    assert T.n["x_unique"] < CP.nx(7)                                      # fewer readouts than the exact DP's N_X(7)
    T.need(CP.requests(A))
    assert CP.grouped_dp(T, A)[0] <= F + 1e-12                              # exact optimum never worse than the beam


def test_install_restores_and_no_prefetch_above_mexact(patched):
    g0, r0 = CP.grouped_dp, CP.requests
    with HC.install(m_exact=5):
        assert CP.requests([(o, 1) for o in range(6)]) == [] and len(CP.requests([(o, 1) for o in range(5)])) == CP.nx(5)
        assert HC.ACTIVE["m_exact"] == 5
    assert CP.grouped_dp is g0 and CP.requests is r0 and not HC.ACTIVE


def test_h_eff_clamp():
    inp = {"ids": ["t0", "a", "b"], "tid": 0, "cells0": [0, 1, 2], "goal_cell": 3, "legal_cells": list(range(8)), "attrs": [[0, 0, 0, 0, 1]] * 3}
    r = {"domain": "3d", "root_id": "x", "inputs": inp}
    assert HC.h_eff(r, 12) == 2 and HC.h_eff(r, 1) == 1                     # 2 movers; 4 vacant legal cells
    inp2 = {**inp, "ids": ["t0"] + [f"o{i}" for i in range(7)], "cells0": list(range(8)), "attrs": [[0, 0, 0, 0, 1]] * 8, "goal_cell": 9, "legal_cells": list(range(11))}
    assert HC.h_eff({"domain": "3d", "root_id": "y", "inputs": inp2}, 12) == 2  # cells 8, 10 vacant legal non-goal (7 movers)


# 2 flag off == unmodified ------------------------------------------------------------------------------------------------------------
def test_flag_off_is_identity():
    tr = TR.Tracer(enabled=False)
    saved = (RC.place, RC.repairs, RC.admits, RC.local_groups, MG.Search.evaluate)
    with tr.install(None):
        assert (RC.place, RC.repairs, RC.admits, RC.local_groups, MG.Search.evaluate) == saved
    f = lambda *a, **k: None  # noqa: E731
    assert tr.sink_wrap(f) is f and tr.events == []


def test_install_restores_everything():
    saved = (RC.place, RC.repairs, RC.admits, RC.local_groups, MG.Search.evaluate)
    tr = TR.Tracer(enabled=True, permissive=True)
    with tr.install(FakeFz({})):
        assert RC.admits is not saved[2]
    assert (RC.place, RC.repairs, RC.admits, RC.local_groups, MG.Search.evaluate) == saved


# 3 flag-on parity + completeness + checkpoint reconstruction ----------------------------------------------------------------------------
def _mcts_plan(D, trace_on, H=7):
    fz = FakeFz(D)
    tr = TR.Tracer(enabled=trace_on)
    cfg = {**PL.CFG, **INF, "H": {"3d": H}}
    with HC.install(m_exact=5, beam=4, top=3), tr.install(fz):
        out = MG.plan(fz, row(D), None, cfg, {**MG.MCFG, "c": 0.2, "expand": "PW", "batch": 5}, search_fn=tr.sink_wrap(MG.search, "ga"))
    return out, tr, fz


def test_mcts_trace_parity_and_completeness(patched):
    a, _, fa = _mcts_plan(D7, False)
    b, tr, fb = _mcts_plan(D7, True)
    assert (a["decision"], a["seq"], a["partition"], a["E"]) == (b["decision"], b["seq"], b["partition"], b["E"])
    assert a["info"]["n_evals"] == b["info"]["n_evals"] and a["info"]["exhausted"] and b["info"]["exhausted"]
    ev = [e for e in tr.events if e["type"] == "eval"]
    assert len(ev) == b["info"]["n_evals"] and len({e["set_id"] for e in ev}) == len(ev)    # every evaluated set exactly once
    assert {e["dp"] for e in ev if e["m"] > 5} == {"BEAM"} and {e["dp"] for e in ev if 3 < e["m"] <= 5} == {"EXACT"}
    d, c = TR.select_offline(TR.state_at(tr.events), None, b["p_noop"])
    assert d == b["decision"] and c["seq"] == b["seq"] and c["partition"] == b["partition"]
    best = min((e for e in ev if e["E"] is not None), key=lambda e: (round(e["E"], 12), e["m"]))
    assert abs(best["E"] - b["E"]) < 1e-12                                 # incumbent = best evaluated set
    assert TR.scan_tokens(tr.events) == []


def test_mcts_trace_truncation_monotone(patched):
    _, tr, _ = _mcts_plan(D7, True)
    E = []
    for n in (5, 20, 80, 10 ** 6):
        d, c = TR.select_offline(TR.state_at(tr.events, n_evals=n), None, 0.01)
        E.append(c["E"] if c else math.inf)
    assert all(x >= y - 1e-12 for x, y in zip(E, E[1:]))                   # learned-energy incumbent never worsens along one trajectory


def test_ga_plan_parity(patched):
    def go(on):
        fz = FakeFz(D7); tr = TR.Tracer(enabled=on)
        orig = PL.ga
        PL.ga = tr.sink_wrap(orig, "ga")
        try:
            with tr.install(fz):
                return PL.plan(fz, row(D7), "GA", None, {**PL.CFG, **INF, "H": {"3d": 5}}), tr
        finally:
            PL.ga = orig
    (a, _), (b, tr) = go(False), go(True)
    assert (a["decision"], a["seq"], a["partition"], a["E"]) == (b["decision"], b["seq"], b["partition"], b["E"])
    assert PL.ga.__name__ == "ga"
    d, c = TR.select_offline(TR.state_at(tr.events), None, b["p_noop"])
    assert c["seq"] == b["seq"]


# 4 isolation -------------------------------------------------------------------------------------------------------------------------
def test_no_physical_modules_and_no_evaluator_reads():
    for m in ("physical3d", "evaluate_k45", "fin3d", "bd_3dt", "bwlphys", "jobs24"):
        assert m not in sys.modules
    import ast
    for f in ("trace.py", "hcap.py"):
        t = ast.parse((R11 / f).read_text())
        calls = {n.func.id for n in ast.walk(t) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        imps = {a.name for n in ast.walk(t) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names} | \
            {n.module for n in ast.walk(t) if isinstance(n, ast.ImportFrom) and n.module}
        envs = {c.value for n in ast.walk(t) if isinstance(n, ast.Subscript) for c in ast.walk(n) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
        assert "open" not in calls, f                                        # no file is opened by the planner-side R11 modules
        assert not imps & {"physical3d", "evaluate_k45", "fin3d", "jobs24", "r6", "os"}, (f, imps)
        assert not {e for e in envs if "PRIVATE" in e or "L_ref" in e or "witness" in e}, f


def test_scan_tokens_detects():
    assert TR.scan_tokens({"a": {"witness": 1}, "b": [{"L_ref": 4}]}) == ["/a/witness", "/b[0]/L_ref"]


def test_pwfix_unsticks_progressive_widening(patched):
    import pwfix
    fz = FakeFz(D7)
    S = MG.Search(fz, row(D7), {**PL.CFG, **INF, "H": {"3d": 5}, "mcts": {**MG.MCFG, "expand": "PW", "pw_k": 1.0, "pw_alpha": 0.5}}, {"cands": [], "info": {}})
    n = MG.Node(()); k = MG.Node(((0, 10),)); k.done = True
    n.kids, n.untried, n.N = [k], [(1, 11)], 1                              # PW limit ceil(1 * 1^.5) = 1 reached, the only child exhausted
    assert not S.can_expand(n)                                            # historical PoC: stuck (select returns None forever)
    with pwfix.install(True):
        assert S.can_expand(n)
    with pwfix.install(False):
        assert not S.can_expand(n)
    assert MG.Search.can_expand.__name__ == "can_expand" and not S.can_expand(n)


def _exhaust(D, H, fix, expand="PW", batch=5):
    import pwfix
    fz = FakeFz(D)
    with pwfix.install(fix):
        S = MG.Search(fz, row(D), {**PL.CFG, "wall_s": 20, "H": {"3d": H}, "mcts": {**MG.MCFG, "expand": expand, "c": 0.2, "batch": batch, "pw_k": 1.0, "pw_alpha": 0.3}}, {"cands": [], "info": {}})
        try:
            S.run()
        except TimeoutError:
            pass
    return S


def test_pwfix_exhausted_children_and_unfinished_branches(patched):
    D = {o: [10 + o, 30 + o] for o in range(6)}
    S = _exhaust(D, 4, True)
    import construct as CO
    total = sum(1 for k in range(1, 5) for _ in CO.assignments({o: v for o, v in D.items()}, k))
    assert S.root.done and len(S.evals) == total                         # every legal set evaluated, no unfinished branch left


def test_pwfix_productive_progression(patched):
    import time
    D = {o: [10 + o, 30 + o] for o in range(6)}
    t = time.perf_counter(); S = _exhaust(D, 4, True)
    assert time.perf_counter() - t < 15 and S.iters >= len(S.evals) / S.m["batch"] * 0.5   # no idle select() spin until the deadline
