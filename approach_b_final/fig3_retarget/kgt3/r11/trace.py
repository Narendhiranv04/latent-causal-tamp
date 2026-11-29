"""R11.2 search-trajectory instrumentation behind a feature flag (Tracer(enabled=False) == the unmodified code path).

Non-invasive, call-scoped monkeypatching (the mcts_poc.anytime / search_as_ga pattern): planners, recursive, compose and mcts_ga files are
never edited; every patch is restored in `finally`.  Everything logged is an ONLINE quantity (public row, frozen-model readouts, counters,
time); no evaluator file, label, reference length or witness is read (tests + open-file audit).

REC temporary-task trace (one event per recursive.place call):  pre-action hypothetical scene identity (prefix, task, reservations ->
views.rebase reproduces it; skey hash), parent temporary task, depth, seed index, room, remaining eligible movers / legal cells, y0
(temporary no-op pY), the full scored candidate-group list of recursive.repairs (p11, pY_C, pX, deltaY, rank, A1 decision, admitted +
reason; truncated to the informative head with summary statistics), stop reason (depth / room / readout cap / cycle), variants returned.
Permissive diagnostic (Tracer(permissive=True)): recursive.admits always admits (no delta gate; bounded diversity / beam of recursive.repairs
kept) and one extra near-zero/negative-delta group (highest p11 with deltaY <= LOWDELTA) is appended per repair call; no teacher guidance.
GA-MCTS trace: every evaluated assignment (canonical set id, size, E, Y_global, F, partition, chunk pX list, min pX, DP kind exact/beam,
time, readout counters) + tree statistics every TREE_EVERY batches (iterations, nodes, root visits, R*, frontier = untried children).
Incumbent trajectory: the planner's own sink list is a TList (timestamped append / extend / setitem), so checkpoint incumbents are exact
truncations of the same search path (checkpoints())."""
from __future__ import annotations

import contextlib, hashlib, json, math, time

import compose as CP
import planners as PL
import recursive as RC
import views as V

LOWDELTA = 0.02
TREE_EVERY = 8
KEEP_TOP = {"p11": 16, "py": 6, "dY_hi": 6, "dY_lo": 4}
EVAL_TOKENS = ("L_ref", "K_cert", "K_legacy", "witness", "private", "outcome", "label", "phys", "teacher", "reference_len")


def cid(x):
    return hashlib.sha256(json.dumps([[int(v) for v in a] for a in x]).encode()).hexdigest()[:16]


def _c(c):
    """Compact JSON-safe candidate record."""
    if not c:
        return None
    return {"cid": cid(sorted(map(tuple, c["seq"]))), "oid": cid(c["seq"]), "seq": [list(map(int, a)) for a in c["seq"]], "partition": list(c["partition"]),
            "E": c["E"], "kind": c.get("kind"), "m": len(c["seq"]), "y_global": c.get("y_global"), "F": c.get("F"), "n_chunks": len(c["partition"]),
            "seed": c.get("seed"), "p11": c.get("p11")}


class TList(list):
    """Timestamped incumbent / candidate list (the planner's own sink)."""

    def __init__(self, tr, items=()):
        super().__init__(items)
        self.tr = tr

    def append(self, x):
        super().append(x); self.tr.log({"type": "cand", "op": "append", "i": len(self) - 1, "c": _c(x)})

    def extend(self, xs):
        for x in list(xs):
            self.append(x)

    def __iadd__(self, xs):
        self.extend(xs)
        return self

    def __setitem__(self, i, x):
        super().__setitem__(i, x); self.tr.log({"type": "cand", "op": "set", "i": i, "c": _c(x)})


