#!/usr/bin/env python3
"""R12 DISCO distillation round (native DISCO: policy on EVERY feasible expanded edge (Eq. 12), value on the success fraction of
visited descendant leaves with log(1+#leaves) weights (Eq. 1); no STOP rows (DISCO_STOP=none); horizon slot held 0 (DISCO_HFEAT=none)).
Unchanged trainer distill.distill_policy_and_value: AdamW lr 1e-3, wd 1e-4, batch 64, 45 epochs, fixed-epoch (last) checkpoint (DISCO
keeps each round's last.pth), CPU.  Round r fine-tunes from round r-1 of the same seed (round 1: P0 policy of that seed, fresh value).
Data = all streams so far (cumulative tree rounds, as the frozen R10/R11 fits).
    r12_fit.py OUT_DIR --streams R1_TREES_DIR[,R2_TREES_DIR] --roots ARM_ROOT_IDS.txt --round 1 --seeds 0,1,2
               (--p0-tmpl /.../p0/3d/s{seed}/model.pt | --prev PREV_FIT_DIR)"""
import argparse, json, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r12_common as RC  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--streams", required=True); ap.add_argument("--roots", required=True)
ap.add_argument("--round", type=int, required=True); ap.add_argument("--seeds", default="0,1,2"); ap.add_argument("--epochs", type=int, default=45)
ap.add_argument("--p0-tmpl"); ap.add_argument("--prev"); ap.add_argument("--device", default="cpu")
a = ap.parse_args()
import torch  # noqa: E402
torch.set_num_threads(int(os.environ.get("FIT_THREADS", "1")))
import data as D, distill as DS  # noqa: E402
# R12 long TRAIN roots are not in the historical snapshot: register them (manifest split TRAIN only) for distill's lineage/split check.
_snap = D.load_snapshot_rows
_man = os.environ.get("R12_MANIFEST", "/home/nav/r12/data/R12_DATASET_MANIFEST.json")
def _rows(dom, _f=_snap):
    rows = list(_f(dom)); have = {r["root_id"] for r in rows}
    if os.path.exists(_man):
        rows += [{"root_id": r["root_id"], "split": "train", "K_legacy": f"L{r['L']}", "root_sha256": r["sha256"], "family": r["family"]}
                 for r in json.load(open(_man))["roots"] if r["split"] == "TRAIN" and r["root_id"] not in have]
    return rows
D.load_snapshot_rows = _rows

out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
keep = {l.split()[0].replace("snap:", "") for l in open(a.roots) if l.strip()}
keep = {Path(k).stem if k.endswith(".json") else k for k in keep}
streams = []
for sdir in a.streams.split(","):
    ts = sorted(str(p.parent) for p in Path(sdir).glob("*/tree.json") if p.parent.name in keep and (p.parent / "driver_summary.json").exists())
    streams.append(ts)
scalers = json.loads((D.ABF_ROOT / "data/q2_3d/scalers.json").read_text())
ext = [DS.extract_dataset_from_tree_dirs([Path(t) for t in s], "3d", scalers, tree_round=i + 1, observation_schema="o0_v1", edges_mode="all_feasible")
       for i, s in enumerate(streams)]
extracted = ext[0] if len(ext) == 1 else DS.merge_extracted_datasets(ext)
stats = {"streams": [len(s) for s in streams], "roots_in_arm": len(keep), "n_policy_dst_rows": len(extracted["policy_dst_rows"]),
         "n_policy_obj_rows": len(extracted["policy_obj_rows"]), "n_value_rows": len(extracted["value_rows"]),
         "n_stop_rows": sum(r.get("is_stop", False) for r in extracted["policy_obj_rows"] + extracted["value_rows"]),
         "representation": {"H_MAX": D.H_MAX, "stop": D.STOP_MODE, "hfeat": D.HFEAT}}
assert stats["n_stop_rows"] == 0 or D.STOP_MODE != "none"
(out / "DATA_STATS.json").write_text(json.dumps(stats, indent=1)); print(stats, flush=True)
reports = []
for seed in [int(s) for s in a.seeds.split(",")]:
    dest = out / f"s{seed}"
    rep = dest / "distill_report.json"
    if rep.exists() and json.loads(rep.read_text())["completed_epochs"] == a.epochs:
        reports.append(json.loads(rep.read_text())); continue
    pp = Path(a.prev) / f"s{seed}/policy.pt" if a.prev else Path(a.p0_tmpl.format(seed=seed))
    vp = Path(a.prev) / f"s{seed}/value.pt" if a.prev else None
    t0 = time.time()
    r = DS.distill_policy_and_value("3d", extracted, pp, init_value_ckpt=vp, round_name=f"R12_P{a.round}Q{a.round}", seed=seed, epochs=a.epochs,
                                    batch_size=64, lr=1e-3, device=a.device, out_dir=dest, checkpoint_rule="fixed_epochs",
                                    resume=(dest / "trainer.pt").exists())
    r["init_policy"] = str(pp); r["init_value"] = str(vp) if vp else None
    reports.append(r)
    (out / "results.json").write_text(json.dumps({"round": a.round, "data": stats, "runs": [{k: v for k, v in x.items() if k not in ("policy_curve", "value_curve")} for x in reports]}, indent=1))
    print("seed", seed, "done", round(time.time() - t0), "s", flush=True)
(out / "COMPLETE.json").write_text(json.dumps({"checkpoint_sha256": {str(p): RC.sha256_file(p) for p in sorted(out.glob("s*/*.pt"))}}, indent=1))
