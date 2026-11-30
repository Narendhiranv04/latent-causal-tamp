#!/usr/bin/env python3
"""R12 DISCO regression tests (no physics).  Run on gvlab with hosts/env_gvlab.sh:  $PY tests/test_r12_disco.py TREE_DIR
TREE_DIR = any saved R11/R12 DISCO tree (nodes.pkl) used as an observation source; covers:
  D2 horizon sites (data.py legal actions / sequence validation, env/evaluate remaining steps, mcts/distill depth checks),
  horizon feature removal (policy.py both feature builders), STOP removal (eligibility mask, distillation rows),
  gradient presence on every trainable parameter + overfit of a tiny dataset (policy obj/dst heads, value net)."""
import copy, dataclasses, json, math, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import r12_common as RC  # noqa: E402
import numpy as np, torch  # noqa: E402
import data as D, env as E, policy as P, distill as DS, mcts as M, evaluate as EV  # noqa: E402

R = {}
def check(name, cond, detail=""):
    R[name] = bool(cond); print(("PASS " if cond else "FAIL ") + name, detail, flush=True)

tree = Path(sys.argv[1])
nodes, _ = M.load_saved_tree_nodes(tree)
root = nodes[0]; obs0 = root.obs
check("runtime_defaults", (D.H_MAX, D.STOP_MODE, D.HFEAT) == (12, "none", "none"), (D.H_MAX, D.STOP_MODE, D.HFEAT))
inp = {"cells0": list(obs0.cells), "legal_cells": list(obs0.legal_cells), "goal_cell": obs0.goal_cell, "tid": obs0.tid,
       "ids": list(obs0.ids), "attrs": list(obs0.attrs)}
mov = D.movable_object_indices(inp, "3d")
dests = D.legal_static_destinations(inp, list(obs0.cells))
# D2: legal actions exist at depths 4 and 5 (when enough movable objects / originally-empty cells exist) and vanish at H_max
for depth in sorted({4, min(5, len(mov) - 1)}):
    if len(mov) > depth and len(dests) > depth:
        pref = [(mov[i], dests[i]) for i in range(depth)]
        la = D.legal_actions_at_prefix(inp, "3d", pref)
        check(f"legal_actions_depth{depth}", len(la["relocation_actions"]) > 0, len(la["relocation_actions"]))
fake = {**inp, "cells0": list(range(40))[:len(inp["cells0"])]}
check("legal_actions_none_at_Hmax", D.legal_actions_at_prefix(inp, "3d", [(0, 0)] * 12)["relocation_actions"] == [])
seq5 = [(mov[i], dests[i]) for i in range(min(5, len(mov), len(dests)))]
check("validate_len5_ok", "length_gt_H" not in D.validate_repair_sequence(inp, "3d", seq5) and "length_gt_3" not in D.validate_repair_sequence(inp, "3d", seq5), D.validate_repair_sequence(inp, "3d", seq5))
check("validate_len13_rejected", "length_gt_H" in D.validate_repair_sequence(inp, "3d", [(mov[0], dests[0])] * 13))
if len(mov) >= 1 and len(dests) >= 2:
    check("validate_object_twice_rejected", "object_moved_twice" in D.validate_repair_sequence(inp, "3d", [(mov[0], dests[0]), (mov[0], dests[1])]))
check("validate_target_rejected", "target_moved" in D.validate_repair_sequence(inp, "3d", [(obs0.tid, dests[0])]))
check("validate_goal_cell_rejected", len(D.validate_repair_sequence(inp, "3d", [(mov[0], obs0.goal_cell)])) > 0)
occupied = [c for i, c in enumerate(obs0.cells) if i != mov[0]][0]
check("validate_occupied_dest_rejected", len(D.validate_repair_sequence(inp, "3d", [(mov[0], occupied)])) > 0)
# horizon feature removed in both builders, for several remaining-step values
scalers = json.loads((D.ABF_ROOT / "data/q2_3d/scalers.json").read_text())
vals = set()
for rem in (12, 8, 3, 1):
    o = dataclasses.replace(obs0, remaining_steps=rem, can_stop=False)
    _, _, ctx, el = P.extract_scene_object_tokens("3d", o, scalers)
    _, _, ot, _ = P.extract_query_features("3d", o, mov[0], scalers, task_on=True)
    tdim = P.task_dim("3d"); N = 36
    vals.add((float(ctx[N + tdim - 1]), float(ot[N + tdim - 1])))
    check(f"stop_not_eligible_rem{rem}", not el[P.MAXOBJ["3d"]])