class Tracer:
    def __init__(self, enabled=True, permissive=False, rec_cal=None, stop=None):
        """rec_cal: {'coef': [a, b], 'theta': t} -> REC-CAL online policy (local sufficiency on calibrated y0 + p11-ranked admission without
        a dY margin).  stop: {'coef': [a, bE, bm, b6], 'tau': t, 'times': [...]} -> ONLINE adaptive termination of GA-MCTS at checkpoint times
        when the calibrated reliability of the current incumbent (online quantities only) reaches tau."""
        self.enabled, self.permissive, self.rec_cal, self.stop = enabled, permissive, rec_cal, stop
        self.floor_seq, self._next_cp, self.stop_event = None, 0, None
        self.events, self.t0, self.n_evals, self.n_batches = [], time.perf_counter(), 0, 0
        self._stack, self._gs, self._seeds, self.fz = [], None, {}, None

    def log(self, e):
        e["t"] = round(time.perf_counter() - self.t0, 4)
        e["n_evals"] = self.n_evals
        if self.fz is not None:
            e["x_unique"], e["y_unique"] = self.fz.c.get("x_unique", 0), self.fz.c.get("y_unique", 0)
        self.events.append(e)
        return e

    # ------------------------------------------------------------------------------------------------ REC hooks
    def _place(self, orig):
        tr = self

        def place(ctx, P, E, a, pending, depth, ancestors, node):
            row0 = ctx.row0
            if "seed" in node:
                tr._seeds.setdefault(id(node), len(tr._seeds))
            parent = tr._stack[-1] if tr._stack else None
            seed_ix = tr._seeds.get(id(node)) if "seed" in node else (tr.events[parent]["seed_ix"] if parent is not None else None)
            reserved = [int(d) for _, d in pending] + [int(d) for _, d in ancestors]
            prot = [int(o) for o, _ in ancestors] + [int(a[0])]
            el = V.eligible(row0, used=[o for o, _ in P], pending=[o for o, _ in pending], protect=prot)
            legal = set(int(c) for c in row0["inputs"]["legal_cells"]) - V.forbidden(row0, reserved) - {int(d) for _, d in P} - {int(a[1])}
            ev = tr.log({"type": "temp_task", "id": len(tr.events), "parent": parent, "depth": depth, "seed_ix": seed_ix,
                         "prefix": [list(map(int, x)) for x in P], "task": list(map(int, a)), "pending": [list(map(int, x)) for x in pending],
                         "ancestors": [list(map(int, x)) for x in ancestors], "reserved": reserved,
                         "scene": V.skey(V.rebase(row0, P, task=a, reserved=reserved)), "room": ctx.m_max - len(P) - 1 - len(pending),
                         "n_eligible": len(el), "n_legal_cells": len(legal)})
            tr._stack.append(ev["id"])
            try:
                out = orig(ctx, P, E, a, pending, depth, ancestors, node)
            finally:
                tr._stack.pop()
            rec = node["children"][-1] if node.get("children") else {}
            ev.update(y0=rec.get("y_temp"), why=rec.get("why"), n_repairs=len(rec.get("repairs", [])), n_variants=len(out),
                      variants=[{"seq": [list(map(int, x)) for x in v[0]], "local_score": v[2]} for v in out[:8]], t_end=round(time.perf_counter() - tr.t0, 4))
            return out
        return place

    def _local_groups(self, orig):
        tr = self

        def lg(ctx, T, P, protect, pending, room, task_dest=None, exhaustive=False):
            out = orig(ctx, T, P, protect, pending, room, task_dest, exhaustive)
            if task_dest is not None:
                tr._gs = out
            return out
        return lg

    def _admits(self, orig):
        tr = self

        def admits(ctx, x, y0):
            r = orig(ctx, x, y0)
            return True if (tr.permissive or tr.rec_cal is not None) else r
        return admits

    def _repairs(self, orig):
        tr = self

        def repairs(ctx, T, P, a, pending, protect, room, y0):
            tr._gs = None
            n_exp = ctx.n["repair_expansions"]
            if tr.rec_cal is not None:
                a0, b0 = tr.rec_cal["coef"]
                q = 1 / (1 + math.exp(-(a0 + b0 * math.log(max(min(y0, 1 - 1e-6), 1e-6) / (1 - max(min(y0, 1 - 1e-6), 1e-6))))))
                cur = tr._stack[-1] if tr._stack else None
                if cur is not None:
                    tr.events[cur]["q_cal"] = q
                if q >= tr.rec_cal["theta"]:
                    ctx.n["rec_cal_sufficient"] = ctx.n.get("rec_cal_sufficient", 0) + 1
                    if cur is not None:
                        tr.events[cur]["rec_cal"] = "LOCAL_SUFFICIENT"
                    return []
            out = orig(ctx, T, P, a, pending, protect, room, y0)
            gs = tr._gs or []
            m = ctx.cfg.get("admit_m", 0.0)
            sc = _cached(ctx.fz, T, gs)
            rows = []
            if sc is not None:
                adm = {json.dumps(g): i for i, (g, _, _) in enumerate(out)}
                for r, (g, x) in enumerate(sorted(zip(gs, sc), key=lambda t: (-t[1]["p11"], len(t[0]), json.dumps(t[0])))):
                    rows.append({"g": g, "p11": x["p11"], "py": x["py"], "px": x["px"], "dY": x["py"] - y0, "rank_p11": r,
                                 "a1": bool(x["py"] > y0 and x["py"] >= y0 + m), "admitted": json.dumps(g) in adm})
                if tr.permissive and tr.rec_cal is None:                    # deliberately sample one near-zero / negative-delta group
                    chosen = {tuple(sorted(o for o, _ in g)) for g, _, _ in out}
                    for q in rows:
                        if q["dY"] <= LOWDELTA and tuple(sorted(o for o, _ in q["g"])) not in chosen:
                            out = list(out) + [(q["g"], q["p11"], q["py"])]; q["admitted"] = True; q["reason"] = "perm_lowdelta"
                            ctx.n["perm_lowdelta"] = ctx.n.get("perm_lowdelta", 0) + 1
                            break
                for q in rows:
                    if q["admitted"] and "reason" not in q:
                        i = [json.dumps(g) for g, _, _ in out].index(json.dumps(q["g"]))
                        q["reason"] = "p11_rank" if i < ctx.cfg["repairs_per_action"] else "ylowx_extra"
            keep = set()
            for k, (fld, sgn) in (("p11", ("p11", -1)), ("py", ("py", -1)), ("dY_hi", ("dY", -1)), ("dY_lo", ("dY", 1))):
                keep |= {i for i, _ in sorted(enumerate(rows), key=lambda t: sgn * t[1][fld])[:KEEP_TOP[k]]}
            keep |= {i for i, q in enumerate(rows) if q["admitted"]}
            dys = sorted(q["dY"] for q in rows)
            summ = {"n_groups": len(gs), "n_a1": sum(q["a1"] for q in rows), "n_admitted": sum(q["admitted"] for q in rows),
                    "max_py": max((q["py"] for q in rows), default=None), "max_p11": max((q["p11"] for q in rows), default=None),
                    "dY_q": [dys[int(f * (len(dys) - 1))] for f in (0, .25, .5, .75, 1)] if dys else None,
                    "cap": "repair_expansions" if ctx.n["repair_expansions"] == n_exp else None, "admit_m": m, "permissive": tr.permissive}
            cur = tr._stack[-1] if tr._stack else None
            if cur is not None:
                tr.events[cur]["repairs_call"] = {**summ, "cands": [rows[i] for i in sorted(keep)]}
            return out
        return repairs

    # ------------------------------------------------------------------------------------------------ GA-MCTS hook
    def _evaluate(self, orig):
        tr = self

        def evaluate(S, sets):
            out = orig(S, sets)
            tr.n_batches += 1
            me = _dp_m_exact()
            for A in sets:
                c = out.get(A)
                tr.n_evals += 1
                e = {"type": "eval", "set_id": cid(A), "set": [list(a) for a in A], "m": len(A), "E": c["E"] if c else None,
                     "y_global": c.get("y_global") if c else None, "F": c.get("F") if c else None, "partition": c["partition"] if c else None,
                     "seq": c["seq"] if c else None, "dp": "short_p11" if len(A) <= 3 else ("EXACT" if len(A) <= me else "BEAM")}
                if c:
                    e["chunk_px"] = _chunk_px(S, c)
                    e["min_px"] = min(e["chunk_px"]) if e["chunk_px"] else None
                tr.log(e)
            if tr.stop is not None:
                tr._online_stop(S)
            if tr.n_batches % TREE_EVERY == 1:
                tr.log({"type": "tree", "iters": S.iters, "nodes": S.nodes, "root_N": S.root.N, "rstar": S.rstar, "frontier": _frontier(S.root),
                        "dead": S.dead, "best_by_size": {k: v["E"] for k, v in S.best.items()}})
            return out
        return evaluate

    def _online_stop(self, S):
        el = time.perf_counter() - self.t0
        ts = self.stop["times"]
        if self._next_cp >= len(ts) or el < ts[self._next_cp]:
            return
        while self._next_cp < len(ts) and el >= ts[self._next_cp]:
            self._next_cp += 1
        cands = [c for c in state_at(self.events) if c and c["seq"]]
        if self.floor_seq:
            x = S.fz.score(S.row0, [self.floor_seq])[0]
            cands.append({"seq": self.floor_seq, "partition": [len(self.floor_seq)], "E": -math.log(max(1e-8, x["p11"])), "m": len(self.floor_seq)})
        if not cands:
            return
        c = min(cands, key=ckey)
        m = len(c["seq"]); a, bE, bm, b6 = self.stop["coef"]
        p = 1 / (1 + math.exp(-(a + bE * math.log(c["E"] + 1e-3) + bm * m + b6 * float(m >= 6))))
        self.log({"type": "stop_check", "p": p, "E": c["E"], "m": m})
        if p >= self.stop["tau"]:
            self.stop_event = {"t": round(el, 3), "p": p, "m": m, "E": c["E"]}
            raise TimeoutError("ADAPTIVE_STOP")

    # ------------------------------------------------------------------------------------------------ context
    @contextlib.contextmanager
    def install(self, fz):
        if not self.enabled:
            yield self
            return
        import mcts_ga as MG
        self.fz, self.t0 = fz, time.perf_counter()
        saved = {"place": RC.place, "local_groups": RC.local_groups, "admits": RC.admits, "repairs": RC.repairs, "evaluate": MG.Search.evaluate}
        RC.place, RC.local_groups = self._place(saved["place"]), self._local_groups(saved["local_groups"])
        RC.admits, RC.repairs = self._admits(saved["admits"]), self._repairs(saved["repairs"])
        MG.Search.evaluate = self._evaluate(saved["evaluate"])
        try:
            yield self
        finally:
            RC.place, RC.local_groups, RC.admits, RC.repairs = saved["place"], saved["local_groups"], saved["admits"], saved["repairs"]
            MG.Search.evaluate = saved["evaluate"]

    def sink_wrap(self, fn, kind="ga"):
        """Wrap a planners.ga- (kind 'ga') or planners.rec-compatible (kind 'rec') search so its sink list is a TList (flag off: fn)."""
        if not self.enabled:
            return fn
        tr = self

        def wrapped(fz, row0, mode, cfg=None, log=None, sink=None):
            sink["cands"] = TList(tr, sink["cands"])
            tr.log({"type": "search_start"})
            try:
                return fn(fz, row0, mode, cfg, sink=sink) if kind == "rec" else fn(fz, row0, mode, cfg, log=log, sink=sink)
            finally:
                tr.log({"type": "search_end"})
        return wrapped


