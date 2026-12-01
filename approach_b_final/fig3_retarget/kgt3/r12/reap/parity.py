#!/usr/bin/env python3
"""R12 REAP migration parity check (gvlab2 -> Blackwell). Loads the architecture from MODEL_DIR, the weights + both Adam states from
RESUME, encodes the initial states of the first N train problems of DATA (REAP_DATA layout), and records on CPU and (if present) GPU:
the Q values, the policy head output, and the parameters after one Adam step of each restored optimizer on a fixed synthetic loss
(tests optimizer-state restoration: exp_avg/exp_avg_sq/step all enter the update). Compare two hosts' JSON with --cmp A B.
  REAP_DATA=<reap_shelf> OMP_NUM_THREADS=1 python parity.py MODEL_DIR RESUME DATA N OUT.json
  python parity.py --cmp A.json B.json"""
import json, sys, hashlib
if sys.argv[1] == "--cmp":
    a, b = (json.load(open(f)) for f in sys.argv[2:4]); rep = {}
    for dev in ("cpu", "cuda"):
        if dev in a and dev in b:
            rep[dev] = {k: max(abs(x - y) for x, y in zip(a[dev][k], b[dev][k])) for k in a[dev]}
    rep["resume_meta_equal"] = a["meta"] == b["meta"]; rep["weights_sha_equal"] = a["weights_sha"] == b["weights_sha"]
    print(json.dumps(rep, indent=1)); sys.exit(0)
import torch
from reap.rl.data_layout import InputData
from reap.rl.av_star import Model
from reap.rl.av_star.utils import StateEmbedder
import reap.xmimir as xmimir
mdir, res, data, n, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
torch.use_deterministic_algorithms(False)
rs = torch.load(res, map_location="cpu", weights_only=False)
dl = InputData(data, train_dir="train", domain_file="domain.pddl")
probs = sorted(dl.train_problems, key=lambda p: p.filepath)[:n]
rep = {"meta": {k: int(rs[k]) for k in ("i", "total_data", "total_backprops")}, "problems": [str(p.filepath).split("/")[-1] for p in probs],
       "weights_sha": hashlib.sha256(b"".join(v.cpu().numpy().tobytes() for _, v in sorted(rs["model"].items()))).hexdigest()[:16],
       "adam_steps": [int(s["step"]) for o in ("value_opt", "gnn_opt") for s in rs[o]["state"].values()][:2]}
for dev in ["cpu"] + (["cuda"] if torch.cuda.is_available() else []):
    model = Model.load_from_folder(mdir); model.load_state_dict(rs["model"]); model.to(dev)
    se = StateEmbedder(model)
    states = [xmimir.XSuccessorGenerator(p).initial_state for p in probs]
    batch = se.get_batch(states).to(dev)
    pol, q, ab = se.run_model_no_cache(batch, q_only=False)
    vo = torch.optim.Adam(list(model.q_readout.parameters()) + list(model.q_pooling.parameters()), lr=3.7e-4)
    go = torch.optim.Adam(model.q_gnn.parameters(), lr=1e-4)
    vo.load_state_dict(rs["value_opt"]); go.load_state_dict(rs["gnn_opt"])
    loss = torch.nn.functional.mse_loss(q, torch.full_like(q, -5.0))
    loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); vo.step(); go.step()
    after = torch.cat([p.detach().flatten() for p in list(model.q_gnn.parameters()) + list(model.q_readout.parameters())]).cpu()
    before = torch.cat([rs["model"][k].flatten() for k, _ in [(f"q_gnn.{n}", 0) for n, _ in model.q_gnn.named_parameters()] +
                        [(f"q_readout.{n}", 0) for n, _ in model.q_readout.named_parameters()]])
    rep[dev] = {"q": q.detach().cpu().flatten().tolist(), "policy": pol.detach().cpu().flatten().tolist()[:200],
                "step_delta_first1000": (after - before)[:1000].tolist(), "step_delta_norm": [float((after - before).norm())]}
    rep[dev + "_n_q"] = int(q.numel())
json.dump(rep, open(out, "w")); print(json.dumps({k: v for k, v in rep.items() if k not in ("cpu", "cuda")}))
