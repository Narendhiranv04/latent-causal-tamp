#!/usr/bin/env python3
"""R13 E2 / E2b inputs: public rows + private index for the never-traced R11 VAL buckets STOP_CAL_SELECT (E2, selection) and
STOP_CAL_AUDIT (E2b, frozen-rule confirmation).  Same construction as R11 Stage 1 (PUBLIC_stage1_val.jsonl / PRIVATE_stage1.json):
bucket = split_audit.bucket(registry record) (template-level, frozen in R11 before any outcome); public row = contracts.view3d(root json);
private = {"path", "goal", "track"}.  Gate: every STOP_DEV root rebuilt here must equal the sealed Stage-1 public row byte-for-byte.
    python e2_inputs.py R11_CODE_KGT3 VAL_DIR[:VAL_DIR2...] PUBLIC_stage1_val.jsonl OUTDIR"""
import json, sys
from pathlib import Path

KG, S1, OUT = Path(sys.argv[1]), sys.argv[3], Path(sys.argv[4])
VALS = [Path(x) for x in sys.argv[2].split(":")]                    # root dirs: R11 val_all + gvlab2 fig3/kgt3 rec3d / r4 / r5 recs (KGT3E / R44 / R51 VAL roots)
sys.path[:0] = [str(KG / "r11"), str(KG), str(KG.parent), str(KG.parent.parent)]
import split_audit as SA  # noqa: E402
import contracts as CT  # noqa: E402

_, ix = SA.load()
s1 = {json.loads(l)["root_id"]: l.rstrip("\n") for l in open(S1)}
out = {"STOP_DEV": [], "STOP_CAL_SELECT": [], "STOP_CAL_AUDIT": []}
priv, miss, same, diff = {}, [], 0, []
for f in sorted(p for V in VALS for p in V.glob("*.json")):
    rec = json.loads(f.read_text()); rid = rec["ids"]["root_id"]
    if rid not in ix:
        miss.append(rid); continue
    b = SA.bucket(ix[rid])
    row = {"root_id": rid, "domain": "3d", "inputs": CT.view3d(rec)}
    line = json.dumps(row)
    if b == "STOP_DEV" and rid in s1:
        if json.loads(line) == json.loads(s1[rid]):
            same += 1
        else:
            diff.append(rid)
    out[b].append(line)
    priv[rid] = {"path": str(f), "goal": rec["goal"], "track": "VAL_" + b}
assert not diff, ("public rebuild differs from sealed Stage-1 rows", diff[:5])
OUT.mkdir(parents=True, exist_ok=True)
for b, tag in (("STOP_CAL_SELECT", "calsel"), ("STOP_CAL_AUDIT", "calaud")):
    (OUT / f"PUBLIC_{tag}.jsonl").write_text("".join(l + "\n" for l in out[b]))
    ids = {json.loads(l)["root_id"] for l in out[b]}
    (OUT / f"PRIVATE_{tag}.json").write_text(json.dumps({k: v for k, v in priv.items() if k in ids}, indent=1))
reg_val = [r for r in {id(v): v for v in ix.values()}.values() if r["domain"] == "3d" and r["partition"] == "VAL"]
have = {json.loads(l)["root_id"] for v in out.values() for l in v}
print(json.dumps({"registry_val_not_found": sorted(r["canonical_root_id"] for r in reg_val if not ({r["canonical_root_id"]} | {a for _, a in r["aliases"]}) & have),
                  "val_files": sum(len(v) for v in out.values()) + len(miss), "missing_in_registry": len(miss),
                  "by_bucket": {k: len(v) for k, v in out.items()}, "stage1_rows_rebuilt_identical": same, "stage1_rows": len(s1)}))
