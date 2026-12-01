#!/usr/bin/env bash
# R12 REAP Arm B checkpoint selection on eligible VAL only (non-benchmark; Blackwell queue ~/r12/gqp/q).
# Sets: val61 = R12 frozen-manifest VAL long roots minus family 3ds66-lap3-w0151-s013 (Arm B stage-1 training-exposed, 2 roots);
#       val306 = the existing K<=3 REAP VAL set (reap_shelf/trainv4_r12B_final/validation, unchanged). Chunks of 8 roots, 1 worker per job.
# Candidates (pre-registered before any VAL outcome): r12_ckpt c02000 c02500 c03000 c03500 + final (c03707).
# Rule (pre-registered): max solved on val61; tie -> max solved on val306; tie -> later checkpoint (native REAP rule = final weights).
# Eval harness = run_eval_r12.sh unchanged (tl 300 s, budget 16384, FILTER_TIMEOUT_S 180, CPU GNN).   bash sel_build.sh MANIFEST
set -euo pipefail
O=$HOME/r12/reap; S=$O/sel; MAN=$1; RUN=$O/outputs/model/confined_s0_01-12_06-49-40_992427
mkdir -p $S/models $S/jobs
for c in c02000 c02500 c03000 c03500; do [ -d $S/models/$c ] || cp -a $RUN/r12_ckpt/$c $S/models/$c; done
[ -d $S/models/c03707 ] || { mkdir -p $S/models/c03707; cp $O/models/r12_reapB_s0_bw/{config.yaml,*.pt} $S/models/c03707/; rm -f $S/models/c03707/r12_resume*.pt; }
for m in $S/models/*; do sed -i "s#^domain_path:.*#domain_path: $O/reap_shelf/trainv4_r12B_final/domain.pddl#" $m/config.yaml; done
[ -f $S/data/DONE ] || python3 - "$MAN" $HOME/r12/data/roots/val $O/reap_shelf/trainv4_r12B_final $S/data <<'PY'
import importlib.util, json, random, sys, shutil, hashlib
from pathlib import Path
man, rd, tr, d = json.load(open(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
sp = importlib.util.spec_from_file_location("p10", str(d.parent / "prep.py")); P = importlib.util.module_from_spec(sp); sp.loader.exec_module(P)
EXCL = "3ds66-lap3-w0151-s013"
val = [r for r in man["roots"] if r["split"] == "VAL"]; assert len(val) == 63
keep = [r for r in val if r["family"] != EXCL]; assert len(keep) == 61
def chunks(ids, src, s):
    st = sorted(ids); random.Random(0).shuffle(st)
    for k in range(0, len(st), 8):
        c = d / s / f"chunk_{k // 8:02d}"; c.mkdir(parents=True)
        for i in st[k:k + 8]: src(i, c)
        shutil.copy(tr / "domain.pddl", c / "domain.pddl"); shutil.copy(tr / "domain.pddl", d / s / "domain.pddl")
    return len(st)
def w61(i, c):
    rec = json.loads((rd / f"{i}.json").read_text()); rec.setdefault("geometry", {"rows": 6, "cols": 6}); P.write_problem(rec, c)
def w306(i, c):
    for ext in ("pddl", "json"): shutil.copy(tr / "validation" / f"{i}.{ext}", c)
n61 = chunks([r["root_id"] for r in keep], w61, "val61")
n306 = chunks([p.stem for p in (tr / "validation").glob("*.pddl")], w306, "val306")
shutil.copy(tr / "domain.pddl", d / "domain.pddl")
(d / "SEL_SETS.json").write_text(json.dumps({"val61": n61, "val306": n306, "excluded_family": EXCL,
    "manifest_sha256": hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()}, indent=1))
(d / "DONE").touch(); print("val61", n61, "val306", n306)
PY
n=0
for m in c03707 c03500 c03000 c02500 c02000; do for set in val61 val306; do for ch in $(ls -d $S/data/$set/chunk_* | xargs -n1 basename); do
  J=$S/jobs/reapsel_${m}_${set}_$ch.sh
  cat > $J <<EOF
#!/bin/bash
# R12 REAP Arm B VAL selection: $m on $set $ch (non-benchmark)
echo "start \$(date -u +%FT%TZ) cpu=\$GQ_CPU"
bash $S/run_eval_r12.sh $O $S/data/$set $ch $S/models/$m reapB_$m \$GQ_CPU 1 $S/out/$m/$set
n=\$(ls $S/out/$m/$set/$ch/${ch}__$ch.csv 2>/dev/null | wc -l); echo "end \$(date -u +%FT%TZ) csv=\$n"; [ \$n = 1 ]
EOF
  GQ=$HOME/r12/gqp/q bash $HOME/r12/gqp/q/submit.sh $J 2 reap sel_${m}_${set}_$ch > /dev/null; n=$((n+1))
done; done; done
echo "submitted $n jobs"
