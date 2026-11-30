#!/usr/bin/env python3
"""Exp B DISCO-Grid distillation (gvlab, DISCO venv, CPU): unchanged campaign.fit_worker (O0/O1 all_feasible + O0 successful_only, seeds
0-2, 45 epochs, warm start from the previous round = frozen final_merged/training/3d_R1_ALL), streams = [R0 trees, R1 trees, new depth-6
trees].  New TRAIN roots are registered as TRAIN rows (family = parent scene) so the unchanged extractor accepts them.
    disco_fit.py NEW_TREES_DIR OUT_DIR"""
import glob, json, os, re, sys
from pathlib import Path
CODE = Path(__file__).resolve().parent.parent / "disco_varH"
sys.path.insert(0, str(CODE))
os.environ.setdefault("DISCO_H", "6")
import data as D, campaign as CA  # noqa: E402
new_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
FM = Path("/scratch/nav/disco_grid/final_merged")
new = sorted(str(p.parent) for p in new_dir.glob("*/nodes.pkl") if (p.parent / "tree.json").exists())
fam = lambda r: (m.group(1) if (m := re.search(r"(3ds66-[^-]+-w\d+-s\d+|srv\d*-w\d+-s\d+|k45-b2c2-\d+)", r)) else r)  # noqa: E731
_load, _groups = D.load_snapshot_rows, D.independence_groups
NEWROWS = [{"root_id": Path(t).name, "split": "train", "K_legacy": "4+", "domain": "3d"} for t in new]
def load(dom, split=None, snap_dir=D.BASE_SNAP):
    return _load(dom, split, snap_dir) + ([r for r in NEWROWS] if split in (None, "train") else [])
def groups(rows):
    old = [r for r in rows if r["root_id"] not in {n["root_id"] for n in NEWROWS}]
    g = _groups(old); g.update({n["root_id"]: "EXPB|" + fam(n["root_id"]) for n in NEWROWS}); return g
D.load_snapshot_rows, D.independence_groups = load, groups
def tdirs(rnd):
    return sorted(str(FM / f"trees/3d/R{rnd}/{s['root_id']}/{s['root_id']}") for s in (json.loads(f.read_text()) for f in (FM / f"trees/3d/R{rnd}").glob("*/ATTEMPT_COMPLETE.json")) if s["clean"] and not s.get("cancellation"))
streams = [tdirs(0), tdirs(1), new]
out.mkdir(parents=True, exist_ok=True)
(out / "STREAMS.json").write_text(json.dumps({"streams": streams, "previous": str(FM / "training/3d_R1_ALL"), "n": [len(s) for s in streams]}, indent=1))
print({"n_trees": [len(s) for s in streams]}, flush=True)
CA.J.die_with_parent = lambda pid: None                                  # run in-process (no controller)
CA.fit_worker("3d", dict(streams=streams, previous=str(FM / "training/3d_R1_ALL"), controller_pid=os.getpid()), out, 2)
