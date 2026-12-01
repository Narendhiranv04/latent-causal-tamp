#!/usr/bin/env python3
"""R12 REAP-original eval inputs for cohorts R10 never prepared (BENCH_SHORT 395, fresh short 100).
Reuses r10/reap/prep.py::write_problem unchanged (label-free PDDL + sidecar) and its public-row consistency check; chunks are
seeded-shuffled (Random(0)) like prep.py, CHUNK roots each (one gvlab2 queue job per chunk, 1 worker).
    reap_prep_r12.py PUBLIC.jsonl RAW_PATHS.json IDS.txt OUTDIR/SET CHUNK"""
import importlib.util, json, random, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("p10", "/home/projects/long-horizon/naren_workspace/r10/reap/prep.py")
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
pubf, rawf, idsf, out, CH = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4]), int(sys.argv[5])
ids = [l.split()[0] for l in open(idsf) if l.strip()]
pub = {json.loads(l)["root_id"]: json.loads(l) for l in open(pubf)}
raw = json.load(open(rawf))
assert not out.exists(), "exists"
allp = out.parent / (out.name + "_all"); allp.mkdir(parents=True)
bad = 0
for rid in ids:
    rec = json.loads(Path(raw[rid]).read_text()); assert rec["ids"]["root_id"] == rid
    side = P.write_problem(rec, allp); inp = pub[rid]["inputs"]
    cellidx = {o["id"]: o["cell"][0] * 6 + o["cell"][1] for o in side["objects"]}
    ok = (inp["ids"][inp["tid"]] == "t0" and set(inp["ids"]) == set(cellidx) and [cellidx[i] for i in inp["ids"]] == [int(x) for x in inp["cells0"]]
          and int(inp["goal_cell"]) == side["goal_cell"][0] * 6 + side["goal_cell"][1])
    bad += not ok
st = sorted(ids); random.Random(0).shuffle(st)
for k in range(0, len(st), CH):
    cd = out / f"chunk_{k // CH:02d}"; cd.mkdir(parents=True)
    for s in st[k:k + CH]:
        for ext in (".pddl", ".json"): (allp / f"{s}{ext}").rename(cd / f"{s}{ext}")
allp.rmdir()
print(json.dumps(dict(n=len(ids), public_inconsistent=bad, chunks=(len(st) + CH - 1) // CH)))
