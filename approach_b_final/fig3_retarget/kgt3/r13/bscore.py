"""R13 Phase C optimisation (opt-in, behaviour-preserving by construction): cross-scene batched X chunk scoring for compose.Scores.need.

Production Scores.need scores the missing (scene U, ordered chunk) readouts one scene at a time: per scene U it builds the hypothetical scene
(views.rebase), one XY view, one collate and ONE network forward (about 8 chunks per forward).  The batched version builds the same views for
ALL scenes of one need() call (one MCTS batch of 32 assignments -> typically tens of scenes) and runs them through ONE collate + forward
(split at MAXQ chunk queries).  XY.collate stacks views with global scene / query indices (each view keeps its own Y0 parent node), so the
per-query formulas are unchanged:  px = py * sigma(a + w) + (1 - py) * sigma(a),  py = sigma(b[parent]).
Unchanged: model checkpoints, energy formulation, DP semantics, candidate selection, caches (fz._x keyed by (skey(scene), chunk); Scores.px
keyed by (U, chunk)), the readout counters (x_unique, scenes, batches of Scores.n = per scene, as before).
Differences (declared): fz.c["batches"] counts forwards (fewer); the readout cap / deadline tick are checked per scene BEFORE the batched
forward (a cap or deadline that fires inside a need() call aborts the same need() call, so the published incumbent is unchanged; the
partially scored scenes of that aborted call differ, which no later step reads); float reductions over a larger padded batch may differ at
the ~1e-7 level (measured by eq_test)."""
import contextlib, json, math, time

MAXQ = 4096


def score_many(fz, items):
    """items: [(scene_row, [chunk seq])] -> [[{"px", ...}] per item], filling fz._x exactly as Frozen.score would."""
    import views as V
    import xy as XY
    from models import _sk
    sig = lambda t: 1.0 / (1.0 + math.exp(-float(t)))  # noqa: E731
    keys, pend = [], []                                     # pend: (item index, kr, todo seqs)
    for i, (row, seqs) in enumerate(items):
        kr = V.skey(row); keys.append(kr)
        todo = list({_sk(s): s for s in seqs if (kr, _sk(s)) not in fz._x}.values())
        nx = sum(1 for s in todo if s)
        fz._cap("x_unique", nx)                               # same cap semantics as Frozen.score, checked scene by scene
        fz.c["cache_hits"] += len(seqs) - len(todo)
        fz.c["x_unique"] += nx
        if todo:
            pend.append((i, kr, todo))
    groups, cur, nq = [], [], 0
    for p in pend:
        if cur and nq + len(p[2]) > MAXQ:
            groups.append(cur); cur, nq = [], 0
        cur.append(p); nq += len(p[2])
    if cur:
        groups.append(cur)
    for grp in groups:
        views, metas = [], []
        for i, kr, todo in grp:
            row = items[i][0]; inp = row["inputs"]
            P = lambda c, inp=inp: tuple(inp["cell_xy"][str(int(c))])  # noqa: E731
            xs = [[(int(o), P(d)) for o, d in s] for s in todo if s]
            v, _, xm = XY.make_view(row["root_id"], inp["xy0"], inp["attrs"], inp["tid"], inp["goal"], inp["base"], inp["ctx"], [], xs, XY._NoGeo)
            views.append(v); metas.append((kr, todo, xm))
        b, _ = XY.collate(views, device=fz.dev, dtype=fz.torch.float32)
        with fz.torch.inference_mode():
            C = fz.net.coeffs(b)
        bb, a, w = C["b"].double().cpu(), C["a"].double().cpu(), C["w"].double().cpu()
        par = b["parent"].cpu()
        fz.c["batches"] += 1
        qo = 0
        for v, (kr, todo, xm) in zip(views, metas):
            k = 0
            for s in todo:
                assert s, "empty chunk: Scores.need never requests the no-op endpoint"
                q = qo + xm[k]; k += 1
                py, p1, p0 = sig(bb[par[q]]), sig(a[q] + w[q]), sig(a[q])
                fz._x[(kr, _sk(s))] = {"p11": py * p1, "py": py, "px": py * p1 + (1 - py) * p0, "px1": p1, "px0": p0}
            qo += len(v["x_seqs"])
    return [[fz._x[(kr, _sk(s))] for s in seqs] for kr, (_, seqs) in zip(keys, items)]


def need_batched(self, reqs):
    t0, by = time.perf_counter(), {}
    for U, C in reqs:
        self.n["requested"] += 1
        if (U, C) not in self.px:
            by.setdefault(U, set()).add(C)
        else:
            self.n["cache_hits"] += 1
    Us = sorted(by, key=lambda u: json.dumps(sorted(u)))
    items = []
    for U in Us:
        if self.tick:
            self.tick()
        Cs = sorted(by[U])
        items.append((self.rebase(self.row0, sorted([list(a) for a in U])), [[list(a) for a in c] for c in Cs]))
    out = score_many(self.fz, items)
    for U, xs in zip(Us, out):
        for C, x in zip(sorted(by[U]), xs):
            self.px[(U, C)] = x["px"]
        self.n["x_unique"] += len(by[U]); self.n["scenes"] += 1; self.n["batches"] += 1
    self.n["wall_s"] += time.perf_counter() - t0


@contextlib.contextmanager
def install(on=True):
    import compose as CP
    old = CP.Scores.need
    if on:
        CP.Scores.need = need_batched
    try:
        yield
    finally:
        CP.Scores.need = old
