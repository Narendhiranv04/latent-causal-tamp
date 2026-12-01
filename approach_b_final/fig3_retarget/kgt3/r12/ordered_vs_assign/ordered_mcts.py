"""R12 Variant A: conventional ORDERED MCTS with SINGLETON X/Y (R12 ordered-vs-assignment directive section 2).

Same candidate domain, grammar, budget/deadline, UCT, progressive widening (with the R11 pwfix unstick rule built in), batching, virtual
visits, seed derivation, reward R = exp(-E) and per-size incumbent publication as Variant B (mcts_poc.mcts_ga.Search, unchanged); only the
node semantics and the terminal energy differ:
  node   = ORDERED sequence rho = (a_1..a_m) of (object, cell) actions; expansion APPENDS one legal action (move-once, distinct initially-vacant
           destinations from D, target never moved, m <= H_eff).  No canonical order: every permutation is its own branch (no reordering
           of an existing prefix inside a branch).
  energy = E(rho) = sum_j -log max(eps, pX(a_j | S~_{a_1..a_{j-1}}, q_ref))  -  log max(eps, Y_global({a_1..a_m}))
           pX = the frozen X/Y model's marginal executability of the SINGLETON chunk (a_j,) on the canonical hypothetical scene after the
           preceding relocations (compose.Scores, the same cache Variant B uses; q_ref boundary after every relocation); Y_global = the
           frozen endpoint target feasibility (fz.y_global, cached by fz).  Prefix sums are cached on the node: a child costs exactly one
           singleton X readout + one endpoint Y readout (both cached across permutations that reach the same placed set).
           No multi-action X/Y, no order optimization, no chunk-partition optimization, no subset DP.  Every non-empty node is a complete
           candidate (partition [1]*m) and low intermediate Y never prunes.
  guidance (cheap, never the terminal score): w_y log Y_global(set(rho)+a) - w_x pX-cost of the SINGLETON (a,) at S0 - w_r rank_cVAE(a)
           + seeded Gumbel(tau) jitter.  Variant B uses the min ORDERED-PAIR cost at S0 (a multi-action readout); A uses its singleton
           equivalent (at the root both are the same singleton cost at S0).  The Y prior and its y_prior_frac cut-off are identical.
No ground-truth K / witness / labels / evaluator metadata, no physical module, no retraining."""
from __future__ import annotations

