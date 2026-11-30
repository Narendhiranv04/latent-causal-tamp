#!/usr/bin/env python3
"""D3 regression: two problem sets whose chunk files share the name chunk_00 must both be converted (no overwrite), every roster
root must get exactly one line, and a root reported twice must be rejected.   python3 test_conv_d3.py"""
import csv, json, subprocess, sys, tempfile
from pathlib import Path
H = Path(__file__).resolve().parent
COLS = ["problem", "solved", "plan", "wall_time", "termination_reason", "expanded", "steps", "mp_calls", "total_filter_calls",
        "infeasible_steps", "v0", "checker", "code_commit"]
def row(pid, plan): return dict(problem=pid + ".pddl", solved=1, plan=plan, wall_time=1.0, termination_reason="goal", expanded=3,
                                 steps=4, mp_calls=1, total_filter_calls=1, infeasible_steps=0, v0=-3, checker="x", code_commit="y")
def roster(rid): return {"root_id": rid, "inputs": {"ids": ["o1", "t0"], "tid": 1, "legal_cells": [7, 8, 9], "goal_cell": 9}}
with tempfile.TemporaryDirectory() as d:
    d = Path(d); out = d / "out"
    plan = "(pick cyl_o1 shelf_interior__1_1);(put cyl_o1 shelf_interior__2_1);(pick cyl_t0 shelf_interior__0_0);(put cyl_t0 shelf_interior__3_1)"
    for s, rid in (("fresh", "rA"), ("fresh2", "rB")):
        (out / s).mkdir(parents=True)
        with open(out / s / f"{s}__chunk_00.csv", "w") as f:
            w = csv.DictWriter(f, COLS); w.writeheader(); w.writerow(row(rid, plan))
    (d / "roster.jsonl").write_text("".join(json.dumps(roster(r)) + "\n" for r in ("rA", "rB")))
    r = subprocess.run([sys.executable, str(H / "conv_r12.py"), str(out), str(d / "roster.jsonl"), str(d / "p.jsonl"), "reap_test"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    L = [json.loads(l) for l in open(d / "p.jsonl")]
    assert sorted(l["root_id"] for l in L) == ["rA", "rB"] and all(l["decision"] == "REPAIR" and len(l["moves"]) == 1 for l in L), L
    with open(out / "fresh2" / "fresh2__chunk_01.csv", "w") as f:                       # duplicate root -> must fail
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerow(row("rA", plan))
    r2 = subprocess.run([sys.executable, str(H / "conv_r12.py"), str(out), str(d / "roster.jsonl"), str(d / "p2.jsonl"), "x"],
                        capture_output=True, text=True)
    assert r2.returncode != 0 and "duplicate" in r2.stderr, r2.stderr
print("D3 regression PASS: 2 sets with chunk_00 both converted; duplicate root rejected")
