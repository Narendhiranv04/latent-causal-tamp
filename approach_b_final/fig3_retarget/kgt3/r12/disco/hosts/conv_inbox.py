import json, os, sys
# DISCO closed-loop prediction -> INVENTORY inbox row (bounds [L]: one chunk, carried state; physical_calls = transition + terminal).
with open(sys.argv[2] + ".tmp", "w") as g:
    for l in open(sys.argv[1]):
        r = json.loads(l); c = r["physical_calls"]
        g.write(json.dumps({"root_id": r["root_id"], "domain": "3d", "decision": r["decision"], "moves": r["moves"], "bounds": [len(r["moves"])] if r["moves"] else [],
            "method": r["method"], "seed": r["seed"], "wall_s": r["wall_s"], "cpu_s": r["cpu_s"], "cpu_s_basis": "process CPU, 1 thread",
            "physical_calls": c["transition"] + c["terminal"], "planner_calls": c["planner"], "policy_calls": r["policy_calls"], "value_calls": r["value_calls"],
            "termination": r["termination"], "model_hash": r["model_hash"], "host": r["host"], "anytime_success_goal_test": r["anytime_success"]}) + "\n")
os.replace(sys.argv[2] + ".tmp", sys.argv[2])