import hashlib, math, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent.parent
sys.path[:0] = [str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
import compose as CP  # noqa: E402
import planners as PL  # noqa: E402
import views as V  # noqa: E402
import mcts_ga as MG  # noqa: E402

MCFG = dict(MG.MCFG)
KIND = "ordered_singleton"


class ONode:
    __slots__ = ("seq", "parent", "F", "kids", "untried", "N", "W", "done", "evaluated", "E")

    def __init__(self, seq, parent=None):
        self.seq, self.parent, self.F = seq, parent, (0.0 if parent is None else None)
        self.kids, self.untried, self.N, self.W, self.done, self.evaluated, self.E = [], None, 0, 0.0, False, False, None


class OSearch:
    def __init__(self, fz, row0, cfg, sink):
        self.fz, self.row0, self.cfg, self.sink = fz, row0, cfg, sink
        self.m = {**MCFG, **(cfg.get("mcts") or {})}
        self.H = cfg["H"][row0["domain"]]
        self.B = PL.Budget(cfg)
        self.rng = __import__("random").Random(hashlib.sha256(f"GA-MCTS|{self.m['seed']}|{row0['root_id']}".encode()).hexdigest())  # same seed rule as B
        self.D, self.rank = MG.domain(fz, row0, self.H)
        self.acts = sorted((o, d) for o, v in self.D.items() for d in v)
        self.T = CP.Scores(fz, row0, V.rebase, tick=self.B.tick)
        self.best, self.seqs, self.sets = {}, set(), set()
        self.rstar, self.iters, self.nodes, self.dead, self.unstick = 0.0, 0, 1, 0, 0
        self.ny_req = 0
        self.tm = {"select": 0.0, "prior_y": 0.0, "eval_y": 0.0, "eval_x": 0.0, "eval_combine": 0.0, "prefetch": 0.0}
        sizes = [len(v) for v in self.D.values()]
        self.info = {"mode": "OMCTS", "D4": {str(o): v for o, v in self.D.items()}, "assign_upper_bound": {k: PL.elem(sizes, k) for k in range(1, self.H + 1)},
                     "per_size": {}, "by_size": {}, "exhausted": False, "mcts": dict(self.m), "scores_ref": self.T}
        sink["info"] = self.info

    # ------------------------------------------------------------------ cheap guidance (singleton only)
    def prefetch(self):
        self.T.need([(frozenset(), (a,)) for a in self.acts])
        self.s0 = {a: self.T.cost((), (a,)) for a in self.acts}

    def moves(self, seq):
        if len(seq) >= self.H:
            return []
        objs, used = {o for o, _ in seq}, {d for _, d in seq}
        return [a for a in self.acts if a[0] not in objs and a[1] not in used]

    def init_children(self, n):
        mv = self.moves(n.seq)
        if not mv:
            n.untried = []
            return
        kids = [tuple(sorted(n.seq + (a,))) for a in mv]
        cap = (self.fz.caps or {}).get("y_unique")
        use_y = self.m["w_y"] != 0 and (cap is None or self.fz.c.get("y_unique", 0) + len(kids) <= self.m["y_prior_frac"] * cap)
        t = time.perf_counter()
        yv = self.fz.y_global(self.row0, [list(map(list, A)) for A in kids]) if use_y else [1.0] * len(kids)
        self.ny_req += len(kids) if use_y else 0
        self.tm["prior_y"] += time.perf_counter() - t
        sc = []
        for a, y in zip(mv, yv):
            g = -math.log(max(1e-300, -math.log(max(1e-300, self.rng.random())))) if self.m["tau"] else 0.0
            s = self.m["w_y"] * math.log(max(CP.EPS, y)) - self.m["w_x"] * self.s0[a] - self.m["w_r"] * self.rank.get(a, 4) + self.m["tau"] * g
            sc.append((s, a))
        n.untried = [a for _, a in sorted(sc, key=lambda t: (t[0], t[1]))]

    # ------------------------------------------------------------------ tree policy (B's, with the R11 pwfix unstick rule)
    def can_expand(self, n):
        if not n.untried:
            return False
        if self.m["expand"] == "FULL":
            return True
        if len(n.kids) < max(1, math.ceil(self.m["pw_k"] * max(n.N, 1) ** self.m["pw_alpha"])):
            return True
        if n.kids and all(k.done for k in n.kids):
            self.unstick += 1
            return True
        return False

    def refresh(self, n):
        n.done = n.evaluated and n.untried is not None and not n.untried and all(k.done for k in n.kids)

    def select(self):
        n, path = self.root, [self.root]
        while True:
            if n.untried is None:
                self.init_children(n)
            if self.can_expand(n):
                a = n.untried.pop()
                c = ONode(n.seq + (a,), n)
                n.kids.append(c); self.nodes += 1
                path.append(c)
                for x in path:
                    x.N += 1
                return path
            live = [k for k in n.kids if not k.done and (k.evaluated or k.untried is None or k.untried)]
            if not live:
                self.refresh(n)
                for x in reversed(path[:-1]):
                    self.refresh(x)
                return None
            lnp = math.log(max(n.N, 1))
            rs = self.rstar or 1.0
            n = max(live, key=lambda k: ((k.W / k.N / rs) if k.N else math.inf) + self.m["c"] * math.sqrt(lnp / max(k.N, 1)) + 1e-12 * self.rng.random())
            path.append(n)

    # ------------------------------------------------------------------ terminal evaluation: singleton X increments + endpoint Y
    def evaluate(self, leaves):
        fz, row0 = self.fz, self.row0
        self.B.tick()
        t = time.perf_counter()
        sets = [tuple(sorted(n.seq)) for n in leaves]
        yg = dict(zip(sets, fz.y_global(row0, [list(map(list, A)) for A in sets])))
        self.ny_req += len(sets)
        t1 = time.perf_counter(); self.tm["eval_y"] += t1 - t
        self.T.need({(frozenset(n.seq[:-1]), (n.seq[-1],)) for n in leaves})
        t2 = time.perf_counter(); self.tm["eval_x"] += t2 - t1
        out = {}
        for n in sorted(leaves, key=lambda n: len(n.seq)):            # a parent expanded in the same batch is evaluated first
            self.B.tick()
            assert n.seq not in self.seqs, "ordered sequence evaluated twice"
            self.seqs.add(n.seq)
            A = tuple(sorted(n.seq))
            self.sets.add(A)
            n.F = n.parent.F + self.T.cost(n.seq[:-1], (n.seq[-1],))
            k = len(n.seq)
            c = PL.cand_of(list(n.seq), [1] * k, n.F - math.log(max(CP.EPS, yg[A])), kind=KIND, y_global=yg[A], set=[list(a) for a in A], F=n.F, n_chunks=k)
            out[n.seq] = c
            ps = self.info["per_size"].setdefault(k, {"evaluated": 0})
            ps["evaluated"] += 1
            if k not in self.best or PL.ckey(c) < PL.ckey(self.best[k]):
                self.best[k] = c
                self.publish(k, c)
        self.tm["eval_combine"] += time.perf_counter() - t2
        return out

    publish = MG.Search.publish

    # ------------------------------------------------------------------ main loop (B's)
    def run(self):
        self.B.tick()
        self.root = ONode(())
        self.root.evaluated = True
        if not self.acts:
            self.root.untried, self.root.done = [], True
        else:
            t = time.perf_counter(); self.prefetch(); self.tm["prefetch"] += time.perf_counter() - t
        while not self.root.done:
            self.B.tick()
            self.iters += 1
            paths, fails = [], 0
            while len(paths) < self.m["batch"] and fails < 4 and not self.root.done:
                t = time.perf_counter(); p = self.select(); self.tm["select"] += time.perf_counter() - t
                if p is None:
                    fails += 1; self.dead += 1
                    continue
                paths.append(p)
            if not paths:
                if self.root.done:
                    break
                continue
            res = self.evaluate([p[-1] for p in paths])
            for p in paths:
                leaf = p[-1]
                c = res[leaf.seq]
                leaf.E = c["E"]
                R = math.exp(-c["E"])
                self.rstar = max(self.rstar, R)
                leaf.evaluated = True
                if leaf.untried is None and len(leaf.seq) >= self.H:
                    leaf.untried = []
                for x in p:
                    x.W += R
                for x in reversed(p):
                    self.refresh(x)
        self.info["exhausted"] = bool(self.root.done)
        return self.finish()

    def stats(self):
        return {"n_evals": len(self.seqs), "n_orders": len(self.seqs), "n_sets": len(self.sets), "iterations": self.iters, "nodes": self.nodes,
                "dead_selections": self.dead, "pw_unstick": self.unstick, "y_requests": self.ny_req,
                "scores": {**self.T.n, "dp_lookups": 0}, "timing": {k: round(v, 3) for k, v in self.tm.items()}}

    def finish(self):
        self.info.update(self.stats())
        self.info.pop("scores_ref", None)
        return list(self.sink["cands"]), self.info


def search(fz, row0, mode, cfg=None, log=None, sink=None):
    """planners.ga-compatible signature.  -> candidates, info; fills `sink` progressively (budget stops keep every published incumbent)."""
    cfg = {**PL.CFG, **(cfg or {})}
    sink = sink if sink is not None else {"cands": [], "info": {}}
    S = OSearch(fz, row0, cfg, sink)
    try:
        return S.run()
    except BaseException:
        S.info.update(S.stats())
        raise


def plan(fz, row0, floor, cfg=None, mcfg=None, search_fn=None):
    """One Variant-A plan under planners.plan's end-to-end semantics (optional floor + search + production selection inside one deadline)."""
    cfg = {**(cfg or {}), "mcts": {**MCFG, **(mcfg or {})}}
    with MG.search_as_ga(search_fn or search):
        out = PL.plan(fz, row0, "GA", floor, cfg)
    out["arm"] = "A-ORDERED"
    return out
