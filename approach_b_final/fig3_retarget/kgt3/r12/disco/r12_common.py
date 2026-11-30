"""R12 DISCO common helpers: import path setup (torch appended after the physics venv so its numpy wins), row loading.

Env (set by the caller's host env file):
  DISCO_CODE   path of the R12 disco_grid package (default: ./disco_grid next to this file)
  ABF_CODE     approachb_final/code (contracts.view3d) for building public rows from raw root jsons
  TORCH_SP     optional site-packages appended LAST to sys.path to provide torch (gvlab2: abf_v3/envgpu)
  DISCO_H (12), DISCO_STOP (none), DISCO_HFEAT (none): R12 native-DISCO defaults, see disco_grid/data.py
"""
import hashlib, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = Path(os.environ.get("DISCO_CODE", HERE / "disco_grid"))
sys.path.insert(0, str(CODE))
if os.environ.get("ABF_CODE"):
    sys.path.append(os.environ["ABF_CODE"])
if os.environ.get("TORCH_SP"):
    sys.path.append(os.environ["TORCH_SP"])


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def row_from_raw(path, split="TRAIN"):
    """Public row (contracts.view3d) + raw record from a root json.  No label field is read by the planner."""
    import contracts as CT
    rec = json.loads(Path(path).read_text())
    rid = rec["ids"]["root_id"]
    return {"root_id": rid, "domain": "3d", "inputs": CT.view3d(rec), "split": split, "K_legacy": None, "masks": {}}, rec


def load_rows(spec):
    """spec: list of entries 'snap:<root_id>' (historical snapshot root, env's own loader) or a root json path.
    Returns list of (root_id, row or None, raw or None)."""
    out = []
    for s in spec:
        if s.startswith("snap:"):
            out.append((s[5:], None, None))
        else:
            row, rec = row_from_raw(s)
            out.append((row["root_id"], row, rec))
    return out


def load_public(public_jsonl, raw_paths_json):
    """Public rows (already contract views) + raw paths (gvlab2 evaluation inputs)."""
    raw = json.loads(Path(raw_paths_json).read_text())
    rows = []
    for l in open(public_jsonl):
        if l.strip():
            r = json.loads(l)
            r = {"root_id": r["root_id"], "domain": "3d", "inputs": r["inputs"], "split": None, "K_legacy": None, "masks": {}}
            rows.append((r["root_id"], r, raw[r["root_id"]]))
    return rows


def make_env(witness_dir, rid=None, row=None, rec=None):
    import env as E
    e = E.RepairEnv("3d", witness_dir=Path(witness_dir))
    if row is not None:
        e._rows_by_id = {rid: row}
        e._raw_by_id = {rid: rec if isinstance(rec, dict) else json.loads(Path(rec).read_text())}
    return e


def load_proposal(model_dir=None, p0=None, device="cpu"):
    """model_dir: distilled policy.pt + value.pt; p0: P0 model.pt (mode p0, no value)."""
    import policy as P, distill as DS
    if p0:
        pol, pck = P.load_policy_checkpoint(p0, device=device)
        return P.PolicyProposalWrapper("3d", pol, pck["scalers"], device=device, mode="p0", value_model=None)
    md = Path(model_dir)
    pol, pck = P.load_policy_checkpoint(md / "policy.pt", device=device)
    val = DS.load_value_checkpoint(md / "value.pt", device=device)[0] if (md / "value.pt").exists() else None
    meta = pck.get("r12", {})
    import data as D
    if meta and (meta.get("horizon_feature") != D.HFEAT or meta.get("stop_mode") != D.STOP_MODE):
        raise ValueError(f"checkpoint representation {meta} != runtime HFEAT={D.HFEAT} STOP={D.STOP_MODE}")
    return P.PolicyProposalWrapper("3d", pol, pck["scalers"], device=device, mode="distilled", value_model=val)
