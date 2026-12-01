"""Regression tests for R12 Variant A (ordered singleton MCTS).  Fake deterministic model (mcts_poc tests' FakeFz); no GPU, no physics."""
from __future__ import annotations

import itertools, json, math, subprocess, sys
from pathlib import Path

import pytest

OV = Path(__file__).resolve().parents[1]
KG = OV.parent.parent
sys.path[:0] = [str(OV), str(KG / "mcts_poc"), str(KG / "mcts_poc" / "tests"), str(KG), str(KG.parent), str(KG.parent.parent)]
import compose as CP  # noqa: E402
import construct as CO  # noqa: E402
import planners as PL  # noqa: E402
import mcts_ga as MG  # noqa: E402
import ordered_mcts as OM  # noqa: E402
from test_mcts_ga import FakeFz, TID, D_SMALL, INF, row, patched, clock  # noqa: E402,F401


def run_osearch(D, mcfg=None, cfg=None, fz=None, H=5):
    fz = fz or FakeFz(D)
    sink = {"cands": [], "info": {}}
    c = {**PL.CFG, **INF, **(cfg or {}), "H": {"3d": H}, "mcts": {**OM.MCFG, **(mcfg or {})}}
    S = OM.OSearch(fz, row(D), c, sink)
    cands, info = S.run()
    return S, cands, info, fz


def all_ordered(D, H=5):
    D = {o: v for o, v in D.items() if o != TID}
    for k in range(1, H + 1):
        for A in CO.assignments(D, k):
            yield from itertools.permutations(tuple(sorted(A)))


def ref_energy(fz, r0, seq):
    """Independent recomputation: sum of singleton -log pX on the rebased prefix scene - log Y_global(set)."""
    F = 0.0
    for j, a in enumerate(seq):
        S = PL.V.rebase(r0, sorted([list(b) for b in seq[:j]]))
        F += -math.log(max(CP.EPS, fz.score(S, [[list(a)]])[0]["px"]))
    y = fz.y_global(r0, [sorted([list(b) for b in seq])])[0]
    return F - math.log(max(CP.EPS, y)), F


# gate 4/5/6/7: action representation, hypothetical scene updates, energy, X and Y
def test_energy_equals_independent_singleton_sum(patched):
    S, cands, info, fz = run_osearch(D_SMALL, {"expand": "FULL", "batch": 9})
    ref = FakeFz(D_SMALL)
    for seq in itertools.islice(sorted(S.seqs), 0, None, 13):
        E, F = ref_energy(ref, row(D_SMALL), seq)
        n = S.root
        for j in range(len(seq)):
            n = next(k for k in n.kids if k.seq == seq[:j + 1])
        assert abs(n.F - F) < 1e-12 and abs(n.E - E) < 1e-12
    for c in cands:
        E, F = ref_energy(ref, row(D_SMALL), [tuple(a) for a in c["seq"]])
        assert abs(c["E"] - E) < 1e-12 and c["partition"] == [1] * len(c["seq"]) and c["kind"] == OM.KIND


# no multi-action X readouts anywhere (search, guidance, evaluation)
def test_only_singleton_x_queries(patched, monkeypatch):
    seen = []
    orig = FakeFz.score

    def score(self, S, seqs):
        seen.extend(len(s) for s in seqs)
        return orig(self, S, seqs)
    monkeypatch.setattr(FakeFz, "score", score)
    S, *_ = run_osearch(D_SMALL, {"expand": "PW", "c": 0.2})
    assert seen and set(seen) == {1}
    assert all(len(C) == 1 for (_, C) in S.T.px)


# ordered tree: every legal permutation is its own node, evaluated exactly once; exhausting = all ordered sequences
@pytest.mark.parametrize("expand", ["FULL", "PW"])
def test_exhaustive_enumerates_every_order_once(patched, expand):
    D = {0: [10, 11], 1: [11, 12], 2: [13], 3: [14], TID: [17]}
    S, cands, info, _ = run_osearch(D, {"expand": expand, "batch": 5})
    want = set(all_ordered(D))
    assert info["exhausted"] and S.seqs == want and info["n_orders"] == len(want)
    assert info["n_sets"] == len({tuple(sorted(s)) for s in want})
    for s in S.seqs:                                                 # grammar: move-once, distinct destinations, D membership, no target
        objs, ds = [o for o, _ in s], [d for _, d in s]
        assert len(set(objs)) == len(objs) and len(set(ds)) == len(ds) and TID not in objs and all(d in D[o] for o, d in s)


# exhausted search == brute-force argmin over all ordered sequences (gate 6) and per-size incumbents
def test_exhausted_plan_equals_bruteforce(patched):
    D = {0: [10, 11], 1: [11, 12], 2: [13], 3: [14]}
    out = OM.plan(FakeFz(D), row(D), None, {**INF, "H": {"3d": 4}}, {"expand": "PW", "c": 0.2})
    ref = FakeFz(D)
    best = min(([list(a) for a in s] for s in all_ordered(D, 4)),
               key=lambda s: (round(ref_energy(ref, row(D), [tuple(a) for a in s])[0], 12), len(s), len(s), json.dumps(s)))
    assert out["info"]["exhausted"] and out["decision"] == "REPAIR" and out["arm"] == "A-ORDERED"
    assert out["seq"] == best and out["partition"] == [1] * len(best)


# lengths 1..5 (gates 2/3: no hidden K = 3 restriction) and low intermediate Y never prunes
class DesignedFz(FakeFz):
    """Y_global is high only for one designed set GOAL (low for every subset of it); X singletons all 0.9."""
    GOAL = ()

    def score(self, S, seqs):
        self.c["x_unique"] += len(seqs)
        return [{"px": 0.9, "p11": 0.5, "py": 0.5} for _ in seqs]

    def y_global(self, row0, E):
        self.c["y_unique"] += len(E)
        return [0.95 if sorted(map(tuple, e)) == sorted(self.GOAL) else 1e-4 for e in E]


