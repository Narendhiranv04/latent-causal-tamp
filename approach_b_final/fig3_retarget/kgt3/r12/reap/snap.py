#!/usr/bin/env python3
"""R12 REAP weight snapshots: every PERIOD s copy the run's saved module files (q_gnn/q_readout/policy_gnn/policy_readout .pt +
config) into SNAPDIR/t<hours>h/, record sha256 per module and L2 / max-abs diff per module vs the previous snapshot (and vs the first)
into SNAPDIR/snapshots.jsonl.  Read-only on the run dir.   snap.py RUNLOG SNAPDIR [PERIOD_S=7200]
RUNLOG = the run's log (the SAVE_PATH=... line names the run dir under $B/outputs/model)."""
import hashlib, json, os, re, shutil, sys, time
from pathlib import Path
import torch
log, sd = Path(sys.argv[1]), Path(sys.argv[2]); per = float(sys.argv[3]) if len(sys.argv) > 3 else 7200.0
sd.mkdir(parents=True, exist_ok=True)
MODS = ["q_gnn.pt", "q_readout.pt", "policy_gnn.pt", "policy_readout.pt"]
t0 = time.time(); prev = first = None; k = 0

def rundir():
    m = re.findall(r"SAVE_PATH=(\S+)", log.read_text(errors="ignore")) if log.exists() else []
    if not m: return None
    p = Path(m[-1]); p = p if p.is_absolute() else log.parent.parent / "outputs" / "model" / p.name
    return p if p.exists() else None

def stats(a, b):
    out = {}
    for n in MODS:
        if n not in a or n not in b: continue
        sa, sb = a[n], b[n]; l2 = 0.0; mx = 0.0; nrm = 0.0
        for key in sa:
            d = (sa[key].float() - sb[key].float()); l2 += float((d ** 2).sum()); mx = max(mx, float(d.abs().max()) if d.numel() else 0.0)
            nrm += float((sb[key].float() ** 2).sum())
        out[n] = {"l2": l2 ** .5, "maxabs": mx, "rel": (l2 ** .5) / max(nrm ** .5, 1e-12)}
    return out

while True:
    rd = rundir()
    if rd is not None and all((rd / n).exists() for n in MODS):
        hrs = (time.time() - t0) / 3600; tag = f"t{k:02d}_{hrs:05.2f}h"; dst = sd / tag; dst.mkdir(exist_ok=True)
        for n in MODS + ["config.yaml"]:
            if (rd / n).exists(): shutil.copy2(rd / n, dst / n)
        sdict = {n: torch.load(dst / n, map_location="cpu") for n in MODS}
        rec = {"utc": time.strftime("%FT%TZ", time.gmtime()), "tag": tag, "run_dir": str(rd),
               "sha256": {n: hashlib.sha256((dst / n).read_bytes()).hexdigest() for n in MODS},
               "diff_prev": stats(sdict, prev) if prev else None, "diff_first": stats(sdict, first) if first else None}
        with open(sd / "snapshots.jsonl", "a") as f: f.write(json.dumps(rec) + "\n")
        prev = sdict; first = first or sdict; k += 1
        if (sd / "FINAL").exists(): break
    if (sd / "STOP").exists(): break
    time.sleep(per if k else 120)
