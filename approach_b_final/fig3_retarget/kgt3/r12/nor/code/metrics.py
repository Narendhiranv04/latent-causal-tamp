#!/usr/bin/env python3
"""Offline OSNet / RPNet metrics on the independent VALIDATION states (hold = 1) of a tensor file (labels only, never outcomes).
  object-selection accuracy: OSNet argmax over eligible objects is a label argmax (max blocking count);
  destination validity: RPNet argmin over legal cells has label cost < 1 (not illegal, not majority path-blocking);
  destination regret: label cost of the chosen cell - min label cost over legal cells.
Split by VAL subset (short snapshot VAL vs R12 long VAL: root ids starting with an R12 namespace are passed via --long-ids).
    metrics.py TENSORS.npz MODELDIR OUT.json [LONG_IDS.txt]"""
import json, sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import networks as NW  # noqa: E402

npz, mdir, outp = sys.argv[1:4]
long_ids = set(open(sys.argv[4]).read().split()) if len(sys.argv) > 4 else set()
D = np.load(npz)
dev = "cuda" if torch.cuda.is_available() else "cpu"
T = lambda a, dt=torch.float32: torch.as_tensor(np.asarray(a), dtype=dt, device=dev)  # noqa: E731
X, M, C, E, TM, L = T(D["X"]), T(D["M"], torch.bool), T(D["C"]), T(D["E"], torch.bool), T(D["T"], torch.bool), D["L"]
hold, roots = D["hold"], D["root"]
nets = {}
for k, cls in (("os", NW.OSNet), ("rp", NW.RPNet)):
    ck = torch.load(Path(mdir) / f"{k}.pt", map_location=dev)
    m = cls(ck["cfg"]["d"], ck["cfg"][f"{k}_layers"]).to(dev); m.load_state_dict(ck["state"]); nets[k] = m.eval()


def grp(si):
    return "long" if str(roots[si]) in long_ids else "short"


res = {"short": {"os_n": 0, "os_acc": 0, "os_mse": 0.0, "rp_n": 0, "rp_valid": 0, "rp_regret": 0.0, "rp_mse": 0.0},
       "long": {"os_n": 0, "os_acc": 0, "os_mse": 0.0, "rp_n": 0, "rp_valid": 0, "rp_regret": 0.0, "rp_mse": 0.0}}
with torch.no_grad():
    idx = [j for j, s in enumerate(D["os_i"]) if hold[s]]
    for b in range(0, len(idx), 512):
        j = np.array(idx[b:b + 512]); s = D["os_i"][j]
        p, _ = nets["os"](X[s], M[s], E[s], TM[s]); p = p.cpu().numpy(); tgt = D["os_p"][j]; el = D["E"][s]
        for r in range(len(j)):
            g = res[grp(s[r])]
            pr = np.where(el[r], p[r], -1); lab = np.where(el[r], tgt[r], -1)
            g["os_n"] += 1; g["os_acc"] += int(lab[int(np.argmax(pr))] >= lab.max() - 1e-6)
            g["os_mse"] += float((((p[r] - tgt[r]) ** 2) * el[r]).sum() / max(el[r].sum(), 1))
    idx = [j for j, s in enumerate(D["rp_i"]) if hold[s]]
    for b in range(0, len(idx), 512):
        j = np.array(idx[b:b + 512]); s = D["rp_i"][j]
        c = nets["rp"](X[s], M[s], C[s], T(D["rp_o"][j], torch.long), TM[s]).cpu().numpy(); lab = D["rp_c"][j].astype(np.float32)
        for r in range(len(j)):
            g = res[grp(s[r])]
            leg = np.flatnonzero(L[s[r]])
            if not len(leg):
                continue
            ch = leg[int(np.argmin(c[r][leg]))]
            g["rp_n"] += 1; g["rp_valid"] += int(lab[r][ch] < 1.0); g["rp_regret"] += float(lab[r][ch] - lab[r][leg].min())
            g["rp_mse"] += float(((c[r] - lab[r]) ** 2).mean())
for g in res.values():
    for k in ("os_acc", "os_mse"):
        g[k] = round(g[k] / max(g["os_n"], 1), 4)
    for k in ("rp_valid", "rp_regret", "rp_mse"):
        g[k] = round(g[k] / max(g["rp_n"], 1), 4)
Path(outp).write_text(json.dumps(res, indent=1))
print(json.dumps(res))
