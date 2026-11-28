"""R11.2 horizon-cap generalization (H_max) and the declared bounded chunk DP for long assignments.

H_max is a common upper bound, never a target length:  H_eff(row) = min(H_max, #eligible movers, #initially vacant legal non-goal cells)
(the monotone grammar cannot express longer plans).  planners / recursive / mcts_ga already read cfg['H'][domain]; nothing else is changed.

Exact grouped subset DP (compose.grouped_dp) needs N_X(m) = sum_g g! C(m,g) 2^(m-g) ordered-chunk readouts on 2^m canonical scenes per
assignment (m=5: 480 / 32 scenes, m=8: 15,360 / 256, m=12: 835,584 / 4,096), so it is kept EXACT for m <= m_exact and replaced, for
larger m only, by BEAM_DP (explicitly labelled approximation, kind 'ga_dp_beam'):
    layers by |U|; before expanding layer k keep the best `beam` states (key = compose._key on (cost, chunks, path)), always retaining the
    best state of each has_multi flag; per kept state: every single (U, (a,)) is read, ordered pairs / triples only among the `top`
    best singletons at U (both / all orders); best internal permutation per unordered chunk; same has_multi admissibility and tie-break.
With beam >= #states and top >= m it equals the exact DP (tested for m <= 6).  Readouts are requested lazily per layer (batched per
scene), so compose.requests(A) returns [] for m > m_exact (no N_X(m) prefetch).  install() patches compose.grouped_dp / compose.requests
in-process and restores them (call-scoped, like mcts_poc.search_as_ga); the compose module file is never modified."""
from __future__ import annotations

import contextlib, itertools, math

import compose as CP
import views as V

DEFAULTS = {"m_exact": 6, "beam": 8, "top": 5}
_ORIG = {"grouped_dp": CP.grouped_dp, "requests": CP.requests}
STATS = {"beam_calls": 0, "exact_calls": 0, "beam_requests": 0}
ACTIVE = {}                                                               # the installed {m_exact, beam, top} (empty = not installed)


def h_eff(row0, H):
    inp = row0["inputs"]
    legal = set(int(c) for c in inp["legal_cells"]) - V.forbidden(row0)
    return max(0, min(int(H), len(V.eligible(row0)), len(legal)))


def cfg_h(cfg, row0, H):
    """-> (cfg with cfg['H'][domain] = H_eff, H_eff)."""
    he = h_eff(row0, H)
    return {**cfg, "H": {**cfg.get("H", {}), row0["domain"]: he}}, he


def beam_dp(T, A, need_multi=None, lam=0.0, before=(), beam=8, top=5):
    A, pred = sorted(CP._t(A)), CP._pred(before)
    m = len(A)
    need_multi = m > 3 if need_multi is None else need_multi
    best = {(frozenset(), False): (0.0, 0, ())}
    STATS["beam_calls"] += 1
    for k in range(m):
        layer = sorted([s for s in best if len(s[0]) == k], key=lambda s: CP._key(best[s]))
        if not layer:
            continue
        keep = layer[:beam]
        for hm in (False, True):                                          # keep the best state of each has_multi flag
            f = [s for s in layer if s[1] == hm]
            if f and f[0] not in keep:
                keep.append(f[0])
        for s in layer:
            if s not in keep:
                best.pop(s)
        req1 = [(U, (a,)) for U, _ in keep for a in A if a not in U]
        n0 = T.n["requested"]
        T.need(req1)
        multi = {}
        for U, _ in keep:
            rem = [a for a in A if a not in U]
            tops = sorted(rem, key=lambda a: (round(T.cost(U, (a,)), 12), a))[:top]
            multi[U] = [p for g in (2, 3) if len(rem) >= g for p in itertools.permutations(tops, g)]
        T.need([(U, p) for U in multi for p in multi[U]])
        STATS["beam_requests"] += T.n["requested"] - n0
        for (U, hm) in sorted(keep, key=lambda s: (CP.json.dumps(sorted(s[0])), s[1])):
            c0, n0_, path = best[(U, hm)]
            rem = [a for a in A if a not in U]
            byB = {}
            for p in [(a,) for a in rem] + multi[U]:
                if pred and not CP._ok(U, p, pred):
                    continue
                byB.setdefault(frozenset(p), []).append(p)
            for B, perms in byB.items():
                cp, p = min(((T.cost(U, p), p) for p in perms), key=lambda t: (round(t[0], 12), CP.json.dumps(t[1])))
                v = (c0 + cp + (lam if n0_ else 0.0), n0_ + 1, path + (p,))
                s2 = (U | B, hm or len(p) >= 2)
                if s2 not in best or CP._key(v) < CP._key(best[s2]):
                    best[s2] = v
    full = [best[s] for s in best if len(s[0]) == m and (s[1] or not need_multi)]
    if not full:
        return None
    F, n, path = min(full, key=CP._key)
    return F, [list(a) for c in path for a in c], [len(c) for c in path]


@contextlib.contextmanager
def install(m_exact=None, beam=None, top=None):
    """Call-scoped: exact grouped DP for |A| <= m_exact, BEAM_DP above (and no N_X prefetch for those)."""
    me = DEFAULTS["m_exact"] if m_exact is None else m_exact
    bm = DEFAULTS["beam"] if beam is None else beam
    tp = DEFAULTS["top"] if top is None else top

    def gdp(T, A, need_multi=None, lam=0.0, before=()):
        if len(A) <= me:
            STATS["exact_calls"] += 1
            return _ORIG["grouped_dp"](T, A, need_multi, lam, before)
        return beam_dp(T, A, need_multi, lam, before, bm, tp)

    def req(A, before=()):
        return _ORIG["requests"](A, before) if len(A) <= me else []

    CP.grouped_dp, CP.requests = gdp, req
    ACTIVE.update(m_exact=me, beam=bm, top=tp)
    try:
        yield dict(ACTIVE)
    finally:
        CP.grouped_dp, CP.requests = _ORIG["grouped_dp"], _ORIG["requests"]
        ACTIVE.clear()


def nx_table(ms=range(1, 13)):
    return {m: {"ordered_readouts_exact": CP.nx(m), "scenes_exact": 2 ** m} for m in ms}
