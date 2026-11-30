#!/usr/bin/env python3
"""R12 DISCO physical implementation gates (gvlab2, DEV roots only: R11 diag_sel K1-K5, stage-1/pilot dev roots, never TEST/fresh).
Reference witnesses are used ONLY here as positive controls of env + adapter + prediction line (never given to the planner).
  G1 witness K=1..5 through the R12 RepairEnv (H_max 12): every step EXECUTED, terminal goal test z = 1, prediction line emitted with
     the full length (then verified by the unchanged R11_EXT_12 evaluator in a separate process, see gates.sh)
  G2 invalid actions rejected without execution: target moved, object moved twice, occupied destination, goal cell
  G3 ids / cells / world coordinates consistent between public row, raw record and executed physics (object at destination cell)
    gates_phys.py PUBLIC RAW_PATHS DIAG_SEL OUT_DIR"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import r12_common as RC  # noqa: E402
import data as D  # noqa: E402

pub, rawp, sel, out = sys.argv[1:5]
out = Path(out); out.mkdir(parents=True, exist_ok=True)
rows = {r[0]: r for r in RC.load_public(pub, rawp)}
S = json.loads(Path(sel).read_text())
res, preds = [], []
for K, d in sorted(S.items()):
    for rid, seq in d.items():
        _, row, raw = rows[rid]
        env = RC.make_env(out / "wit", rid, row, raw)
        t0 = time.process_time()
        st = env.reset(rid, seed=0)
        g0 = env.terminal_query(st, evaluate_y_on_x_fail=False)
        inp = row["inputs"]
        # G2 invalid actions (state unchanged afterwards)
        mov = [o for o, _ in seq]
        inv = {"target_moved": (inp["tid"], seq[0][1]), "goal_cell": (mov[0], inp["goal_cell"]),
               "occupied_dest": (mov[0], [c for i, c in enumerate(inp["cells0"]) if i != mov[0]][0])}
        g2 = {k: env.transition(st, a).failure_kind for k, a in inv.items()}
        done, err, g3 = 0, None, []
        for i, (o, c) in enumerate(seq):
            sr = env.transition(st, (int(o), int(c)))
            if sr.status != "EXECUTED":
                err = f"step{i + 1}:{sr.failure_kind}"; break
            st = sr.next_state; done += 1
            g3.append(st.cells[o] == c and st.moved_mask[o])
        if done >= 1 and len(seq) >= 2:
            again = env.transition(st, (int(seq[0][0]), int(seq[1][1])))   # first object again
            g2["object_twice"] = again.failure_kind
        z = env.terminal_query(st, evaluate_y_on_x_fail=False) if err is None else None
        ids = inp["ids"]
        pred = {"root_id": rid, "domain": "3d", "decision": "REPAIR", "moves": [{"object_id": ids[o], "object_index": int(o), "destination_cell": int(c)} for o, c in seq[:done]],
                "method": "DISCO-R12-GATE-WITNESS"} if err is None and z.success else None
        if pred:
            preds.append(pred)
        r = {"K": int(K), "root_id": rid, "initial_goal_z": g0.z_outcome, "executed": done, "err": err, "terminal_z": z.z_outcome if z else None,
             "returned_len": len(pred["moves"]) if pred else 0, "invalid": g2, "invalid_all_rejected": all(v == "INELIGIBLE" for v in g2.values()),
             "cells_consistent": all(g3), "cpu_s": round(time.process_time() - t0, 1)}
        res.append(r); print(json.dumps(r), flush=True)
(out / "witness_preds.jsonl").write_text("".join(json.dumps(p) + "\n" for p in preds))
ok = all(r["executed"] == r["K"] and r["terminal_z"] == 1 and r["returned_len"] == r["K"] and r["invalid_all_rejected"] and r["cells_consistent"] and r["initial_goal_z"] == 0 for r in res)
(out / "G1_G3.json").write_text(json.dumps({"all_pass": ok, "H_MAX": D.H_MAX, "results": res}, indent=1)); print("ALL_PASS", ok)
