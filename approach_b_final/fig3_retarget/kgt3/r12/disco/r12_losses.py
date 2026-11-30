#!/usr/bin/env python3
"""Distillation loss curves + data volumes for the R12 DISCO fits.  r12_losses.py FITS_DIR OUT.json  (+ OUT.png)
FITS_DIR contains A_P1, A_P2, B_P1, B_P2 (each s0..s2/distill_report.json, DATA_STATS.json)."""
import json, sys
from pathlib import Path
fd, out = Path(sys.argv[1]), Path(sys.argv[2])
res = {}
for f in sorted(fd.glob("*_P*")):
    stats = json.loads((f / "DATA_STATS.json").read_text()) if (f / "DATA_STATS.json").exists() else {}
    runs = {}
    for s in sorted(f.glob("s*/distill_report.json")):
        r = json.loads(s.read_text())
        runs[s.parent.name] = {"completed_epochs": r["completed_epochs"], "cpu_s": round(r["cpu_s"], 1),
                               "policy_train_total": [round((c["train_obj_ce"] or 0) + (c["train_dst_ce"] or 0), 4) for c in r["policy_curve"]],
                               "value_train_wbce": [round(c["train_weighted_bce"], 4) for c in r["value_curve"]],
                               "value_breakdown": r.get("value_row_breakdown"), "init_policy": r.get("init_policy")}
    res[f.name] = {"data": stats, "runs": runs}
out.write_text(json.dumps(res, indent=1))
try:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    for name, v in res.items():
        for sd, r in v["runs"].items():
            ls = "-" if sd == "s0" else ":"
            ax[0].plot(r["policy_train_total"], ls, label=f"{name} {sd}" if sd == "s0" else None)
            ax[1].plot(r["value_train_wbce"], ls, label=f"{name} {sd}" if sd == "s0" else None)
    ax[0].set_title("policy train CE (obj + dst)"); ax[1].set_title("value train weighted BCE")
    for a in ax: a.set_xlabel("epoch"); a.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(str(out.with_suffix(".png")), dpi=130)
except Exception as e:
    print("plot skipped:", e)
print(json.dumps({k: {"data": v["data"], "epochs": {s: r["completed_epochs"] for s, r in v["runs"].items()}} for k, v in res.items()}, indent=1))
