#!/usr/bin/env python3
"""R12 REAP gate G1-G3 (tiny batch, CPU): module usage, optimizer param groups exactly as reap/rl/av_star/worker.py trainer
(value_optimizer = Adam(q_readout + q_pooling, lr_readout), gnn_optimizer = Adam(q_gnn, lr_gnn)), gradient presence per module for
the trainer loss (MSE on Q + 0.1 x on-trace policy CE), parameter updates after a few steps.  Targets are synthetic (gate only).
  REAP_DATA=<reap_shelf> python gate.py DATA_NAME N_PROBLEMS OUT.json"""
import json, sys, hashlib
import torch
from reap.rl.data_layout import InputData
from reap.rl.av_star import Model
from reap.rl.av_star.utils import StateEmbedder
import reap.xmimir as xmimir
torch.manual_seed(0)
data, n, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
dl = InputData(data, train_dir="train", domain_file="domain.pddl")
model = Model.create_new(dl.domain, embedding_size=64, num_layer=30, pooling_mode="mask")
MOD = ["q_gnn", "q_readout", "q_pooling", "policy_gnn", "policy_readout", "policy_pooling"]
def flat(m): return torch.cat([p.detach().flatten().clone() for p in m.parameters()]) if any(True for _ in m.parameters()) else torch.zeros(0)
before = {k: flat(getattr(model, k)) for k in MOD}
vo = torch.optim.Adam(list(model.q_readout.parameters()) + list(model.q_pooling.parameters()), lr=3.7e-4)
go = torch.optim.Adam(model.q_gnn.parameters(), lr=1e-4)
in_opt = {id(p) for g in (vo, go) for pg in g.param_groups for p in pg["params"]}
se = StateEmbedder(model)
states = [xmimir.XSuccessorGenerator(p).initial_state for p in dl.train_problems[:n]]
rep = {"n_states": len(states), "params": {k: sum(p.numel() for p in getattr(model, k).parameters()) for k in MOD},
       "in_optimizer": {k: all(id(p) in in_opt for p in getattr(model, k).parameters()) and any(True for _ in getattr(model, k).parameters()) for k in MOD},
       "steps": []}
for step in range(5):
    batch = se.get_batch(states)
    pol, q, ab = se.run_model_no_cache(batch, q_only=False)
    target = torch.linspace(-12, -1, q.shape[0])          # synthetic remaining-actions targets
    first = torch.zeros_like(pol, dtype=torch.bool)       # synthetic on-trace action: first applicable action of each state
    seen = set()
    for i, b in enumerate(ab.tolist()):
        if b not in seen: first[i] = True; seen.add(b)
    q_loss = torch.nn.functional.mse_loss(q, target); p_loss = -torch.log(pol[first].clamp_min(1e-8)).mean()
    loss = q_loss + 0.1 * p_loss
    loss.backward()
    g = {k: (sum(float(p.grad.norm() ** 2) for p in getattr(model, k).parameters() if p.grad is not None) ** .5
             if any(p.grad is not None for p in getattr(model, k).parameters()) else None) for k in MOD}
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    vo.step(); go.step(); vo.zero_grad(); go.zero_grad()
    for k in ("policy_readout", "policy_gnn", "policy_pooling"):
        for p in getattr(model, k).parameters(): p.grad = None
    rep["steps"].append({"q_loss": float(q_loss), "policy_loss": float(p_loss), "grad_norm": g})
after = {k: flat(getattr(model, k)) for k in MOD}
rep["param_change_l2"] = {k: float((after[k] - before[k]).norm()) if before[k].numel() else None for k in MOD}
rep["n_q_rows"] = int(q.shape[0])
json.dump(rep, open(out, "w"), indent=1); print(json.dumps(rep, indent=1))