check("horizon_slot_zero", vals == {(0.0, 0.0)}, vals)
# distillation: no STOP rows, policy on all feasible edges
ext = DS.extract_distillation_data_from_tree(nodes, "3d", scalers, edges_mode="all_feasible")
n_stop = sum(r.get("is_stop", False) for r in ext["policy_obj_rows"] + ext["value_rows"])
n_feas = sum(1 for n in nodes if n.parent_id is not None and not n.is_stop_node and not n.is_failed)
check("distill_no_stop_rows", n_stop == 0, n_stop)
check("distill_all_feasible_edges", len(ext["policy_dst_rows"]) == n_feas, (len(ext["policy_dst_rows"]), n_feas))
# gradient presence + tiny overfit
ext["edges_mode"] = "all_feasible"
torch.manual_seed(0)
pol = P.DiscoPolicyNet("3d"); val = P.DiscoValueNet("3d")
def T(rows, cols, bools=(), ints=()):
    return tuple(torch.as_tensor(np.stack([r[c] for r in rows]), dtype=torch.bool if c in bools else torch.long if c in ints else torch.float32) for c in cols)
td = T(ext["policy_dst_rows"], ("obj", "mask", "occ_task", "legal_dest", "target_dest"), {"mask", "legal_dest"}, {"target_dest"})
to = T(ext["policy_obj_rows"], ("scene_obj_tok", "scene_obj_mask", "scene_ctx", "elig_mask", "target_obj_or_stop"), {"scene_obj_mask", "elig_mask"}, {"target_obj_or_stop"})
tv = T(ext["value_rows"], ("scene_obj_tok", "scene_obj_mask", "scene_ctx", "action_obj_idx", "action_dest_idx", "value_target", "n_visited_leaves"), {"scene_obj_mask"}, {"action_obj_idx", "action_dest_idx"})
import hashlib
def floor(rows, keys, tgt):
    g = {}
    for r in rows:
        k = hashlib.sha256(b"".join(np.asarray(r[c]).tobytes() for c in keys)).hexdigest()
        g.setdefault(k, []).append(int(r[tgt]))
    return float(np.mean([-math.log(v.count(t) / len(v)) for v in g.values() for t in v]))
fl = floor(ext["policy_dst_rows"], ("obj", "mask", "occ_task", "legal_dest"), "target_dest") + floor(ext["policy_obj_rows"], ("scene_obj_tok", "scene_obj_mask", "scene_ctx", "elig_mask"), "target_obj_or_stop")
op = torch.optim.AdamW(pol.parameters(), 1e-3); ov = torch.optim.AdamW(val.parameters(), 1e-3)
l0p = float(pol.dst_loss(*td) + pol.obj_loss(*to)); l0v = float(val.weighted_bce_loss(*tv)[0])
for it in range(400):
    op.zero_grad(); l = pol.dst_loss(*td) + pol.obj_loss(*to); l.backward()
    ov.zero_grad(); m, _ = val.weighted_bce_loss(*tv); m.backward()
    if it == 1:   # after one update the zero-initialised task branch output layer is non-zero (design), so every used weight has gradient
        unused = {"stop_head", "obj_att_q", "obj_att_k", "obj_att_v"}   # STOP head + its attention-pooled scene summary: no STOP token in native-DISCO mode
        shift = {"obj_head.4.bias"}   # per-object logit bias: softmax shift-invariant (zero gradient by construction)
        nograd = [n for n, p in list(pol.named_parameters()) + list(val.named_parameters()) if p.requires_grad and n.split(".")[0] not in unused and n not in shift and (p.grad is None or float(p.grad.abs().sum()) == 0.0)]
        stopg = [n for n, p in pol.named_parameters() if n.startswith("stop_head") and p.grad is not None and float(p.grad.abs().sum()) > 0]
        check("gradients_all_used_params", not nograd, nograd[:8])
        check("stop_head_no_gradient", not stopg, stopg[:3])
    op.step(); ov.step()
check("overfit_policy_to_entropy_floor", float(l) < fl + 0.1, (round(l0p, 3), round(float(l), 4), "floor", round(fl, 4)))
with torch.no_grad():
    q = val.predict_q(*tv[:5]); mse = float(((q - tv[5]) ** 2).mean())
check("overfit_value_mse", mse < 0.01, (round(l0v, 3), round(float(m), 4), "mse", round(mse, 5)))
print(json.dumps({"tests": R, "all_pass": all(R.values()), "tree": str(tree), "n_nodes": len(nodes)}))
