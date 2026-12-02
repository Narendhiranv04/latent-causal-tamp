#!/usr/bin/env python3
"""R13: collect verified labels for R13 job keys (E1 / E2 / E2b / E3) from every verification ledger copy (exact key; censored rows skipped;
first non-censored row wins; conflicting duplicate outcomes are counted and reported).
    python collect_labels.py OUT.json JOBS1.json[,JOBS2...] LEDGER_DIR [LEDGER_DIR ...]"""
import glob, json, sys
from pathlib import Path


def succ(r):
    return int((r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1)


out, jobs, dirs = sys.argv[1], sys.argv[2].split(","), sys.argv[3:]
want = {Path(j).stem: {x["key"] for x in json.load(open(j))} for j in jobs}
allk = set().union(*want.values())
got, conflict = {}, 0
for d in dirs:
    for f in sorted(glob.glob(str(Path(d) / "*.jsonl"))):
        for l in open(f):
            try:
                r = json.loads(l)
            except Exception:
                continue
            k = r.get("key")
            if k not in allk or r.get("censored"):
                continue
            if k in got:
                conflict += got[k]["y"] != succ(r)
                continue
            got[k] = {"y": succ(r), "ledger": Path(f).name, "x": (r.get("X") or {}).get("x"), "yy": (r.get("Y") or {}).get("y")}
Path(out).write_text(json.dumps(got))
print(json.dumps({n: [len(s), sum(k in got for k in s)] for n, s in want.items()}), "conflicting_duplicates", conflict)