@pytest.mark.parametrize("k", [1, 2, 3, 4, 5])
def test_returns_designed_length_k(patched, k):
    D = {i: [20 + i, 40 + i] for i in range(5)}
    fz = DesignedFz(D); fz.GOAL = [(i, 40 + i) for i in range(k)]
    out = OM.plan(fz, row(D), None, {**INF, "H": {"3d": 5}}, {"expand": "PW", "c": 0.2})
    assert out["decision"] == "REPAIR" and len(out["seq"]) == k and sorted(map(tuple, out["seq"])) == sorted(fz.GOAL)
    assert out["partition"] == [1] * k


def test_horizon_twelve_lengths_beyond_five(patched):
    D = {i: [20 + i] for i in range(7)}
    fz = DesignedFz(D); fz.GOAL = [(i, 20 + i) for i in range(7)]
    out = OM.plan(fz, row(D), None, {**INF, "H": {"3d": 12}, "wall_s": 1e9}, {"expand": "PW", "c": 0.2})
    assert len(out["seq"]) == 7


# prefix-energy cache + singleton prediction reuse across permutations (gate 12: cache keys)
def test_prefix_cache_and_readout_reuse(patched):
    D = {0: [10, 11], 1: [11, 12], 2: [13], 3: [14]}
    S, _, info, fz = run_osearch(D, {"expand": "FULL"}, H=4)
    keys = {(frozenset(s[:-1]), (s[-1],)) for s in S.seqs}
    assert set(S.T.px) == keys and info["scores"]["x_unique"] == len(keys) < len(S.seqs)
    # cache keys are by (placed SET, action): two orders of the same prefix share, different sets never do
    a, b, c = (0, 10), (1, 12), (2, 13)
    assert S.T.px[(frozenset([a, b]), (c,))] == S.T.px[(frozenset([b, a]), (c,))]
    assert (frozenset([a]), (c,)) in S.T.px and S.T.px[(frozenset([a]), (c,))] != S.T.px[(frozenset([a, b]), (c,))]


# gate 13: timeout accounting with an incumbent
def test_deadline_respected_with_incumbent(patched, clock):
    D = {i: [10 + i, 30 + i] for i in range(8)}
    fz = FakeFz(D, dt=0.05, clock=clock)
    out = OM.plan(fz, row(D), None, {"wall_s": 6.0, "select_reserve": {"wall_s": 1.0, "x_unique": 64, "y_unique": 8}}, {"batch": 4})
    assert out["stop"].startswith("TimeoutError") and out["budget_stop"] and out["info"]["exhausted"] is False
    assert out["decision"] == "REPAIR" and out["deadline_overrun_s"] <= 0.2 and out["info"]["n_evals"] > 0


def test_empty_domain_abstains(patched):
    out = OM.plan(FakeFz({}), row({TID: [1]}), None, INF, {})
    assert out["decision"] == "ABSTAIN" and out["seq"] is None


# fallback disabled path: floor None never appears; with a floor it is charged and selectable exactly as for Variant B
def test_floor_symmetry(patched):
    D = {0: [10, 11], 1: [12]}
    a = OM.plan(FakeFz(D), row(D), None, INF, {})
    assert a["floor_wall_s"] is None and a["kind"] == OM.KIND
    b = MG.plan(FakeFz(D), row(D), None, INF, {})
    assert b["floor_wall_s"] is None and b["kind"] != "production_floor"


# same seed rule, identical domain as B
def test_same_domain_and_seed_as_variant_b(patched):
    sinkA, sinkB = {"cands": [], "info": {}}, {"cands": [], "info": {}}
    cfg = {**PL.CFG, **INF, "mcts": {**OM.MCFG, "seed": 2}}
    A = OM.OSearch(FakeFz(D_SMALL), row(D_SMALL), cfg, sinkA)
    B = MG.Search(FakeFz(D_SMALL), row(D_SMALL), cfg, sinkB)
    assert A.D == B.D and A.acts == B.acts and A.rng.random() == B.rng.random() and A.m == B.m


# gate 10: no evaluator-only tokens / physical modules
FORBIDDEN = ("witness", "L_ref", "K_cert", "K_legacy", "PRIVATE", "physical", "mujoco", "jobs24", "teacher", "labels", "oracle")


def test_static_no_evaluator_or_physical_tokens():
    src = (OV / "ordered_mcts.py").read_text()
    code = "\n".join(l.split("#")[0] for l in src.split('"""', 2)[-1].splitlines())
    assert not [t for t in FORBIDDEN if t in code]


def test_no_physical_module_loaded_after_planning():
    prog = f"""
import sys, json; sys.path[:0] = {[str(OV), str(KG / 'mcts_poc'), str(KG / 'mcts_poc' / 'tests'), str(KG), str(KG.parent), str(KG.parent.parent)]!r}
import test_mcts_ga as T, planners as PL, ordered_mcts as OM
PL.V.eligible = lambda r, *a, **k: sorted(o for o in r['D'] if o != T.TID)
PL.V.legal_seq = lambda r, s, H: True
PL.V.rebase = lambda r, U, **k: json.dumps(sorted(map(list, U)))
OM.plan(T.FakeFz(T.D_SMALL), T.row(T.D_SMALL), None, T.INF, {{}})
print(json.dumps([m for m in sys.modules if any(t in m.lower() for t in ('physical', 'mujoco', 'jobs24', 'teacher', 'pybullet', 'ompl'))]))
"""
    out = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
    assert json.loads(out) == []
