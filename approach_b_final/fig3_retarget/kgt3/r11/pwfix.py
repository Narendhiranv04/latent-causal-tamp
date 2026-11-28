"""R11 fix for a GA-MCTS progressive-widening (PW) dead-selection deadlock found in the R11 preflight (mcts_poc.mcts_ga, unchanged file).

mcts_ga.Search.select descends only into `live` children and increments visit counts N only when it EXPANDS.  Under PW a node may expand
only while len(kids) < ceil(pw_k * N^pw_alpha).  If every existing child of such a node is `done` (exhausted) and the PW limit is reached,
select() returns None without touching N, refresh() cannot mark the node done (untried is non-empty), and the node (or the whole root) is
stuck: run() spins in select() until the wall deadline with no model call (observed on a DEV root at H = 5: 100 % CPU, 0 % GPU, no new
evaluation for minutes).  The PoC's budget-stop roots may contain such idle spins.
Fix (call-scoped patch of Search.can_expand; flag-controlled; off = historical PoC behaviour): a node with untried children may also expand
when ALL of its existing children are done.  Expansion order (cheap guidance), terminal energies, constraints and selection are unchanged;
only the deadlocked cases continue exploring instead of idling."""
from __future__ import annotations

import contextlib, math


@contextlib.contextmanager
def install(enabled=True):
    import mcts_ga as MG
    orig = MG.Search.can_expand
    if not enabled:
        yield {"pw_fix": False}
        return

    def can_expand(self, n):
        if not n.untried:
            return False
        if self.m["expand"] == "FULL":
            return True
        if len(n.kids) < max(1, math.ceil(self.m["pw_k"] * max(n.N, 1) ** self.m["pw_alpha"])):
            return True
        if all(k.done for k in n.kids):
            self.__dict__["pw_unstick"] = self.__dict__.get("pw_unstick", 0) + 1
            return True
        return False
    MG.Search.can_expand = can_expand
    try:
        yield {"pw_fix": True}
    finally:
        MG.Search.can_expand = orig
