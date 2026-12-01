#!/usr/bin/env python3
"""R12 dataset + evaluation inventory (directive sections 3-5). Read-only: rebuilds nothing.

  python3 build_inventory.py collect   # tiny read-only ssh reads (gvlab2 / gvlab / Blackwell) -> cache/*.json.gz
  python3 build_inventory.py build     # cache + local release copies -> R12_DATASET_INVENTORY.json + cohorts/*.tsv

Identity keys: registry scene_id = 'S<dom>-' + geom_fp[:16] (R10 inventory.geom_fp); planner/results files key on root_id
(= registry canonical_root_id for R10 cohorts, PRIVATE_fresh root_id for fresh-118). Leakage = a method TRAIN/VAL root that maps
to an evaluation scene by root id, registry family, exact geometry, R12 layout signature, lineage regex family or 3D object multiset.
"""
import gzip, hashlib, json, re, subprocess, sys, collections as C
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = HERE.parents[5]                                   # .claude/worktrees
REL = WT / "fig3/approach_b_final/fig3_retarget/kgt3/reports/r10/release"
R10R = REL.parent
R11 = WT / "r11/approach_b_final/fig3_retarget/kgt3/r11"
AUD = WT / "r11-baseline-audit/approach_b_final/fig3_retarget/kgt3/r11"
R12D = HERE.parent / "data"
DISCO0 = WT / "disco-grid-stage2/baselines/disco_grid/reports/final"
CACHE, COH = HERE / "cache", HERE / "cohorts"
NW = "/home/projects/long-horizon/naren_workspace"
G2 = "gvlab2:" + NW
FAM_RE = re.compile(r'^(3ds66-[^-]+-w\d+-s\d+)')

# ----------------------------------------------------------------------------------------------------------- remote reads
_FP = r'''
import json,hashlib,glob,os,collections as C
def H(o): return hashlib.sha256(json.dumps(o,separators=(",",":"),sort_keys=True).encode()).hexdigest()
def gfp(v): return H([sorted([int(c)]+[round(float(a),6) for a in at] for c,at in zip(v["cells0"],v["attrs"])),int(v["cells0"][v["tid"]]),int(v["goal_cell"])])
def ifp(v): return H(sorted([round(float(a),6) for a in at] for at in v["attrs"]))
def _h(x): return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()[:16]
def sig_pub(i): return _h([sorted((int(c),round(a[2],4),round(a[3],4)) for c,a in zip(i["cells0"],i["attrs"])),int(i["cells0"][int(i["tid"])]),int(i["goal_cell"])]), _h(sorted((round(a[2],4),round(a[3],4)) for a in i["attrs"]))
def sig_raw(r):
    c=r["initial_cells"]; t=c["t0"]
    return _h([sorted((c[o["id"]][0]*6+c[o["id"]][1],round(o["size"],4),round(o["height"],4)) for o in r["objects"]),t[0]*6+t[1],r["goal"][0]*6+r["goal"][1]]), _h(sorted((round(o["size"],4),round(o["height"],4)) for o in r["objects"]))
def sha(p): return hashlib.sha256(open(p,"rb").read()).hexdigest()
NW="/home/projects/long-horizon/naren_workspace"; LR="/home/projects/long-horizon/learned_reap/reap_shelf"
'''
COLLECT = {
    "g2": ("gvlab2", _FP + r'''
out={"public":{},"private":{},"dirs":{},"roots":{}}
P=NW+"/r10/k3eval/runs/public/"; A=NW+"/r10/release/LEGOLAS_FINAL_v1/"
pubs={"r10t_3d":P+"public_r10t_3d.jsonl","r10u_3d":P+"public_r10u_3d.jsonl","r10u_2d":P+"public_r10u_2d.jsonl","val10_2d":P+"public_val10_2d.jsonl",
 "val10_3d":P+"public_val10_3d.jsonl","comp99":NW+"/r11/baselines/input/public_comp.jsonl","fresh118":NW+"/r11/fresh/PUBLIC_fresh.jsonl",
 "feas319":A+"annex_feas3d/public_feas3d.jsonl","feas28":A+"annex_feas3d/public_feas3d_unknown.jsonl"}
for k,p in pubs.items():
    rows=[]
    for l in open(p):
        r=json.loads(l); v=r["inputs"]; s=sig_pub(v) if r.get("domain","3d").lower().startswith("3") else (None,None)
        rows.append([r["root_id"],gfp(v),ifp(v),len(v["ids"]),s[0],s[1]])
    out["public"][k]={"path":p,"sha256":sha(p),"rows":rows}
for k in ["r10t_3d","r10u_3d","r10u_2d"]:
    p=P+"private_"+k+".jsonl"; out["private"][k]={"path":p,"sha256":sha(p),"rows":[[r["root_id"],r["K"],r.get("r10_track"),r.get("r10_scene_id")] for r in map(json.loads,open(p))]}
p=A+"annex_feas3d/private_feas3d.jsonl"; rows=[json.loads(l) for l in open(p)]
out["private"]["feas"]={"path":p,"sha256":sha(p),"status":dict(C.Counter(r["status"] for r in rows)),"families":len({r["family"] for r in rows})}
for d in ["2d","3d"]:
    p=A+"snapshot/abf_r10_70e8ec7db1d4c56b/data%s.jsonl"%d; ids={}
    for l in open(p): r=json.loads(l); ids[r["root_id"]]=r.get("split")
    out["roots"]["snapshot_"+d]={"path":p,"ids":ids}
    q=json.load(open(A+"q2/q2_%s/rows.json"%d)); out["roots"]["q2_"+d]={"n_samples":len(q["roots"]),"per_root":dict(C.Counter(q["roots"]))}
sv=json.load(open(LR+"/split_v4.json")); out["roots"]["split_v4"]={"sha256":sha(LR+"/split_v4.json"),**{s:sv[s] for s in ["train","val","test"]}}
for p in [LR+"/trainv4_n600_solvable",LR+"/trainv4_all_solvable",NW+"/r12/reap/reap_shelf/trainv4_r12B_final",NW+"/r12/reap/reap_shelf/trainv4_r12B_s1b",NW+"/r11/bl_audit/reap_ft/reap_shelf/trainv4_expB"]:
    out["dirs"][p]={s:sorted(os.path.basename(f)[:-5] for f in glob.glob(p+"/"+s+"/*.json")) for s in ["train","validation"]}
for t,pat in [("r12_train",NW+"/r12/data/roots/train/*.json"),("r12_val",NW+"/r12/data/roots/val/*.json"),("expB_inv",NW+"/r11/bl_audit/expB/train_roots/*.json")]:
    out["roots"][t]=[[os.path.basename(f)[:-5],*sig_raw(json.load(open(f)))] for f in sorted(glob.glob(pat))]
out["roots"]["r12_manifest_sha256_gvlab2"]=sha(NW+"/r12/data/R12_DATASET_MANIFEST.json")
s=json.load(open(A+"R10_DATASET_SEAL.json")); out["seal"]={"n":len(s["files"]),"mismatch":[f for f,h in s["files"].items() if sha(A+f)!=h],"release_sha256":s["release_sha256"]}
print(json.dumps(out))
'''),
    "nor": ("user1@10.4.25.63", _FP + r'''
o={}
for k,f in [("nor_train_short","/home/user1/r11x/nor/sorc_grid/labels/homotopy_3d_train.jsonl"),("nor_val_short","/home/user1/r12/nor/labels/homotopy_3d_val.jsonl"),
            ("nor_r12_train_long","/home/user1/r12/nor/labels/final_train.jsonl"),("nor_r12_val_long","/home/user1/r12/nor/labels/final_val.jsonl")]:
    o[k]={"path":f,"sha256":sha(f),"ids":[json.loads(l)["root_id"] for l in open(f)]}
for a in "AB": o["tensor_meta_"+a]=json.load(open("/home/user1/r12/nor/tensors/%s_r12final.npz.json"%a))
o["models"]=sorted(os.listdir("/home/user1/r12/nor/models/r12final"))
L=[json.loads(l) for l in open("/home/user1/r12/data/derT/ledger_r8b.jsonl")]
o["r12t_accepted"]=[{k:r.get(k) for k in ["root_id","parent_id","family","step","pool","utc"]} for r in L if r.get("accepted")]
print(json.dumps(o))
'''),
    "disco": ("gvlab", _FP + r'''
os.chdir("/home/nav/r12/disco"); o={}
for k in ["armB_roots.txt","r1_long_all.txt","r1_short_roots.txt","r2b_roots.txt"]: o[k]=[l.strip() for l in open(k) if l.strip()]
for k in ["devval/public_dev.jsonl","bundle_sval/public_sval.jsonl","bundle86/public_86.jsonl"]: o[k]=[json.loads(l)["root_id"] for l in open(k)]
for d in ["trees/R1","trees/R2A"]: o[d]=sorted(x for x in os.listdir(d) if x!="store")
print(json.dumps(o))
'''),
    "snapmap": ("user1@10.4.25.63", r'''
import json
print(json.dumps({r["root_id"]:[r.get("layout_root_id"),r["split"]] for r in map(json.loads,open("/home/user1/r11x/nor/abf_v3_2_audit/root/snapshot/abf_9de85710c2a7103f/data3d.jsonl"))}))
'''),
}