def _cached(fz, T, gs):
    """Scores of groups already read by recursive.repairs (cache lookup; no new readout, no counter change)."""
    if not gs:
        return []
    if hasattr(fz, "_x"):
        import models as MD
        k = V.skey(T)
        try:
            return [fz._x[(k, MD._sk(g))] for g in gs]
        except KeyError:
            return None
    return fz.score(T, gs)                                                # fake models in tests


def _chunk_px(S, c):
    seq, part = [tuple(map(int, a)) for a in c["seq"]], c["partition"]
    if len(seq) <= 3:
        x = S.fz.score(S.row0, [[list(a) for a in seq]])[0]                # cache hit (already scored by short_options)
        return [x["px"]]
    out, i = [], 0
    for g in part:
        v = S.T.px.get((frozenset(seq[:i]), tuple(seq[i:i + g])))
        out.append(v); i += g
    return out


def _frontier(root):
    n, st = 0, [root]
    while st:
        x = st.pop()
        n += len(x.untried or [])
        st.extend(x.kids)
    return n


def _dp_m_exact():
    import hcap
    return hcap.ACTIVE.get("m_exact", 10 ** 9)                            # not installed: every DP is the exact compose.grouped_dp


# ---------------------------------------------------------------------------------------------------- offline checkpoint reconstruction
def ckey(c):
    return (round(c["E"], 12), len(c["seq"]), len(c["partition"]), json.dumps(c["seq"]))


