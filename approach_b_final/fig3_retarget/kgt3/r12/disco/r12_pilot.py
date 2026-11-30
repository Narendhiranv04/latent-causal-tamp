#!/usr/bin/env python3
"""Pilot analysis: sim calls (transition + goal test) at the first verified solution per tree, from tree.json iteration traces.
    r12_pilot.py TREES_DIR"""
import json, sys
from pathlib import Path
rows = []
for t in sorted(Path(sys.argv[1]).glob("*/tree.json")):
    j = json.loads(t.read_text()); nodes = {n["node_id"]: n for n in j["nodes"]}
    first = next((it["transition_calls"] + it["terminal_calls"] for it in j["iteration_traces"]
                  if nodes[it["leaf_id"]]["is_stop_node"] and nodes[it["leaf_id"]]["terminal_z"] == 1), None)
    s = j["summary"]; rows.append({"root_id": t.parent.name, "calls_first_solution": first, "total_calls": s.get("total_sim_calls"),
                                   "n_succ": s.get("successful_terminal_nodes"), "cpu_s": round(s.get("cumulative_cpu_s", 0))})
found = [r["calls_first_solution"] for r in rows if r["calls_first_solution"] is not None]
C = 128 if not found else next(c for c in (64, 96, 128) if sum(f <= c for f in found) >= 0.8 * len(found))
print(json.dumps({"trees": rows, "n_found": len(found), "C_long": C}, indent=1))
