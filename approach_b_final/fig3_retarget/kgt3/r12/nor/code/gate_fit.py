#!/usr/bin/env python3
"""Gate G5: OSNet / RPNet fit a tiny debugging set (64 samples) and every trainable parameter receives a non-zero gradient.
    gate_fit.py TENSORS.npz OUT.json"""
import json, sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import networks as NW  # noqa: E402

D = np.load(sys.argv[1])
dev = "cuda" if torch.cuda.is_available() else "cpu"
T = lambda a, dt=torch.float32: torch.as_tensor(np.asarray(a), dtype=dt, device=dev)  # noqa: E731
X, M, C, E, TM = T(D["X"]), T(D["M"], torch.bool), T(D["C"]), T(D["E"], torch.bool), T(D["T"], torch.bool)
out = {}
for name in ("os", "rp"):
    torch.manual_seed(0)
    net = (NW.OSNet(128, 3) if name == "os" else NW.RPNet(128, 2)).to(dev)
    net.train()
    for mod in net.modules():                                  # dropout off: a pure capacity / optimisation check
        if isinstance(mod, torch.nn.Dropout):
            mod.p = 0.0
    j = np.arange(64)
    si = T(D[f"{name}_i"][j], torch.long)

    def loss():
        if name == "os":
            p, _ = net(X[si], M[si], E[si], TM[si]); msk = E[si].float()
            return (((p - T(D["os_p"][j])) ** 2) * msk).sum() / msk.sum()
        return ((net(X[si], M[si], C[si], T(D["rp_o"][j], torch.long), TM[si]) - T(D["rp_c"][j])) ** 2).mean()
    opt = torch.optim.Adam(net.parameters(), lr=1e-3)
    l0 = float(loss())
    opt.zero_grad(); loss().backward()
    nograd = [n for n, p in net.named_parameters() if p.requires_grad and (p.grad is None or float(p.grad.abs().sum()) == 0.0)]
    for _ in range(600):
        opt.zero_grad(); l = loss(); l.backward(); opt.step()
    out[name] = {"loss_init": l0, "loss_final": float(loss()), "params": sum(p.numel() for p in net.parameters()),
                 "params_without_gradient": nograd, "pass": float(loss()) < 0.05 * l0 and not nograd}
Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
print(json.dumps(out))
