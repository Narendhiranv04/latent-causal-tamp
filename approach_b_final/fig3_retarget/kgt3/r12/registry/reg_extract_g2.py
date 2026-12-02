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
# ---- R12 rows (planning on gvlab / Blackwell / gvlab2, verification on any parity-checked host; relayed to gvlab2) ----
import re
I = f"{W}/r12/ie"; LED = {}
# R11 ledgers first (exact-key reuse by the sweeps: same plan, scene and R11_EXT_12 contract), then every R12 host ledger
for f in [f"{W}/r11/baselines/phys_b.jsonl", f"{W}/r11/baselines/phys_fresh.jsonl"] + glob.glob(f"{W}/r11/bl_audit/**/phys_*.jsonl", recursive=True):
    for l in open(f):
        try: r = json.loads(l)
        except ValueError: continue
        if not r.get("censored"): LED.setdefault(r["key"], {**r, "host": "gvlab2(R11 ledger)"})
for f in glob.glob(f"{I}/verify/phys_*.jsonl"):
    vh = "gvlab2" if f.endswith("phys_r12.jsonl") else None
    for l in open(f):
        try: r = json.loads(l)
        except ValueError: continue
        if not r.get("censored"): LED.setdefault(r["key"], {**r, "host": r.get("host") or vh or "?"})
HN = {"cstar": "gvlab2", "Server": "blackwell", "gvlab": "gvlab"}
def r12emit(rid, arm, ckpt, seed, dec, key, m, plan_host, wall=None, cpu=None, extra=None):
    if dec != "REPAIR" or key is None: o, vh = ("noop" if dec == "NOOP" else "no_repair"), None
    else:
        r = LED.get(key); vh = HN.get((r or {}).get("host"), (r or {}).get("host"))
        o = "unverified" if r is None else ("success" if ok(r) else ("fail_X" if (r.get("X") or {}).get("x") != 1 else "fail_Y" if (r.get("Y") or {}).get("y") != 1 else "fail_replay"))
    out.write(json.dumps(dict(src="R12", arm=arm, ckpt=ckpt, seed=seed, dom="3d", root_id=rid, outcome=o, decision=dec, m=m, wall_s=wall, cpu_s=cpu,
                              plan_host=plan_host, verify_host=vh, **(extra or {}))) + "\n")
