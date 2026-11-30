#!/usr/bin/env bash
# Arm B problem set = trainv4_all_solvable (K<=3 train 1,478 + val 306, unchanged) + every R12 TRAIN root listed in the frozen manifest
# (split == TRAIN only; VAL / sealed TEST never), as label-free PDDL via r10/reap/prep.py write_problem.   bash build_armB.sh O MANIFEST ROOTDIR NAME
set -euo pipefail
O=$1; MAN=$2; RD=$3; NAME=$4; D=$O/reap_shelf/$NAME
[ -f $D/DONE ] && { echo "exists: $D"; exit 0; }
rsync -a $O/reap_shelf/trainv4_all_solvable/ $D/ && rm -f $D/DONE
python3 - "$MAN" "$RD" "$D" <<'PY'
import importlib.util, json, sys, hashlib
from pathlib import Path
man, rd, d = json.load(open(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3])
sp = importlib.util.spec_from_file_location("p10", "/home/projects/long-horizon/naren_workspace/r10/reap/prep.py"); P = importlib.util.module_from_spec(sp); sp.loader.exec_module(P)
rows = man["roots"] if isinstance(man, dict) and "roots" in man else man
tr = [r for r in rows if str(r.get("split", "")).upper() == "TRAIN"]
used = []
for r in tr:
    f = rd / f"{r['id'] if 'id' in r else r['root_id']}.json"
    rec = json.loads(f.read_text()); rec.setdefault("geometry", {"rows": 6, "cols": 6})
    assert not (d / "train" / f"{rec['ids']['root_id']}.pddl").exists(), "id collision with K<=3 train"
    P.write_problem(rec, d / "train"); used.append({"root_id": rec["ids"]["root_id"], "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "K": r.get("K_child") or r.get("K")})
(d / "R12_ARMB_ROOTS.json").write_text(json.dumps({"manifest": sys.argv[1], "manifest_sha256": hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest(), "n": len(used), "roots": used}, indent=1))
print("added", len(used))
PY
touch $D/DONE; ls $D/train/*.pddl | wc -l
