"""R13 CPU lane shim (laptop / CPU-only hosts): maps every hard-coded "cuda" device in the frozen planner code to the CPU and forces
models.Frozen onto the CPU, without editing any frozen file.  Single thread.  CPU-vs-GPU parity of the capped production planner was checked
(same plan / partition / evaluated sets; |dE| <= 4e-9; phaseC_profile.json, e5/laptop_cpu_eq.jsonl).  install() must run after sys.path is set."""
import torch


def _fix(a):
    return "cpu" if (isinstance(a, str) and a.startswith("cuda")) or (isinstance(a, torch.device) and a.type == "cuda") else a


def install():
    torch.set_num_threads(1)
    mto, tto, load, gen = torch.nn.Module.to, torch.Tensor.to, torch.load, torch.Generator
    torch.nn.Module.to = lambda self, *a, **k: mto(self, *[_fix(x) for x in a], **{kk: _fix(v) for kk, v in k.items()})
    torch.Tensor.to = lambda self, *a, **k: tto(self, *[_fix(x) for x in a], **{kk: _fix(v) for kk, v in k.items()})
    torch.nn.Module.cuda = lambda self, *a, **k: self
    torch.load = lambda *a, **k: load(*a, **{**k, "map_location": "cpu"})
    torch.Generator = lambda device="cpu": gen(device=_fix(device))
    for nm in ("zeros", "ones", "empty", "tensor", "arange", "full", "as_tensor", "randn", "rand", "zeros_like", "ones_like", "full_like", "eye", "linspace"):
        f = getattr(torch, nm)
        setattr(torch, nm, (lambda f: lambda *a, **k: f(*a, **{kk: _fix(v) for kk, v in k.items()}))(f))
    import models
    init0 = models.Frozen.__init__
    models.Frozen.__init__ = lambda self, dom, device="cuda": init0(self, dom, "cpu")
