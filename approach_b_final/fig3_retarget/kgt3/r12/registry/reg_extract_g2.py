#!/usr/bin/env python3
"""Runs on gvlab2 (read-only, light). Emits per-root records of existing results that live only on gvlab2:
  (a) R10 verification results (k3eval/runs/verification/r10u + r10t results_<ARM>_3d.jsonl / _2d.jsonl): one line per root per arm;
  (b) R11 baseline-audit 117 arms (logic copied from baseline_audit/agg_audit.py: selection + phys_*.jsonl, X=Y=REPLAY=1 success).
Output: gzip jsonl to argv[1]."""
import collections, glob, gzip, json, os, sys
W = "/home/projects/long-horizon/naren_workspace"
def jl(p):
    try: return [json.loads(l) for l in open(p)]
    except FileNotFoundError: return []
out = gzip.open(sys.argv[1], "wt")
for d in ("r10u", "r10t"):
    for f in sorted(glob.glob(f"{W}/r10/k3eval/runs/verification/{d}/results_*_[23]d.jsonl")):
        arm = os.path.basename(f)[8:-9]; dom = f[-8:-6]
        for r in jl(f):
            out.write(json.dumps(dict(src=f"R10/{d}", arm=arm, dom=dom, root_id=r["root_id"], K=r.get("K"), outcome=r.get("outcome"),
                                      decision=r.get("decision"), m=len(r.get("seq") or []), wall_s=r.get("latency_s"))) + "\n")
PH = {}
for f in [f"{W}/r11/baselines/phys_b.jsonl", f"{W}/r11/baselines/phys_fresh.jsonl"] + glob.glob(f"{W}/r11/bl_audit/**/phys_*.jsonl", recursive=True):
    for r in jl(f):
        if not r.get("censored"): PH.setdefault(r["key"], r)
ok = lambda r: (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1
def emit(sel, src):
    for s in sel:
        if s["status"] == "NO_REPAIR": o = "no_repair"
        else:
            r = PH.get(s["job"])
            o = "unverified" if r is None else ("success" if ok(r) else ("fail_X" if (r.get("X") or {}).get("x") != 1 else "fail_Y" if (r.get("Y") or {}).get("y") != 1 else "fail_replay"))
        out.write(json.dumps(dict(src=src, arm=s["method"], dom="3d", root_id=s["root_id"], outcome=o, decision=s.get("decision", s["status"]),
                                  m=s.get("m", 0))) + "\n")
emit(json.load(open(f"{W}/r11/baselines/jobs_b2_selection.json")) + json.load(open(f"{W}/r11/baselines/jobs_fresh_selection.json")), "R11/orig")
for f in glob.glob(f"{W}/r11/bl_audit/rerun/jobs_rerun_selection.json") + [f"{W}/r11/bl_audit/expA/jobs_expA_selection.json", f"{W}/r11/bl_audit/reap/jobs_reap_selection.json"] + sorted(glob.glob(f"{W}/r11/bl_audit/expB/jobs_*_selection.json")):
    if os.path.exists(f): emit(json.load(open(f)), "R11audit/" + f.split("/bl_audit/")[1].split("/")[0])
out.close()