def state_at(events, t=None, n_evals=None, seeds=None):
    """Replay the TList ops up to time t / evaluation count n_evals / seed indices <= seeds (REC) -> candidate list."""
    L = []
    for e in events:
        if e["type"] != "cand":
            continue
        if t is not None and e["t"] > t:
            break
        if n_evals is not None and e["n_evals"] > n_evals:
            break
        if e["op"] == "append":
            L.append(e["c"])
        else:
            L[e["i"]] = e["c"]
    if seeds is not None:
        L = [c for c in L if c.get("seed_ix") is not None and c["seed_ix"] <= seeds]
    return [c for c in L if c and c["seq"]]


def select_offline(cands, floor, p_noop, gate=0.5):
    """planners.select without S2: NOOP gate, argmin ckey over candidates + floor (floor E under the arm's model, recorded online)."""
    if p_noop is not None and p_noop >= gate:
        return "NOOP", None
    pool = list(cands) + ([floor] if floor and floor.get("seq") else [])
    if not pool:
        return "ABSTAIN", None
    return "REPAIR", min(pool, key=ckey)


def scan_tokens(obj, path=""):
    """-> evaluator-only keys found anywhere in a trace record (must be empty)."""
    bad = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if any(tok.lower() in str(k).lower() for tok in EVAL_TOKENS):
                bad.append(path + "/" + str(k))
            bad += scan_tokens(v, path + "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:50]):
            bad += scan_tokens(v, f"{path}[{i}]")
    return bad