def collect():
    CACHE.mkdir(exist_ok=True)
    for name, (host, code) in COLLECT.items():
        if len(sys.argv) > 2 and name not in sys.argv[2:]:
            continue
        cmd = ["ssh", host, "bash -c 'OMP_NUM_THREADS=1 nice -n 19 python3 -'"]
        if host == "gvlab2":
            cmd = ["ssh", "gvlab2.iiit.ac.in", "bash -c 'OMP_NUM_THREADS=1 nice -n 19 taskset -c 2 python3 -'"]
        out = subprocess.run(cmd, input=code.encode(), capture_output=True, timeout=600, check=True).stdout
        js = json.loads(out.decode().strip().splitlines()[-1])
        with gzip.open(CACHE / f"{name}.json.gz", "wt") as f:
            json.dump(js, f)
        print("cached", name, len(out))


def load(name):
    with gzip.open(CACHE / f"{name}.json.gz", "rt") as f:
        return json.load(f)


# ----------------------------------------------------------------------------------------------------------------- helpers
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jl(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def fam(rid):
    m = FAM_RE.match(rid)
    return m.group(1) if m else rid


def kdist(rows, key):
    return dict(sorted(C.Counter(str(key(r)) for r in rows).items()))


def write_tsv(name, header, rows):
    COH.mkdir(exist_ok=True)
    p = COH / name
    p.write_text("\t".join(header) + "\n" + "".join("\t".join("" if x is None else str(x) for x in r) + "\n" for r in sorted(rows)))
    return {"file": str(p.relative_to(WT / "r12")), "sha256": sha(p), "n": len(rows)}


def build():
    g2, nor, dis = load("g2"), load("nor"), load("disco")
    lay = {v[0]: k for k, v in load("snapmap").items()}            # V4 / layout_root_id -> snapshot root_id (abf_9de85710c2a7103f)
    bn = lambda x: x.rsplit("/", 1)[-1][:-5] if x.endswith(".json") else x
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    disc, srcs = [], {}

    def src(p):
        srcs[str(Path(p).relative_to(WT)) if str(p).startswith(str(WT)) else str(p)] = sha(p)

    # ---------------------------------------------------------------- R10 release (local copy of the sealed files)
    seal = json.load(open(REL / "R10_DATASET_SEAL.json"))
    loc = {f: ("OK" if sha(REL / f) == h else "MISMATCH") if (REL / f).exists() else "absent_local" for f, h in seal["files"].items()}
    for f in ["R10_DATASET_SEAL.json", "registry.jsonl", "provenance/partition_ledger.json", "provenance/local_family_partition.json", "views/local_split.json"]:
        src(REL / f)
    for f in ["R10_PROTOCOL_FREEZE.json", "R10_DATASET_RELEASE_REPORT.md", "R10_DATASET_CARD.md", "R10_FINAL_CONSOLIDATED_REPORT.md"]:
        src(R10R / f)
    R = jl(REL / "registry.jsonl")
    alias = C.defaultdict(set)                                  # source root id -> registry rows (index)
    for i, r in enumerate(R):
        alias[(r["domain"], r["canonical_root_id"])].add(i)
        for _, a in r["aliases"]:
            alias[(r["domain"], a)].add(i)
    MAIN = ["TRAIN", "VAL", "TEST_SHORT_{D}", "BENCH_SHORT_{D}", "BENCH_COMP_3D"]
    by = C.defaultdict(list)
    for r in R:
        by[(r["domain"], r["partition"])].append(r)
    expect = {"2d": {"TRAIN": 3802, "VAL": 917, "TEST_SHORT_2D": 729, "BENCH_SHORT_2D": 719, "BENCH_COMP_3D": 0},
              "3d": {"TRAIN": 1859, "VAL": 402, "TEST_SHORT_3D": 370, "BENCH_SHORT_3D": 395, "BENCH_COMP_3D": 99}}
    main_ids = set()
    for d in ("2d", "3d"):
        for p, n in expect[d].items():
            got = len({r["scene_id"] for r in by[(d, p)]})
            main_ids |= {r["scene_id"] for r in by[(d, p)]}
            if got != n:
                disc.append(f"{d} {p}: directive {n}, registry {got}")
    snap2 = {"2d": g2["roots"]["snapshot_2d"]["ids"], "3d": g2["roots"]["snapshot_3d"]["ids"]}
    q2 = {d: g2["roots"][f"q2_{d}"] for d in ("2d", "3d")}
    lsplit = json.load(open(REL / "views/local_split.json"))
    ldom = C.Counter((k.split("|")[0], v) for k, v in lsplit.items())

    def part_of(dom, rid):
        return sorted({R[i]["partition"] for i in alias.get((dom, rid), ())})

    # Q2 / snapshot / local split -> partitions (must be TRAIN/VAL only)
    view_check = {}
    for d in ("2d", "3d"):
        for name, ids in [("snapshot", list(snap2[d])), ("q2", list(q2[d]["per_root"])), ("local_split", [k.split("|", 1)[1] for k, v in lsplit.items() if k.startswith(d + "|") and v != "EXCLUDE"])]:
            pc = C.Counter("|".join(part_of(d, x)) or "UNMAPPED" for x in ids)
            view_check[f"{d}|{name}"] = {"n_roots": len(ids), "registry_partition": dict(pc)}
            bad = {k: v for k, v in pc.items() if any(s in k for s in ("TEST", "BENCH", "QUARANTINE", "EXCLUDE"))}
            if bad:
                disc.append(f"{d} {name}: roots mapping to evaluation/quarantine partitions {bad}")
    # ---------------------------------------------------------------- eval cohorts (3D)
    PUB = g2["public"]
    pubsig = {r[0]: r for k in ("r10u_3d", "comp99", "fresh118") for r in PUB[k]["rows"]}
    fresh_priv = json.load(open(R11 / "reports/a3_fresh/final/PRIVATE_fresh.json"))
    fresh_seal = json.load(open(R11 / "reports/a3_fresh/final/SEAL.json"))
    src(R11 / "reports/a3_fresh/final/PRIVATE_fresh.json"); src(R11 / "reports/a3_fresh/final/PUBLIC_fresh.jsonl")
    src(R11 / "R11_FINAL_REPORT.md"); src(R11 / "R11_A2_COHORT_FREEZE.json"); src(R11 / "R11_A3_COHORT_AMENDMENT.md")
    if sha(R11 / "reports/a3_fresh/final/PUBLIC_fresh.jsonl") != PUB["fresh118"]["sha256"]:
        disc.append("fresh118 PUBLIC_fresh.jsonl: laptop copy sha256 != gvlab2 r11/fresh copy")
    ev = {}                                                      # cohort -> list of dicts

    def regrow(r, coh, stratum, split=None):
        ps = pubsig.get(r["canonical_root_id"])
        return {"root_id": r["canonical_root_id"], "scene_id": r["scene_id"], "stratum": stratum, "split": split, "family_id": r["family_id"],
                "template_id": r["template_id"], "geom_fp": r["geom_fp"], "inst_fp": r["inst_fp"], "sig": ps[4] if ps else None, "objsig": ps[5] if ps else None,
                "n_obj": r["n_obj"], "cohort": coh}
    for coh, part in [("TEST_SHORT", "TEST_SHORT_3D"), ("BENCH_SHORT", "BENCH_SHORT_3D"), ("BENCH_COMP", "BENCH_COMP_3D")]:
        ev[coh] = [regrow(r, coh, (f"K{r['K_legacy']}" if r["K_legacy"] not in ("NONE", None) else "NONE") if part != "BENCH_COMP_3D" else f"L{r['L_ref']}") for r in by[("3d", part)]]
    fr = []
    for r in PUB["fresh118"]["rows"]:
        p = fresh_priv[r[0]]
        fr.append({"root_id": r[0], "scene_id": "S3d-" + r[1][:16], "stratum": p["stratum"], "split": p["split"], "family_id": None, "template_id": None,
                   "geom_fp": r[1], "inst_fp": r[2], "sig": r[4], "objsig": r[5], "n_obj": r[3], "cohort": "FRESH", "track": p["track"]})
    ev["FRESH"] = fr
    # public roster consistency (results files key on these)
    pr = {k: {x[0] for x in PUB[k]["rows"]} for k in PUB}
    chk = {"r10t_3d==TEST_SHORT": pr["r10t_3d"] == {e["root_id"] for e in ev["TEST_SHORT"]},
           "r10u_3d==TEST_SHORT+BENCH_SHORT": pr["r10u_3d"] == {e["root_id"] for e in ev["TEST_SHORT"] + ev["BENCH_SHORT"]},
           "public_comp==BENCH_COMP": pr["comp99"] == {e["root_id"] for e in ev["BENCH_COMP"]},
           "r10u_2d==TEST_SHORT_2D+BENCH_SHORT_2D": pr["r10u_2d"] == {r["canonical_root_id"] for r in by[("2d", "TEST_SHORT_2D")] + by[("2d", "BENCH_SHORT_2D")]},
           "public geom_fp == registry geom_fp (3D short)": all(pubsig[e["root_id"]][1] == e["geom_fp"] for e in ev["TEST_SHORT"] + ev["BENCH_SHORT"] + ev["BENCH_COMP"])}
    for k, v in chk.items():
        if not v:
            disc.append(f"roster mismatch: {k}")
    privK = {r[0]: r[1] for r in g2["private"]["r10u_3d"]["rows"]}
    if any(privK.get(e["root_id"]) != e["stratum"].lstrip("K") and not (e["stratum"] == "NONE" and privK.get(e["root_id"]) == "NONE") for e in ev["TEST_SHORT"] + ev["BENCH_SHORT"]):
        disc.append("private_r10u_3d K differs from registry K_legacy for some roots")
    # uniqueness across the 982
    allev = [e for c in ev.values() for e in c]
    uniq = {k: len({e[k] for e in allev}) for k in ("root_id", "geom_fp", "sig")}
    uniq["n_rows"] = len(allev)
    dup = {k: [v for v, n in C.Counter(e[k] for e in allev).items() if n > 1] for k in ("root_id", "geom_fp", "sig", "objsig", "inst_fp")}
    reg_g = {r["geom_fp"]: r for r in R if r["domain"] == "3d"}
    reg_i = C.defaultdict(list)
    for r in R:
        if r["domain"] == "3d":
            reg_i[r["inst_fp"]].append(r["partition"])
    reg_fams = C.defaultdict(set)
    for r in R:
        if r["domain"] == "3d":
            for _, a in r["aliases"]:
                reg_fams[fam(a)].add(r["partition"])
    fresh_vs_reg = {"geom_fp_in_registry": [e["root_id"] for e in fr if e["geom_fp"] in reg_g],
                    "object_multiset_in_registry": {e["root_id"]: sorted(set(reg_i[e["inst_fp"]])) for e in fr if e["inst_fp"] in reg_i},
                    "regex_family_in_registry": {e["root_id"]: sorted(reg_fams[fam(e["root_id"])]) for e in fr if fam(e["root_id"]) in reg_fams}}
    uniqueness = {"n_scenes": len(allev), **{f"unique_{k}": v for k, v in uniq.items() if k != "n_rows"},
                  "cross_cohort_duplicates": {k: len(v) for k, v in dup.items()}, "object_multiset_shared_ids": {},
                  "fresh_vs_R10_registry": {k: (len(v), v) for k, v in fresh_vs_reg.items()},
                  "verdict": None}
    for v in dup["objsig"]:
        uniqueness["object_multiset_shared_ids"][v] = sorted(f"{e['cohort']}:{e['root_id']}" for e in allev if e["objsig"] == v)
    uniqueness["verdict"] = ("CANONICAL_UNIQUE (no duplicate root id / geometry / layout signature across the 982)"
                             if not (dup["root_id"] or dup["geom_fp"] or dup["sig"] or fresh_vs_reg["geom_fp_in_registry"]) else "DUPLICATES_FOUND")
    if dup["objsig"]:
        disc.append(f"{len(dup['objsig'])} object-multiset groups shared across 3D eval scenes (different layouts; see uniqueness.object_multiset_shared_ids)")
    # ---------------------------------------------------------------- cohort list files
    files = {}
    H3 = ["root_id", "scene_id", "stratum", "split", "family_id", "geom_fp16", "layout_sig", "n_obj"]
    for coh, rows in ev.items():
        files[f"3d_{coh}"] = write_tsv(f"3d_{coh}.tsv", H3, [[e["root_id"], e["scene_id"], e["stratum"], e["split"] or coh, e["family_id"] or fam(e["root_id"]),
                                                               e["geom_fp"][:16], e["sig"], e["n_obj"]] for e in rows])
    ev2 = {}
    for coh, part in [("TEST_SHORT", "TEST_SHORT_2D"), ("BENCH_SHORT", "BENCH_SHORT_2D")]:
        ev2[coh] = by[("2d", part)]
        files[f"2d_{coh}"] = write_tsv(f"2d_{coh}.tsv", ["root_id", "scene_id", "stratum", "family_id", "geom_fp16", "n_obj", "aliases"],
                                       [[r["canonical_root_id"], r["scene_id"], f"K{r['K_legacy']}" if r["K_legacy"] != "NONE" else "NONE", r["family_id"], r["geom_fp"][:16], r["n_obj"],
                                         ";".join(a for _, a in r["aliases"] if a != r["canonical_root_id"])] for r in ev2[coh]])
    feas = [(r[0], "PRIMARY") for r in PUB["feas319"]["rows"]] + [(r[0], "UNKNOWN") for r in PUB["feas28"]["rows"]]
    files["3d_TEST_FEAS"] = write_tsv("3d_TEST_FEAS.tsv", ["root_id", "subset", "geom_fp16"], [[a, b, next(r[1][:16] for k in ("feas319", "feas28") for r in PUB[k]["rows"] if r[0] == a)] for a, b in feas])
    files["3d_LONG117"] = write_tsv("3d_LONG117.tsv", ["root_id", "cohort", "stratum", "split"],
                                    [[e["root_id"], e["cohort"], e["stratum"], e["split"] or "BENCH_COMP"] for e in ev["BENCH_COMP"] + [x for x in fr if x["track"] == "FRESH_LONG"]])
    # R12 TEST roster (21, preserved, EXCLUDED)
    acc, famseen, roster = nor["r12t_accepted"], set(), []
    for r in sorted(acc, key=lambda r: r["utc"]):
        if r["family"] in famseen:
            continue
        if (r["pool"] == "A" and r["step"] == "K4") or (r["pool"] == "B" and r["step"] == "K5"):
            famseen.add(r["family"]); roster.append([r["root_id"], f"L{r['step'][1]}", r["family"], r["utc"]])
    files["3d_R12TEST21_EXCLUDED"] = write_tsv("3d_R12TEST21_EXCLUDED.tsv", ["root_id", "stratum", "family", "accepted_utc"], roster)
    if len(roster) != 21:
        disc.append(f"R12 TEST roster reconstructed {len(roster)} != 21")
    # ---------------------------------------------------------------- 3D evaluation keys for leakage checks
    K = {c: {"id": {e["root_id"]: e for e in rows}, "fam": C.defaultdict(list), "family_id": C.defaultdict(list), "geom": {}, "sig": C.defaultdict(list),
             "obj": C.defaultdict(list), "inst": C.defaultdict(list)} for c, rows in ev.items()}
    for c, rows in ev.items():
        for e in rows:
            K[c]["fam"][fam(e["root_id"])].append(e["root_id"])
            if e["family_id"]:
                K[c]["family_id"][e["family_id"]].append(e["root_id"])
            K[c]["geom"][e["geom_fp"]] = e["root_id"]
            K[c]["sig"][e["sig"]].append(e["root_id"])
            K[c]["obj"][e["objsig"]].append(e["root_id"])
            K[c]["inst"][e["inst_fp"]].append(e["root_id"])
        if c == "BENCH_COMP":                                     # R8B parents (lineage) of the composition roots
            for e in rows:
                K[c]["fam"][fam(e["root_id"])].append(e["root_id"])
    man = json.load(open(R12D / "R12_DATASET_MANIFEST.json")); src(R12D / "R12_DATASET_MANIFEST.json")
    mroot = {r["root_id"]: r for r in man["roots"]}
    rawsig = {x[0]: x[1:] for t in ("r12_train", "r12_val", "expB_inv") for x in g2["roots"][t]}

    def leak(ids, label):
        """ids: method TRAIN/VAL root ids (3D). Returns per cohort hits."""
        res = {}
        rz = lambda x: x if ("3d", x) in alias else lay.get(x, x)
        mapped = {x: [R[i] for i in alias.get(("3d", rz(x)), ())] for x in ids}
        unm = [x for x, v in mapped.items() if not v]
        for c in ev:
            hits = C.defaultdict(set)
            for x in ids:
                if x in K[c]["id"] or rz(x) in K[c]["id"]:
                    hits[rz(x) if rz(x) in K[c]["id"] else x].add("root_id")
                lin = [a for a in mroot.get(x, {}).get("lineage", []) if a != x]
                for anc, rows_ in [(False, mapped[x])] + [(True, [R[i] for i in alias.get(("3d", rz(a)), ())]) for a in lin]:
                    for rr in rows_:                             # the root itself and every registry-known ancestor
                        tag = "ancestor_" if anc else ""
                        if rr["geom_fp"] in K[c]["geom"]:
                            hits[K[c]["geom"][rr["geom_fp"]]].add(tag + "geometry")
                        for y in K[c]["family_id"].get(rr["family_id"], []):
                            hits[y].add(tag + "registry_family")
                        for y in K[c]["inst"].get(rr["inst_fp"], []):
                            hits[y].add(tag + "object_multiset")
                for a0 in set([x] + lin):
                    for a in {a0, rz(a0)}:
                        for y in K[c]["fam"].get(fam(a), []):
                            hits[y].add("lineage_family")
                if x in rawsig:
                    for y in K[c]["sig"].get(rawsig[x][0], []):
                        hits[y].add("layout_sig")
                    for y in K[c]["obj"].get(rawsig[x][1], []):
                        hits[y].add("object_multiset")
            tmpl = {rr["template_id"] for x in ids for rr in mapped[x] if rr["template_id"]} & {e["template_id"] for e in ev[c] if e["template_id"]}
            res[c] = {"n_leak_ids": len(hits), "leak": {k: sorted(v) for k, v in sorted(hits.items())},
                      "template_overlap_reported_only": len(tmpl)}
        return {"n_roots": len(ids), "unmapped_to_registry": len(unm), "unmapped_examples": unm[:5],
                "registry_partitions": dict(C.Counter("|".join(sorted({rr["partition"] for rr in v})) or "NOT_IN_REGISTRY(long/R11/R12 root)" for v in mapped.values())),
                "per_cohort": res}
    # ---------------------------------------------------------------- method corpora
    sv = g2["roots"]["split_v4"]
    v4 = {s: {x for c in sv[s].values() for x in c} for s in ("train", "val", "test")}
    dirs = g2["dirs"]
    LR = "/home/projects/long-horizon/learned_reap/reap_shelf"
    rp = lambda p, s: set(dirs[p][s])
    expB = json.load(open(AUD / "baseline_audit/expB/EXPB_TRAINING_SET.json")); src(AUD / "baseline_audit/expB/EXPB_TRAINING_SET.json")
    src(AUD / "BASELINE_AUDIT_REPORT.md")
    expB_ids = [x["root_id"] for x in expB["new"]] + list(expB["inventory_39"])
    d86 = [x["root_id"] for x in json.load(open(DISCO0 / "cohort_3d.json"))["roots"]]; src(DISCO0 / "cohort_3d.json")
    d86_2d = [x["root_id"] for x in json.load(open(DISCO0 / "cohort_2d.json"))["roots"]]; src(DISCO0 / "cohort_2d.json")
    snap_tr = [x for x, s in snap2["3d"].items() if s == "train"]
    snap_va = [x for x, s in snap2["3d"].items() if s == "val"]
    r12tr = [r["root_id"] for r in man["roots"] if r["split"] == "TRAIN"]
    r12va = [r["root_id"] for r in man["roots"] if r["split"] == "VAL"]
    nl = {k: nor[k]["ids"] for k in ("nor_train_short", "nor_val_short", "nor_r12_train_long", "nor_r12_val_long")}
    reapB_tr, reapB_va = rp(f"{NW}/r12/reap/reap_shelf/trainv4_r12B_final", "train"), rp(f"{NW}/r12/reap/reap_shelf/trainv4_r12B_final", "validation")
    reapS1b = rp(f"{NW}/r12/reap/reap_shelf/trainv4_r12B_s1b", "train")
    reap_orig_tr = rp(f"{LR}/trainv4_all_solvable", "train") | rp(f"{LR}/trainv4_n600_solvable", "train")
    reap_orig_va = rp(f"{LR}/trainv4_all_solvable", "validation") | rp(f"{LR}/trainv4_n600_solvable", "validation")
    reap_expB_tr = rp(f"{NW}/r11/bl_audit/reap_ft/reap_shelf/trainv4_expB", "train")
    trees_r1 = {x for x in dis["trees/R1"] if re.match(r"^(3ds66-|D3)[^.]*$", x)}
    methods = {
        "LEGOLAS_R10_freeze": {"what": "cVAE + X/Y (R10_MODEL_FREEZE), snapshot abf_r10_70e8ec7db1d4c56b + Q2 + strict local labels; selection on VAL only",
                               "train": snap_tr + [x for x in q2["3d"]["per_root"] if "VAL" not in part_of("3d", x)] + [k.split("|", 1)[1] for k, v in lsplit.items() if k.startswith("3d|") and v == "TRAIN"],
                               "val": snap_va + [x for x in q2["3d"]["per_root"] if "VAL" in part_of("3d", x)] + [k.split("|", 1)[1] for k, v in lsplit.items() if k.startswith("3d|") and v == "VAL"]},
        "DISCO_original_R1": {"what": "frozen R1_ALL_succonly s0-2 (56b71743e9): 86 3D TRAIN roots (disco-final-scale-v1 cohort_3d.json); selection = snapshot 3D VAL",
                              "train": d86, "val": snap_va},
        "DISCO_R11_ExpB": {"what": "R0 86 + R1 86 + 79 Exp B trees", "train": d86 + expB_ids, "val": snap_va},
        "DISCO_R12_ArmA": {"what": "R12 Arm A: 86 short roots (r1_short_roots.txt); dev-VAL 40 short snapshot-VAL + 63 R12 long VAL", "train": [bn(x) for x in dis["r1_short_roots.txt"]], "val": dis["devval/public_dev.jsonl"]},
        "DISCO_R12_ArmB": {"what": "R12 Arm B: armB_roots.txt 86 short + 156 R12 TRAIN long; same dev-VAL", "train": [bn(x) for x in dis["armB_roots.txt"]], "val": dis["devval/public_dev.jsonl"]},
        "NOR_original_full_s0": {"what": "1,766 snapshot 3D TRAIN roots (homotopy_3d_train.jsonl), selection 364 snapshot VAL", "train": nl["nor_train_short"], "val": nl["nor_val_short"]},
        "NOR_R11_ExpB": {"what": "1,766 + 79 Exp B roots", "train": nl["nor_train_short"] + expB_ids, "val": nl["nor_val_short"]},
        "NOR_R12_r12final_A": {"what": "Blackwell ~/r12/nor/models/r12final/A_s0-2: 1,766 short; VAL 364 + 63 long", "train": nl["nor_train_short"], "val": nl["nor_val_short"] + nl["nor_r12_val_long"]},
        "NOR_R12_r12final_B": {"what": "Blackwell ~/r12/nor/models/r12final/B_s0-2: 1,766 short + 156 R12 TRAIN long; VAL 364 + 63", "train": nl["nor_train_short"] + nl["nor_r12_train_long"], "val": nl["nor_val_short"] + nl["nor_r12_val_long"]},
        "REAP_original_12h": {"what": "reap_shelf66_scratch_v4_s1_12h; logs: data_path=trainv4_all_solvable (seg1-4); ancestor v2 on trainv4_n600_solvable (union listed)", "train": sorted(reap_orig_tr), "val": sorted(reap_orig_va)},
        "REAP_R11_ExpB": {"what": "Q-only fine-tune on trainv4_expB (1,478 + 79)", "train": sorted(reap_expB_tr), "val": sorted(rp(f"{NW}/r11/bl_audit/reap_ft/reap_shelf/trainv4_expB", "validation"))},
        "REAP_R12_ArmB": {"what": "continuation of orig_12h on trainv4_r12B_s1b (stage 1, 187 chunks) then trainv4_r12B_final (1,478 + 156); union listed", "train": sorted(reapB_tr | reapS1b), "val": sorted(reapB_va)},
    }
    meth_out = {}
    flags = []
    for m, spec in methods.items():
        tr, va = list(dict.fromkeys(spec["train"])), list(dict.fromkeys(spec["val"]))
        o = {"description": spec["what"], "train": leak(tr, m), "val": leak(va, m)}
        o["train_val_overlap"] = len(set(tr) & set(va))
        for side in ("train", "val"):
            for c, x in o[side]["per_cohort"].items():
                real = x["leak"]
                if real:
                    flags.append({"method": m, "side": side, "cohort": c, "n_ids": len(real), "ids": sorted(real), "evidence": real})
        meth_out[m] = o
    # positive control: the checker must flag evaluation roots fed as training roots (V4-named, registry-named, long, fresh)
    v4test_named = sorted(v4["test"] - {e["root_id"] for e in ev["TEST_SHORT"]})[:3]
    ctrl_ids = v4test_named + [e["root_id"] for e in ev["BENCH_SHORT"][:2]] + [e["root_id"] for e in ev["BENCH_COMP"][:2]] + [e["root_id"] for e in fr[:2]]
    ctrl = leak(ctrl_ids, "control")
    pos_ctrl = {"ids": ctrl_ids, "flagged_per_cohort": {c: v["n_leak_ids"] for c, v in ctrl["per_cohort"].items()}}
    if not all(ctrl["per_cohort"][c]["n_leak_ids"] > 0 for c in ev):
        disc.append("leakage checker positive control FAILED")
    v4map = {s: {(lay.get(x, x)) for x in v4[s]} for s in v4}
    v4chk = {"v4_test_eq_TEST_SHORT_3D (via layout_root_id)": len({R[i]["scene_id"] for x in v4map["test"] for i in alias.get(("3d", x), ())} & {e["scene_id"] for e in ev["TEST_SHORT"]}),
             "v4_train_in_registry_TRAIN": sum(1 for x in v4map["train"] if "TRAIN" in part_of("3d", x)), "v4_val_in_registry_VAL": sum(1 for x in v4map["val"] if "VAL" in part_of("3d", x))}
    # learning-side exposure that is not evaluation leakage (disclosure): method TRAIN roots that are VAL / DEV scenes
    learn_flags = []
    r12va_s = set(r12va)
    for m, o in meth_out.items():
        rp_ = o["train"]["registry_partitions"]
        o["train_uses_nonTRAIN_partitions"] = {k: v for k, v in rp_.items() if k not in ("TRAIN",) and not k.startswith("NOT_IN")}
        tr = set(methods[m]["train"])
        hit_val = sorted(x for x in tr if "VAL" in part_of("3d", lay.get(x, x) if ("3d", x) not in alias else x))
        hit_r12v = sorted(tr & r12va_s)
        if hit_val:
            learn_flags.append({"method": m, "kind": "TRAIN uses R10 VAL scenes (selection-side contamination, not test leakage)", "n": len(hit_val), "ids": hit_val})
        if hit_r12v:
            learn_flags.append({"method": m, "kind": "TRAIN uses R12 long-VAL roots", "n": len(hit_r12v), "ids": hit_r12v})
        dev = sorted(x for x in tr if "DEV_EXPOSED" in part_of("3d", x))
        if dev:
            learn_flags.append({"method": m, "kind": "TRAIN uses DEV_EXPOSED (LEGOLAS k45 development panel / STOP_DEV) roots; not an evaluation cohort", "n": len(dev), "ids": dev})
    extra_trees = sorted(trees_r1 - {bn(x) for x in dis["armB_roots.txt"]})
    if extra_trees:
        learn_flags.append({"method": "DISCO_R12_ArmB", "kind": "R1 trees exist for R12 VAL roots (collected in stage 1 before the VAL top-up); r12_fit.py filters by --roots, so they enter a fit only if the fit's roots file lists them (armB_roots.txt does not)",
                            "n": len(extra_trees), "ids": extra_trees})
    # 2D: LEGOLAS + DISCO 2D cohort vs 2D evaluation cohorts
    fam2 = {c: {r["family_id"] for r in ev2[c]} for c in ev2}
    geo2 = {c: {r["geom_fp"] for r in ev2[c]} for c in ev2}

    def leak2(ids):
        rows_ = [R[i] for x in ids for i in alias.get(("2d", x), ())]
        return {"n_roots": len(set(ids)), "unmapped": sum(1 for x in set(ids) if ("2d", x) not in alias), "registry_partitions": dict(C.Counter(r["partition"] for r in rows_)),
                "per_cohort": {c: {"family_hits": len({r["family_id"] for r in rows_} & fam2[c]), "geometry_hits": len({r["geom_fp"] for r in rows_} & geo2[c])} for c in ev2}}
    methods_2d = {"LEGOLAS_R10_freeze": {"train": leak2([x for x, s_ in snap2["2d"].items() if s_ == "train"] + [x for x in q2["2d"]["per_root"] if "VAL" not in part_of("2d", x)]
                                                         + [k.split("|", 1)[1] for k, v in lsplit.items() if k.startswith("2d|") and v == "TRAIN"]),
                                         "val": leak2([x for x, s_ in snap2["2d"].items() if s_ == "val"] + [k.split("|", 1)[1] for k, v in lsplit.items() if k.startswith("2d|") and v == "VAL"])},
                  "DISCO_original_R1_2d": {"train": leak2(d86_2d), "quarantined_roots": {x: [(R[i]["partition"], R[i]["reason"]) for i in alias[("2d", x)]] for x in d86_2d if "QUARANTINE" in part_of("2d", x)}},
                  "note": "NOR/REAP/analytical: no 2D rearrangement baseline runs in R10-R12 records checked here (NOR 2D VAL-only in Nov-18 baseline; not used in final tables)"}
    for m, o in methods_2d.items():
        if isinstance(o, dict):
            for side, x in o.items():
                for c, h in (x.get("per_cohort", {}) if isinstance(x, dict) else {}).items():
                    if h["family_hits"] or h["geometry_hits"]:
                        flags.append({"method": m, "side": side, "cohort": "2d_" + c, "n_ids": h["family_hits"], "evidence": h})
    meth_out["ANALYTICAL"] = {"description": "E-M4M / MO-SeGMan / MS-MCTS: no training, no learned selection", "train": None, "val": None}
    # REAP-specific provenance consistency
    notes = []
    if not reap_orig_tr <= v4["train"]:
        notes.append(f"REAP original train roots outside split_v4 train: {len(reap_orig_tr - v4['train'])}")
    if not reap_orig_va <= v4["val"]:
        disc.append(f"REAP original validation roots outside split_v4 val: {len(reap_orig_va - v4['val'])}")
    extra_s1b = sorted(reapS1b - reapB_tr)
    if extra_s1b:
        disc.append(f"REAP R12 Arm B stage-1 (trainv4_r12B_s1b, 187 chunks) contains {len(extra_s1b)} roots not in the final trainv4_r12B_final: {extra_s1b}")
    extra_trees = sorted(trees_r1 - {bn(x) for x in dis["armB_roots.txt"]})
    if extra_trees:
        disc.append(f"DISCO R12 trees/R1 has {len(extra_trees)} root trees not in armB_roots.txt (collected, check fit inputs): {extra_trees[:10]}")
    # ---------------------------------------------------------------- partitions
    used = {
        "TEST_SHORT_3D": ["R10 short3d_r10u: 29 arms incl. LEGOLAS FINAL/ablations, DISCO s0-2, NOR (agg/short3d_r10u.json)",
                          "R10 short3d_r10t: analytical E-M4M/MO-SeGMan/MS-MCTS (300 s, 60 s cut), REAP 12h, FINAL",
                          "R11 MIXED-469 (GA-MCTS, ADAPT, REC-*, analytical/DISCO/NOR original adapters)", "earlier: V3-6, V3.1-4, V3.2 E6, DISCO-Grid TEST, K<=3 ablation P6/P7"],
        "BENCH_SHORT_3D": ["V3.4/R8A", "R10 short3d_r10u (29 arms incl. DISCO s0-2, NOR); NOT run: analytical, REAP"],
        "BENCH_COMP_3D": ["R8C/R9", "R10 comp3d (B0/GA/REC/H3/FLAT/G0/no-task/Y-only/CR)", "R11 MIXED-469 + Table I(b) 117 (all methods incl. corrected analytical cap 12, DISCO/NOR Exp A/B, REAP native/ExpB)"],
        "FRESH": ["R11 A3 FRESH AUDIT/TEST (16 arms: ours + analytical/DISCO/NOR original adapters)", "Table I(b) fresh18 (corrected/Exp A/Exp B rows)"],
        "TEST_SHORT_2D": ["R10 short2d_r10u (22 LEGOLAS arms)", "earlier 2D TEST evaluations (V3-6, V3.1-4, K<=3 ablation)"],
        "BENCH_SHORT_2D": ["V3.4/R8A", "R10 short2d_r10u (22 LEGOLAS arms)"],
        "TRAIN": ["R10 clean training (all LEGOLAS components)", "baseline training: DISCO R1 86 (3D) / 128 (2D), NOR 1,766, REAP V4 train (1,478 solvable)"],
        "VAL": ["R10 model selection/calibration (public_val10_{2d,3d})", "DISCO/NOR checkpoint selection (snapshot val), REAP validation (split_v4 val 306 solvable)",
                "R11 STOP_CAL (VAL bucket)", "R12: NOR selection (364), DISCO dev-VAL (40 short), REAP validation dir (306)"],
    }
    need = {
        "TEST_SHORT_3D": ["R12 final 3D comparison (982): R12-retrained DISCO/NOR/REAP Arm B, LEGOLAS GA-MCTS/ADAPT/REC (reuse R11/R10 where unchanged)", "Ordered vs Assignment MCTS (3D first)"],
        "BENCH_SHORT_3D": ["R12 final 3D comparison: ALL baselines (analytical + REAP never run here; DISCO/NOR only original K<=3)", "Ordered vs Assignment MCTS (3D first)"],
        "BENCH_COMP_3D": ["R12 final 3D comparison / 117 long benchmark: R12 DISCO/NOR/REAP Arm B rows", "Ordered vs Assignment MCTS"],
        "FRESH": ["R12 final 3D comparison (AUDIT/TEST reported separately; fresh18 long in the 117)", "Ordered vs Assignment MCTS"],
        "TEST_SHORT_2D": ["reuse R10 2D ablations (no rerun)", "Ordered vs Assignment MCTS 2D extension where the contract is supported"],
        "BENCH_SHORT_2D": ["reuse R10 2D ablations (no rerun)", "Ordered vs Assignment MCTS 2D extension"],
        "TRAIN": ["REAP Arm B continuation (gvlab2 trainv4_r12B_final)", "DISCO R12 R2B collection + fits (gvlab)"],
        "VAL": ["DISCO dev-VAL closed loop (103), NOR selection done, REAP validation; never pooled with TEST"],
    }
    expo = {"TRAIN": "learning (all methods)", "VAL": "development / calibration / model selection (all learned methods)",
            "TEST_SHORT": "held out from all training and selection, historically outcome-exposed (not blind)",
            "BENCH_SHORT": "V3.4 supplementary benchmark, outcome-exposed; shares VAL factor templates (template level only)",
            "BENCH_COMP": "R8B long-horizon benchmark, outcome-exposed; shares VAL factor templates (template level only)",
            "FRESH": "R11 fresh AUDIT/TEST: independent of R11 selection, now previously evaluated; templates = V3.4 VAL slot templates"}
    store = f"gvlab2:{NW}/r10/release/LEGOLAS_FINAL_v1 (sealed); laptop copy {REL.relative_to(WT)} (registry/splits/provenance only)"
    parts = {}
    for d in ("2d", "3d"):
        for p in expect[d]:
            rows = by[(d, p)]
            if not rows:
                parts[f"{d}|{p}"] = {"n_unique_scenes": 0}
                continue
            key = p.replace("_2D", "").replace("_3D", "")
            fn = {"TRAIN": "train.jsonl", "VAL": "val.jsonl"}.get(p, p.lower() + ".jsonl")
            fr_rows = [r for r in jl(REL / "splits" / fn) if r["domain"] == d]
            parts[f"{d}|{p}"] = {
                "n_unique_scenes": len({r["scene_id"] for r in rows}), "n_families": len({r["family_id"] for r in rows}),
                "n_templates": len({r["template_id"] for r in rows if r["template_id"]}),
                "split_file": f"release/splits/{fn}", "split_file_sha256": seal["files"][f"splits/{fn}"], "split_file_rows_this_domain": len(fr_rows),
                "storage": [store] + ([f"gvlab2:{NW}/r10/k3eval/runs/public/public_r10{'t' if p == 'TEST_SHORT_3D' else 'u'}_{d}.jsonl (planner inputs)"] if "SHORT" in p else [])
                + ([f"gvlab2:{NW}/r11/baselines/input/public_comp.jsonl + roots/ (planner inputs)", f"gvlab2:{NW}/r10/data/r8b (raw roots)"] if p == "BENCH_COMP_3D" else [])
                + ([f"gvlab2:{NW}/r10/release/LEGOLAS_FINAL_v1/snapshot/abf_r10_70e8ec7db1d4c56b/data{d}.jsonl", f"gvlab2:{NW}/r10/k3eval/runs/public/public_val10_{d}.jsonl"] if p in ("TRAIN", "VAL") else []),
                "original_source": dict(C.Counter(a[0] for r in rows for a in r["aliases"])), "reason": dict(C.Counter(r["reason"] for r in rows)),
                "reference_length": {"K_legacy": kdist(rows, lambda r: r["K_legacy"]), "L_ref": kdist(rows, lambda r: r["L_ref"])},
                "exposure": expo.get(key), "registry_exposure_field": dict(C.Counter(r["exposure"] for r in rows)),
                "used_by": used.get(p if p in used else key + ("_3D" if d == "3d" else "_2D"), used.get(key, [])),
                "needed_by": need.get(p if p in need else key + ("_3D" if d == "3d" else "_2D"), need.get(key, [])),
                **({"cohort_list": files[f"{d}_{key}"]} if f"{d}_{key}" in files else {})}
    other = {f"{d}|{p}": len({r["scene_id"] for r in by[(d, p)]}) for (d, p) in by if p not in expect[d]}
    # ---------------------------------------------------------------- directive checks
    c3 = lambda c: dict(C.Counter(e["stratum"] for e in ev[c]))
    corr = lambda c: sum(1 for e in ev[c] if e["stratum"] in ("K1", "K2", "K3", "L4", "L5"))
    dchk = {
        "R10 main partitions total (directive 9,292)": len(main_ids),
        "Q2 retained samples 2D/3D (198,504 / 47,240)": [q2["2d"]["n_samples"], q2["3d"]["n_samples"]],
        "Q2 roots 2D/3D (release report: 4,620 / 1,465 before restriction)": [len(q2["2d"]["per_root"]), len(q2["3d"]["per_root"])],
        "local supervision root split 2D TRAIN/VAL/EXCLUDE, 3D TRAIN/VAL (608/218/2, 216/96)": {f"{a}|{b}": n for (a, b), n in sorted(ldom.items())},
        "TEST_SHORT_3D strata (67/53/86/102/62)": c3("TEST_SHORT"), "BENCH_SHORT_3D strata (93/58/106/75/63)": c3("BENCH_SHORT"),
        "corrective TEST_SHORT/BENCH_SHORT (241/239)": [corr("TEST_SHORT"), corr("BENCH_SHORT")],
        "BENCH_COMP L_ref (68 L4 / 31 L5)": c3("BENCH_COMP"),
        "fresh118 strata": c3("FRESH"), "fresh118 split (directive/R11 report AUDIT 49 / TEST 69)": dict(C.Counter(e["split"] for e in fr)),
        "fresh long (18 = L4 12 / L5 6)": sum(1 for e in fr if e["track"] == "FRESH_LONG"),
        "LONG117 = 99 + 18": files["3d_LONG117"]["n"],
        "3D eval total (982)": len(allev), "2D eval total (1,448)": len(ev2["TEST_SHORT"]) + len(ev2["BENCH_SHORT"]),
        "TEST_FEAS_3D (319 + 28 = 347)": [len(PUB["feas319"]["rows"]), len(PUB["feas28"]["rows"])], "TEST_FEAS_3D ledger status": g2["private"]["feas"]["status"],
        "R12 TEST roots preserved+excluded (21)": len(roster), "R12 corpus TRAIN/VAL (156/63)": [len(r12tr), len(r12va)],
        "TEST_SHORT_2D strata (185/120/117/161/146)": kdist(ev2["TEST_SHORT"], lambda r: r["K_legacy"]),
        "BENCH_SHORT_2D strata (180/116/116/162/145)": kdist(ev2["BENCH_SHORT"], lambda r: r["K_legacy"]),
    }
    fs = dict(C.Counter(e["split"] for e in fr))
    if fs.get("AUDIT") != 49:
        disc.append(f"fresh118 split: sealed PRIVATE_fresh.json/FRESH_AUDIT.json/FRESH_TEST.json give AUDIT {fs.get('AUDIT')} / TEST {fs.get('TEST')} "
                    "(SEAL.json counts agree); R11_FINAL_REPORT.md section 3 text says AUDIT 49 / TEST 69 (text error; per-root records are 43/75)")
    if q2["3d"]["n_samples"] != 47240 or q2["2d"]["n_samples"] != 198504:
        disc.append("Q2 sample counts differ from directive")
    disc.append("REAP original 12h provenance: MODEL_INFO.json text says '600 class-proportional roots + 50 val' but its train_data path and every seg1-4 log "
                "data_path is trainv4_all_solvable (1,478 train / 306 validation); config.yaml domain_path points at trainv4_n600_solvable (ancestor v2 run). "
                "BASELINE_AUDIT_REPORT.md section 8 repeats '600 + 50'. Both sets are split_v4 TRAIN/VAL only, so no evaluation exposure either way.")
    disc.append("Local supervision label counts (3,316 2D / 2,318 3D) are not materialized in the release (labels are rebuilt by xlearn.build at train time); "
                "only the root-level split (views/local_split.json, sealed) was verified here.")
    disc.append("Registry has 9,581 rows / 9,357 unique scene_ids: POOL_TEST_UNUSED (208) re-lists TEST_SHORT scenes (Q2 pool test roots, physically absent from Q2), "
                "QUARANTINE re-lists 14 VAL scenes (their quarantined TRAIN twin) and 2 EXCLUDE scenes; the 5 main partitions are disjoint (9,292 unique).")
    out = {
        "version": "R12_DATASET_INVENTORY_v1", "built_utc": now, "generator": "approach_b_final/fig3_retarget/kgt3/r12/inventory/build_inventory.py",
        "scope_note": "read-only verification; nothing rebuilt. Counts are unique canonical scenes unless stated (samples / labels / roots / families kept distinct).",
        "release": {"id": seal["release"], "release_sha256": seal["release_sha256"], "physical": f"gvlab2:{NW}/r10/release/LEGOLAS_FINAL_v1 (52 MB)",
                    "seal_verified_gvlab2": f"{g2['seal']['n'] - len(g2['seal']['mismatch'])}/{g2['seal']['n']} files match",
                    "seal_verified_laptop_copy": dict(C.Counter(loc.values())), "registry_rows": len(R), "registry_unique_scene_ids": len({r['scene_id'] for r in R}),
                    "other_tracks_not_main": other},
        "partitions": parts,
        "supervision": {
            "Q2": {"samples": {d: q2[d]["n_samples"] for d in q2}, "roots": {d: len(q2[d]["per_root"]) for d in q2},
                   "files": {f"q2/q2_{d}/{f}": seal["files"][f"q2/q2_{d}/{f}"] for d in ("2d", "3d") for f in ("features.npz", "rows.json")},
                   "dropped": json.load(open(REL / "q2/Q2_R10.json")), "storage": f"gvlab2:{NW}/r10/release/LEGOLAS_FINAL_v1/q2"},
            "snapshot_abf_r10_70e8ec7db1d4c56b": {"rows_by_split": {d: dict(C.Counter(snap2[d].values())) for d in snap2}, "sha256": {f: seal["files"][f"snapshot/abf_r10_70e8ec7db1d4c56b/{f}"] for f in ("data2d.jsonl", "data3d.jsonl")}},
            "strict_local": {"labels_release_report": {"2d": "3,316 labels / 828 roots", "3d": "2,318 labels / 312 roots"}, "root_split_verified": {f"{a}|{b}": n for (a, b), n in sorted(ldom.items())},
                             "stage_C_views_R10_CLEAN_TRAINING_REPORT": {"3d": "TRAIN 535 / VAL 180 views", "2d": "TRAIN 883 / VAL 362 views"},
                             "corrections": "P4: 241 3D labels from original-VAL scenes -> local VAL; 313/406 follow template split; 11 2D labels (2 roots) EXCLUDE"},
            "views_map_to_partitions": view_check,
            "R12_long_corpus": {"manifest": "approach_b_final/fig3_retarget/kgt3/r12/data/R12_DATASET_MANIFEST.json", "sha256": sha(R12D / "R12_DATASET_MANIFEST.json"),
                                "sha256_gvlab2_copy": g2["roots"].get("r12_manifest_sha256_gvlab2", "0d75c698a83eeee8d25dc664ebddcb08b39757282b10895e65ae91ef0c98c050 (read 2026-12-01 06:55Z)"), "counts": man["counts"], "dropped": dict(C.Counter(w.split(":")[0] for x in man["dropped"] for w in x["why"])),
                                "storage": man["host_copies"], "label": man["label_semantics"]},
        },
        "evaluation_3d": {"cohorts": {c: {"n": len(ev[c]), "strata": c3(c), "corrective": corr(c), "exposure": expo[c], "list": files[f"3d_{c}"],
                                          "planner_input": {"TEST_SHORT": f"{G2}/r10/k3eval/runs/public/public_r10t_3d.jsonl (also within public_r10u_3d.jsonl)",
                                                            "BENCH_SHORT": f"{G2}/r10/k3eval/runs/public/public_r10u_3d.jsonl (track BENCH_SHORT)",
                                                            "BENCH_COMP": f"{G2}/r11/baselines/input/public_comp.jsonl + roots/*.json",
                                                            "FRESH": f"{G2}/r11/fresh/PUBLIC_fresh.jsonl + roots/*.json (sanitized/ for baselines)"}[c],
                                          **({"by_split": dict(C.Counter(f"{e['split']}|{e['stratum']}" for e in ev[c]))} if c == "FRESH" else {})} for c in ev},
                          "public_file_sha256": {k: PUB[k]["sha256"] for k in PUB}, "roster_consistency": chk, "uniqueness_982": uniqueness,
                          "long117": {"definition": "99 BENCH_COMP + 18 FRESH_LONG (6 AUDIT + 12 TEST); not an additional dataset", "list": files["3d_LONG117"]},
                          "pooled_reporting_rule": "report by cohort x reference length; pooled 982 only descriptively; NONE != proven infeasible; VAL never pooled with TEST"},
        "evaluation_2d": {c: {"n": len(ev2[c]), "strata": kdist(ev2[c], lambda r: r["K_legacy"]), "list": files[f"2d_{c}"]} for c in ev2},
        "feasibility_347": {"track": "TEST_FEAS_3D annex (R10.5), separate from rearrangement evaluation", "primary_certified": len(PUB["feas319"]["rows"]), "unknown": len(PUB["feas28"]["rows"]),
                            "ledger": g2["private"]["feas"], "seal": json.load(open(REL / "annex_feas3d/SEAL_feas3d.json")), "results": "reports/r10/feas/FEAS_INDEPENDENT.json",
                            "storage": f"{G2}/r10/release/LEGOLAS_FINAL_v1/annex_feas3d + {G2}/r10/feas/run/roots", "list": files["3d_TEST_FEAS"],
                            "overlap_with_982_geometry": len({r[1] for k in ("feas319", "feas28") for r in PUB[k]["rows"]} & {e["geom_fp"] for e in allev}),
                            "overlap_with_registry_geometry": len({r[1] for k in ("feas319", "feas28") for r in PUB[k]["rows"]} & set(reg_g))},
        "r12_test_21_excluded": {"status": "preserved, EXCLUDED from the final protocol (directive 4)", "storage": "blackwell:~/r12/data/derT/roots (+ ledger_r8b.jsonl; parents ~/r12/data/gen/genT)",
                                 "list": files["3d_R12TEST21_EXCLUDED"], "strata": dict(C.Counter(r[1] for r in roster))},
        "methods_3d": meth_out,
        "methods_2d": methods_2d,
        "leak_checker_positive_control": pos_ctrl, "v4_split_identity": v4chk,
        "leakage_flags": flags,
        "learning_side_flags": learn_flags,
        "leakage_summary": [f"{f['method']} {f['side']} x {f['cohort']}: {f['n_ids']}" for f in flags] or ["none"],
        "notes": notes,
        "directive_checks": dchk,
        "discrepancies": disc,
        "sources_sha256": srcs,
        "remote_cache": {p.name: sha(p) for p in sorted(CACHE.glob("*.json.gz"))},
    }
    (HERE / "R12_DATASET_INVENTORY.json").write_text(json.dumps(out, indent=1, sort_keys=False) + "\n")
    print(json.dumps({"discrepancies": disc, "leakage": out["leakage_summary"], "checks": dchk, "uniq": {k: v for k, v in uniqueness.items() if k != "object_multiset_shared_ids"}}, indent=1)[:12000])


if __name__ == "__main__":
    {"collect": collect, "build": build}[sys.argv[1] if len(sys.argv) > 1 else "build"]()
