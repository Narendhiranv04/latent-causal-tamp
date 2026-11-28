#!/usr/bin/env python3
"""Positive-path validation of the R11 evaluator extension (evaluator side only; never a planner).  For scenes with many movers, builds a long
EXECUTABLE relocation chain greedily with the teacher itself (step k: try remaining movers x their 3 nearest vacant legal non-goal cells; keep
the first candidate whose full prefix executes under run_xb with q_ref connectors every 3 moves), up to 12 or until no candidate works, then
re-verifies the final chain with the unchanged physical3d.job (X_CHUNKED + endpoint Y for t0 + continuous replay) plus the
drop_inner_connectors negative-control fixture.  Output: one record per scene.
    $PY3D ext_greedy.py BENCH_PUBLIC.jsonl ROOTS_DIR OUT.jsonl N_SCENES MAX_TRIES_PER_STEP"""
import json, math, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent), str(HERE.parent.parent.parent / "compose3d_k45")]
import phys_ext as PX  # noqa: E402
import physical3d as P3  # noqa: E402
import evaluate_k45 as EV  # noqa: E402
import os  # noqa: E402


def main(bench, roots, out, n, tries):
    PX.boot_ext(os.environ["FIG3_STORE"])
    rows = [json.loads(l) for l in open(bench)]
    mv = lambda r: [i for i in range(len(r["inputs"]["ids"])) if i != int(r["inputs"]["tid"])]  # noqa: E731
    rows = sorted(rows, key=lambda r: (-len(mv(r)), r["root_id"]))[:int(n)]
    with open(out, "a") as f:
        for r in rows:
            t0, c0 = time.time(), time.process_time()
            inp = r["inputs"]; ids = inp["ids"]; xy = inp["cell_xy"]
            path = str(Path(roots) / f"{r['root_id']}.json"); rec = json.loads(Path(path).read_text())
            occ = {int(c) for c in inp["cells0"]} | {int(inp["goal_cell"])}
            vac = [int(c) for c in inp["legal_cells"] if int(c) not in occ]
            chain, used, left, n_try = [], set(), list(mv(r)), 0
            while len(chain) < 12 and left:
                cand = []
                for o in left:
                    p0 = xy[str(int(inp["cells0"][o]))]
                    cand += [(math.dist(p0, xy[str(d)]), o, d) for d in vac if d not in used][:0] or \
                            [(math.dist(p0, xy[str(d)]), o, d) for d in sorted((d for d in vac if d not in used), key=lambda d: math.dist(p0, xy[str(d)]))[:3]]
                ok = None
                for _, o, d in sorted(cand)[:int(tries)]:
                    s = chain + [[o, d]]
                    order = [[ids[a], [b // 6, b % 6]] for a, b in s]
                    b = sorted(set(list(range(3, len(s), 3)) + [len(s)]))
                    n_try += 1
                    x = EV.run_xb(rec, order, set(b))
                    if x.get("x") == 1:
                        ok = (o, d); break
                if not ok:
                    break
                chain.append(list(ok)); used.add(ok[1]); left.remove(ok[0])
            res = {"root_id": r["root_id"], "movers": len(mv(r)), "chain_len": len(chain), "tries": n_try}
            if len(chain) >= 7:
                b = sorted(set(list(range(3, len(chain), 3)) + [len(chain)]))
                j = {"key": f"EXTGREEDY|{r['root_id']}|{len(chain)}", "path": path, "kind": "X_CHUNKED", "order": [[ids[a], [c // 6, c % 6]] for a, c in chain],
                     "bounds": b, "y": {"target": "t0", "goal": rec["goal"]}, "fixture": "drop_inner_connectors"}
                v = PX.job(j)
                res.update(final_x=(v.get("X") or {}).get("x"), final_y=(v.get("Y") or {}).get("y"), replay=(v.get("REPLAY") or {}).get("replay"),
                           fixture_replay=(v.get("FIXTURE_DISCONNECTED") or {}).get("replay"), fixture_failure=(v.get("FIXTURE_DISCONNECTED") or {}).get("failure"),
                           n_connectors=sum(1 for s in (v.get("X") or {}).get("trace", []) if s.get("kind") == "connector"), error=v.get("error"))
            res.update(cpu_s=round(time.process_time() - c0, 1), wall_s=round(time.time() - t0, 1))
            f.write(json.dumps(res) + "\n"); f.flush(); print(res, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:6])