def bkey(rid, moves, bounds=None):
    order = [[mv["object_id"], [int(mv["destination_cell"]) // 6, int(mv["destination_cell"]) % 6]] for mv in moves]
    b = bounds or [len(order)]
    return f"R11B|{rid}|{json.dumps(order)}" if b == [len(order)] else f"R12P|{rid}|{json.dumps(order)}|{json.dumps(b)}"
def stats_of(f):
    s = f.replace("predictions", "stats"); D = {}
    if os.path.exists(s):
        for l in open(s):
            try: r = json.loads(l); D[r["root_id"]] = r
            except (ValueError, KeyError): pass  # partial line (file still being written/relayed)
    return D
for f in glob.glob(f"{I}/analytical/out_*/*/part_*/*_paper_s0_b300/predictions_3d.jsonl"):
    m = f.split("/")[-2].split("_")[0]; part = f.split("/")[-3]; coh = f.split("/out_")[1].split("/")[0]
    ph = "gvlab2" if (coh == "bs395" and m == "em4m" and part in ("part_0", "part_1")) else "gvlab"
    S = stats_of(f)
    for l in open(f):
        try: r = json.loads(l)
        except ValueError: continue
        st = S.get(r["root_id"], {})
        r12emit(r["root_id"], m, "cap12_corrected", 0, r["decision"], bkey(r["root_id"], r.get("moves") or []), len(r.get("moves") or []), ph,
                cpu=(st.get("phys") or {}).get("cpu_s"), extra=dict(termination=r.get("termination") or st.get("termination")))
for f in glob.glob(f"{I}/nor_out/*/*/predictions*.jsonl"):
    md = f.split("/")[-2]; S = stats_of(f)
    for l in open(f):
        try: r = json.loads(l)
        except ValueError: continue
        st = S.get(r["root_id"], {})
        r12emit(r["root_id"], "nor_r12final_" + md[0], "r12final/" + md, int(md[-1]), r["decision"], bkey(r["root_id"], r.get("moves") or []),
                len(r.get("moves") or []), "gvlab", cpu=(st.get("phys") or {}).get("cpu_s"), extra=dict(termination=r.get("termination")))
for f in glob.glob(f"{I}/reap/pred/reap_orig12h_*.jsonl"):
    for l in open(f):
        try: r = json.loads(l)
        except ValueError: continue
        r12emit(r["root_id"], "reap", "orig_12h", 0, r["decision"], bkey(r["root_id"], r.get("moves") or []), len(r.get("moves") or []), "blackwell",
                cpu=r.get("cpu_s"), extra=dict(abstain_reason=r.get("abstain_reason")))
for f in glob.glob(f"{I}/pred_extra/*/*.jsonl"):
    name = f.split("/")[-2]
    for l in open(f):
        try: r = json.loads(l)
        except ValueError: continue
        r12emit(r["root_id"], r.get("method", name), r.get("ckpt", "R10_freeze"), r.get("seed", 0), r["decision"],
                bkey(r["root_id"], r.get("moves") or [], r.get("bounds")), len(r.get("moves") or []), r.get("host", "blackwell"), wall=r.get("wall_s"),
                cpu=r.get("cpu_s"), extra={k: r[k] for k in ("t_incumbent_s", "plan_wall_s", "cohort", "planner_calls", "physical_calls", "termination") if k in r})
for f in glob.glob(f"{I}/pred_extra/legolas_bs395_*/selection_*.json.txt"):
    for s in json.load(open(f)):  # every anytime checkpoint of the shared trace (t1..t300, final); registry/tables pick the point
        r12emit(s["root_id"], "LEGOLAS:" + s["arm"], "R10_freeze", 0, s["decision"], s.get("job"), s.get("m"), "blackwell", extra=dict(point=s["point"], sel_status=s["status"]))
# ---- per-root planning wall / CPU / planning-time physics calls ("TIMING" rows, joined by build_registry.py) ----
import csv as _csv
JH = {}
for jf, hn in [(f"{I}/planning_jobs_gvlab.jsonl", "gvlab"), (f"{I}/planning_jobs_laptop.jsonl", "laptop"), (f"{I}/planning_jobs_user1_10_4_25_63.jsonl", "blackwell"), (f"{W}/r12/gq/jobs.jsonl", "gvlab2")]:
    if os.path.exists(jf):
        for l in open(jf):
            try: j = json.loads(l)
            except ValueError: continue
            if j.get("rc") == 0: JH[j["job"]] = hn
TAG = {"ts370": "1ts", "bs395": "2bs", "fr100": "3fr", "l117": "1l117"}
def job_host(name, default="?"): return JH.get(name, default)
def trow(fam, rid, wall, cpu, mp, phq, detail, host):
    out.write(json.dumps(dict(src="TIMING", fam=fam, root_id=rid, arm=fam, dom="3d", outcome=None, wall_s=wall, cpu_s=cpu, mp_calls=mp, phys_queries=phq,
                              calls_detail=detail, plan_host=host)) + "\n")
def an_stats(glob_pat, fam_fmt, host):
    # MP calls = online motion-planning executions during planning (relocation transitions + free-gripper connector plans);
    # physics queries = every physics/feasibility backend query during planning (phys.physical_calls: transitions, terminal X/Y checks, grasp tries)
    for f in glob.glob(glob_pat, recursive=True):
        m = os.path.basename(os.path.dirname(f)).split("_")[0]; part = f.split("/")[-3]
        coh = f.split("/out_")[1].split("/")[0] if "/out_" in f else None
        h = host if coh is None else job_host(f"2_ie_{TAG.get(coh, '?')}_an_{m}_p{int(part.split('_')[1]):02d}.sh", job_host(f"2_ie_an_{coh}_{m}_p{int(part.split('_')[1]):02d}.sh", "?"))
        for l in open(f):
            try: r = json.loads(l)
            except ValueError: continue
            ph = r.get("phys") or {}
            mp = (ph.get("transition_calls") or 0) + (ph.get("connector_calls") or 0) if ph else None
            trow(fam_fmt.format(m=m), r["root_id"], ph.get("wall_s"), ph.get("cpu_s"), mp, ph.get("physical_calls"),
                 {k: ph.get(k) for k in ("transition_calls", "terminal_queries", "connector_calls", "grasp_attempts", "ref_plan_calls")}, h)
an_stats(f"{W}/r11/bl_audit/rerun/part_*/*_b300/stats_3d.jsonl", "an_cap12:{m}", "gvlab2")
an_stats(f"{I}/analytical/out_*/*/part_*/*_b300/stats_3d.jsonl", "an_cap12:{m}", None)
for f in glob.glob(f"{I}/nor_out/*/*/stats*.jsonl"):
    md = f.split("/")[-2]; coh = f.split("/")[-3]; pt = os.path.basename(f)[len("stats_"):-len(".jsonl")]
    h = "?"
    if "of" in pt:
        i = int(pt.split("of")[0]); pf = {"l117": "1_ie_1l117", "ts370": "2_ie_1ts", "bs395": "2_ie_2bs", "fr100": "2_ie_3fr"}.get(coh, "?")
        h = job_host(f"{pf}_nor_{coh}_{md}_p{i:02d}.sh")
    for l in open(f):
        try: r = json.loads(l)
        except ValueError: continue
        ph = r.get("phys") or {}
        mp = (ph.get("transition_calls") if ph.get("transition_calls") is not None else (r.get("n_executed") or 0)) + (ph.get("connector_calls") or 0)
        trow("nor_r12final:" + md, r["root_id"], ph.get("wall_s"), ph.get("cpu_s"), mp, ph.get("physical_calls"),
             {"terminal_queries": ph.get("terminal_queries"), "n_executed": r.get("n_executed"), "net_calls": r.get("net_calls")}, h)
def reap_csv(pat, fam, host):
    for f in glob.glob(pat, recursive=True):
        for r in _csv.DictReader(open(f)):
            rid = r["problem"][:-5] if r["problem"].endswith(".pddl") else r["problem"]
            trow(fam, rid, float(r["wall_time"]) if r.get("wall_time") else None, None, int(r["mp_calls"]) if r.get("mp_calls") else None,
                 int(r["total_filter_calls"]) if r.get("total_filter_calls") else None,
                 {"mp_calls": r.get("mp_calls"), "total_filter_calls": r.get("total_filter_calls"), "expanded": r.get("expanded")}, host)
reap_csv(f"{W}/r10/reap/out/test/chunk_*.csv", "reap_orig", "gvlab2")
for d in ("comp99", "fresh", "fresh2"): reap_csv(f"{W}/r11/reap/out/{d}/chunk_*.csv", "reap_orig", "gvlab2")
reap_csv(f"{I}/reap/out_orig12h/**/*__*.csv", "reap_orig", "blackwell")
reap_csv(f"{I}/reap/out_armB/**/*__*.csv", "reap_armB_c03500", "blackwell")
out.close()
