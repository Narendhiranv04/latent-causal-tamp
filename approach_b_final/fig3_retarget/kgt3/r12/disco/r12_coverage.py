#!/usr/bin/env python3
"""R12 DISCO collection coverage (directive §8): per tree-set: roots, completed trees, trees with a verified solution, verified successful
paths (successful terminal nodes) and their length distribution, per-depth coverage (executed feasible edges, failed attempts, visited
nodes, goal tests), unique physical states, action diversity (distinct (object, destination) per depth), sim calls and CPU.
    r12_coverage.py OUT.json TAG=TREES_DIR[:ROOTS.txt] ...   (+ OUT.png)"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r12_common as RC  # noqa: E402,F401
import mcts as M  # noqa: E402


def cover(tdir, keep=None):
    c = collections.Counter(); per = collections.defaultdict(collections.Counter); lens = collections.Counter()
    acts = collections.defaultdict(set); states = set(); trees = []
    for d in sorted(Path(tdir).glob("*/driver_summary.json")):
        rid = d.parent.name
        if keep is not None and rid not in keep:
            continue
        s = json.loads(d.read_text()); nodes, _ = M.load_saved_tree_nodes(d.parent)
        c["trees"] += 1; c["sim_calls"] += s.get("total_sim_calls", 0); c["cpu_s"] += s.get("cumulative_cpu_s", 0.)
        c["transition_calls"] += s.get("sim_transition_calls", 0); c["terminal_calls"] += s.get("sim_terminal_calls", 0)
        succ = [n for n in nodes if n.is_stop_node and n.terminal_z == 1]
        c["trees_solved"] += bool(succ); c["successful_paths"] += len(succ)
        for n in succ:
            lens[n.depth - 1] += 1
        for n in nodes:
            if n.is_stop_node:
                continue
            states.add(n.state_hash); per[n.depth]["nodes"] += 1; per[n.depth]["visited"] += n.visit_count > 0
            per[n.depth]["goal_tests"] += bool(n.stop_evaluated); per[n.depth]["failed_attempts_from"] += len(n.failed_attempts)
            if n.parent_id is not None and not n.is_failed:
                per[n.depth]["feasible_edges"] += 1; acts[n.depth].add(tuple(n.incoming_action))
        trees.append({"root_id": rid, "solved": bool(succ), "n_succ": len(succ), "min_len": min((n.depth - 1 for n in succ), default=None),
                      "max_depth": max(n.depth for n in nodes if not n.is_stop_node), "calls": s.get("total_sim_calls")})
    return {"totals": dict(c), "successful_path_length": {str(k): v for k, v in sorted(lens.items())}, "unique_states": len(states),
            "per_depth": {str(k): {**dict(v), "distinct_actions": len(acts[k])} for k, v in sorted(per.items())}, "trees": trees}


if __name__ == "__main__":
    out = {}
    for spec in sys.argv[2:]:
        tag, rest = spec.split("=", 1)
        tdir, _, roots = rest.partition(":")
        keep = {Path(l.split()[0]).stem for l in open(roots) if l.strip()} if roots else None
        out[tag] = cover(tdir, keep)
        print(tag, out[tag]["totals"], out[tag]["successful_path_length"], flush=True)
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
    try:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
        for tag, v in out.items():
            ds = sorted(int(k) for k in v["per_depth"])
            ax[0].plot(ds, [v["per_depth"][str(d)].get("feasible_edges", 0) for d in ds], marker="o", label=tag)
            ls = sorted(int(k) for k in v["successful_path_length"])
            ax[1].bar([l + 0.15 * list(out).index(tag) for l in ls], [v["successful_path_length"][str(l)] for l in ls], width=0.15, label=tag)
        ax[0].set_xlabel("depth"); ax[0].set_ylabel("feasible executed edges"); ax[0].set_title("DISCO per-depth coverage")
        ax[1].set_xlabel("successful path length"); ax[1].set_ylabel("verified terminal nodes"); ax[1].set_title("Verified successful paths")
        for a in ax: a.legend(fontsize=7)
        fig.tight_layout(); fig.savefig(str(Path(sys.argv[1]).with_suffix(".png")), dpi=130)
    except Exception as e:  # plotting is optional on hosts without matplotlib
        print("plot skipped:", e)
