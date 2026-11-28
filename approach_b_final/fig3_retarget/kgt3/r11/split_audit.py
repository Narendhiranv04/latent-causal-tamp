#!/usr/bin/env python3
"""R11.1 split / exposure audit (evaluator side; reads the immutable LEGOLAS_FINAL_v1 registry copy in reports/r10/release only).
    python split_audit.py audit OUT.json                      -> 3D partition counts, family / template / geometry overlaps, R11 track plan
    python split_audit.py pilot PUBLIC_VAL.jsonl OUT.json [AVAIL.txt] -> deterministic stratified pilot VAL subset (STOP_DEV bucket only)
R11 VAL template split (frozen here, before any R11 outcome): bucket = int(sha256('R11-VALSPLIT|' + template_id)) % 3
    0 -> STOP_DEV (short), 1 -> STOP_CAL_SELECT (short part), 2 -> STOP_CAL_AUDIT (short part).  Template-level, so every family of a
    template lands in one bucket (VAL families are 1 scene each; templates are the coarser shared construction unit).
Nothing here is read by a planner; the planner reads only public rows (r6.public_roots schema)."""
from __future__ import annotations

import collections, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REG = HERE.parent / "reports" / "r10" / "release" / "registry.jsonl"
TRACKS = {0: "STOP_DEV", 1: "STOP_CAL_SELECT", 2: "STOP_CAL_AUDIT"}


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def load():
    R = [json.loads(l) for l in open(REG)]
    ix = {}
    for r in R:
        for _, a in r["aliases"]:
            ix[a] = r
        ix[r["canonical_root_id"]] = r
    return R, ix


def bucket(r):
    t = r.get("template_id") or r["family_id"]
    return TRACKS[int(sha("R11-VALSPLIT|" + t), 16) % 3]


def audit(out):
    R, _ = load()
    r3 = [r for r in R if r["domain"] == "3d"]
    parts = sorted({r["partition"] for r in r3})
    T, G, F = (collections.defaultdict(set) for _ in range(3))
    for r in r3:
        T[r["partition"]].add(r["template_id"]); G[r["partition"]].add(r["geom_fp"]); F[r["partition"]].add(r["family_id"])
    by = {}
    for p in parts:
        S = [r for r in r3 if r["partition"] == p]
        by[p] = {"n": len(S), "families": len(F[p]), "templates": len({r["template_id"] for r in S if r["template_id"]}),
                 "K_legacy": dict(collections.Counter(str(r["K_legacy"]) for r in S)), "L_ref": dict(collections.Counter(str(r["L_ref"]) for r in S)),
                 "exposure": dict(collections.Counter(r["exposure"] for r in S)), "n_obj": dict(sorted(collections.Counter(r["n_obj"] for r in S).items()))}
    ov = {f"{a}|{b}": {"templates": len((T[a] - {None}) & (T[b] - {None})), "geom": len(G[a] & G[b]), "families": len(F[a] & F[b])}
          for i, a in enumerate(parts) for b in parts[i + 1:]}
    ov = {k: v for k, v in ov.items() if any(v.values())}
    val = [r for r in r3 if r["partition"] == "VAL"]
    vb = collections.defaultdict(list)
    for r in val:
        vb[bucket(r)].append(r)
    split = {k: {"n": len(v), "templates": len({r["template_id"] for r in v}), "K_legacy": dict(collections.Counter(str(r["K_legacy"]) for r in v))}
             for k, v in sorted(vb.items())}
    assert not ({r["template_id"] for r in vb["STOP_DEV"]} & {r["template_id"] for r in vb["STOP_CAL_SELECT"]})
    tracks = {
        "STOP_DEV": {"sources": ["VAL template bucket STOP_DEV", "DEV_EXPOSED (20, L_ref 4/5)", "BENCH_COMP_3D 99 + MCTS/R9 traces (exploratory only, exposed)"],
                     "available": split.get("STOP_DEV", {}).get("n", 0) + by["DEV_EXPOSED"]["n"], "generate": 0},
        "STOP_CAL_SELECT": {"sources": ["VAL template bucket STOP_CAL_SELECT (short <=3 + K0 + NONE)", "NEW long families (L_ref 4/5) from unchanged R8B derivation"],
                            "available_short": split.get("STOP_CAL_SELECT", {}).get("n", 0), "long_available": 0},
        "STOP_CAL_AUDIT": {"sources": ["VAL template bucket STOP_CAL_AUDIT", "NEW long families (separate seed namespace)"],
                           "available_short": split.get("STOP_CAL_AUDIT", {}).get("n", 0), "long_available": 0},
        "STOP_TEST_FRESH": {"sources": ["NEW families only (fresh seed namespace, new templates' geometry), L_ref 0..5 + NONE"], "available": 0,
                            "note": "POOL_TEST_UNUSED (30) shares geometry with TEST_SHORT_3D -> not independent; not usable"},
        "MIXED_FIXED_3D": {"sources": ["TEST_SHORT_3D 370", "BENCH_COMP_3D 99"], "available": by["TEST_SHORT_3D"]["n"] + by["BENCH_COMP_3D"]["n"],
                           "overlap_check": {k: v for k, v in ov.items() if "TEST_SHORT_3D" in k and "BENCH_COMP_3D" in k} or "no template/geometry/family overlap"},
    }
    res = {"registry": str(REG.relative_to(HERE.parent.parent.parent.parent)), "registry_sha256": hashlib.sha256(REG.read_bytes()).hexdigest(),
           "partitions_3d": by, "overlaps_3d": ov, "val_template_split": split, "tracks": tracks,
           "rule": "bucket = int(sha256('R11-VALSPLIT|' + template_id)) % 3 -> STOP_DEV / STOP_CAL_SELECT / STOP_CAL_AUDIT"}
    Path(out).write_text(json.dumps(res, indent=1))
    print(json.dumps({"val_split": split, "overlaps": ov}, indent=1))


