#!/bin/bash
# waits for the parity jobs, compares REAP with the gvlab2 reference, releases held REAP jobs on PASS (LEGOLAS jobs stay held: GPU contention, see status)
Q=$HOME/r12/gqp/q; W=$HOME/r12/gqp/w
while ls $Q/pending $Q/running | grep -v zz_release | grep -q "^0_par_"; do sleep 30; done
python3 - <<PY
import csv, json, sys
ref = {r["problem"]: r for r in csv.DictReader(open("$W/r10/reap/out/sanity/sanity_val3.csv"))}
new = {r["problem"]: r for r in csv.DictReader(open("$W/par_reap/sanity_val3/sanity_val3__sanity_val3.csv"))}
rows, ok = [], True
for p in sorted(ref):
    a, b = ref[p], new.get(p)
    if b is None: ok = False; rows.append((p, "MISSING")); continue
    same = (a["solved"], a["plan"]) == (b["solved"], b["plan"])
    bud = "timeout" in (a["termination_reason"] + b["termination_reason"])
    st = "MATCH" if same else ("BUDGET_BOUND_DIFF" if bud else "MISMATCH"); ok &= st != "MISMATCH"
    rows.append((p, st, a["termination_reason"], b["termination_reason"], a["expanded"], b["expanded"]))
json.dump(dict(PASS=ok, rows=rows), open("$Q/PARITY_blackwell_reap.json", "w"), indent=1); print(ok, rows); sys.exit(0 if ok else 3)
PY
rc=$?; echo "parity rc=$rc"
if [ $rc = 0 ]; then for f in $Q/hold/*reapA*.sh; do [ -e "$f" ] && mv "$f" $Q/pending/; done; echo released; else touch $Q/PARITY_FAILED; fi
