#!/usr/bin/env python3
"""R12 NOR figures: (1) training curves (VAL loss per epoch, OSNet/RPNet, arms x seeds); (2) offline VAL object-selection accuracy and
destination validity (short vs long VAL); (3) closed-loop dev termination reasons + returned lengths per arm.
    figs_r12.py MODELS_ROOT DEV_SUMMARY.json OUTDIR"""
import json, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

mroot, devf, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
runs = sorted(d for d in mroot.iterdir() if d.is_dir() and (d / "train_report.json").exists())
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
for d in runs:
    rep = json.loads((d / "train_report.json").read_text())
    for i, k in enumerate(("os", "rp")):
        c = rep["models"][k]["curve"]
        ax[i].plot([e["epoch"] for e in c], [e["holdout"] for e in c], ("-" if d.name.startswith("A") else "--"), label=d.name)
for i, k in enumerate(("OSNet", "RPNet")):
    ax[i].set_title(f"{k}: independent VAL MSE"); ax[i].set_xlabel("epoch"); ax[i].set_yscale("log")
ax[1].legend(fontsize=7)
fig.tight_layout(); fig.savefig(out / "nor_training_curves.png", dpi=130); plt.close(fig)

fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
names = [d.name for d in runs]
for j, grp in enumerate(("short", "long")):
    M = [json.loads((d / "val_metrics.json").read_text())[grp] for d in runs]
    x = range(len(runs))
    ax[j].bar([i - 0.2 for i in x], [m["os_acc"] for m in M], 0.4, label="object-selection acc")
    ax[j].bar([i + 0.2 for i in x], [m["rp_valid"] for m in M], 0.4, label="destination validity")
    ax[j].set_xticks(list(x)); ax[j].set_xticklabels(names, rotation=45, fontsize=7); ax[j].set_ylim(0, 1.05)
    ax[j].set_title(f"{grp} VAL (labels, offline)")
ax[0].legend(fontsize=7)
fig.tight_layout(); fig.savefig(out / "nor_val_selection_metrics.png", dpi=130); plt.close(fig)

if Path(devf).exists():
    D = json.load(open(devf))
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    terms = sorted({t for v in D.values() for t in v["termination"]})
    for i, (k, v) in enumerate(sorted(D.items())):
        bottom = 0
        for t in terms:
            n = v["termination"].get(t, 0)
            ax[0].bar(i, n, bottom=bottom, label=t if i == 0 else None); bottom += n
        L = v["returned_lengths"]
        ax[1].plot([int(a) for a in L], list(L.values()), "o-", label=k)
    ax[0].set_xticks(range(len(D))); ax[0].set_xticklabels(sorted(D), rotation=30, fontsize=7); ax[0].set_title("closed-loop termination (dev)")
    ax[0].legend(fontsize=6); ax[1].set_title("returned REPAIR lengths (dev)"); ax[1].set_xlabel("moves"); ax[1].legend(fontsize=7)
    fig.tight_layout(); fig.savefig(out / "nor_dev_termination_lengths.png", dpi=130); plt.close(fig)
print("figs ->", out)