def pilot(public_val, out, avail=None, per=4):
    """Deterministic stratified pilot subset of public VAL rows inside the STOP_DEV bucket: `per` roots per K_legacy class
    (0, 1, 2, 3, NONE) ranked by sha256('R11-PILOT|' + root_id), restricted (if `avail` is given: lines 'root_id 0|1') to roots whose
    canonical root file is on the gvlab2 PUBLISHED_ORIGINAL mirror with sha256 == snapshot root_sha256 (outcome-independent availability).
    K_legacy is evaluator-only; it is used for sampling, never by a planner."""
    _, ix = load()
    ok = {l.split()[0] for l in open(avail) if l.split()[1] == "1"} if avail else None
    rows = [json.loads(l)["root_id"] for l in open(public_val)]
    rows = [r for r in rows if ok is None or r in ok]
    pick = []
    for K in ("0", "1", "2", "3", "NONE"):
        c = sorted((rid for rid in rows if rid in ix and str(ix[rid]["K_legacy"]) == K and bucket(ix[rid]) == "STOP_DEV"), key=lambda r: sha("R11-PILOT|" + r))
        pick += [{"root_id": rid, "K_legacy": K, "template_id": ix[rid]["template_id"], "family_id": ix[rid]["family_id"], "scene_id": ix[rid]["scene_id"]} for rid in c[:per]]
    Path(out).write_text(json.dumps({"rule": f"{per} per K_legacy in STOP_DEV bucket, sha256('R11-PILOT|'+root_id) order, canonical root file available" + (" (avail filter)" if avail else ""), "public_val_sha256":
                                     hashlib.sha256(Path(public_val).read_bytes()).hexdigest(), "roots": pick}, indent=1))
    print(len(pick), collections.Counter(p["K_legacy"] for p in pick))


if __name__ == "__main__":
    {"audit": lambda: audit(sys.argv[2]), "pilot": lambda: pilot(sys.argv[2], sys.argv[3], *(sys.argv[4:5]))}[sys.argv[1]]()
