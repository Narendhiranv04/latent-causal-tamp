#!/usr/bin/env python3
"""R12 incremental physical verification sweep (gvlab2 queue job 2_ie_0verify_sweep.sh, re-submits itself while R12 planning jobs remain).
Rule = r11/baseline_audit/bjobs_audit.py unchanged: every REPAIR -> one X_CHUNKED R11_EXT_12 job, bounds [L], key
R11B|root|ordered moves, exact-key dedup; keys already verified in ANY earlier ledger (R11 baselines, R11 audit, R12) are reused (§15:
same plan, scene and verification contract).  Before building jobs the sha256 of every prediction file read is appended to SEALS.jsonl
(planners never read verification output).  REAP CSVs are converted first with r12/reap/conv_r12.py (unchanged, --allow-missing).
Then runs phys_ext.py work (1 worker, pinned to $GQ_CPU) on the new keys.  Outputs in r12/ie/verify/."""
import glob, hashlib, json, os, subprocess, sys, time
W = "/home/projects/long-horizon/naren_workspace"; I = f"{W}/r12/ie"; V = f"{I}/verify"; Q = f"{W}/r12/gq"
os.makedirs(V, exist_ok=True)
P = {}
for l in open(f"{W}/r10/k3eval/runs/public/private_r10u_3d.jsonl"):
    r = json.loads(l); P[r["root_id"]] = r["path"]
for l in open(f"{W}/r10/comp/PRIVATE_bench_comp_3d.jsonl"):
    r = json.loads(l); P[r["root_id"]] = r["path"]
P.update({r: v["path"] for r, v in json.load(open(f"{W}/r11/fresh/PRIVATE_fresh_g2.json")).items()})
# REAP conversion (CSV -> prediction lines); roster = the cohort public file
ROSTER = {"bs395": f"{I}/analytical/public_bs395.jsonl", "fresh100": f"{I}/public_fresh100.jsonl"}
for c, ros in ROSTER.items():
    if glob.glob(f"{I}/reap/out_orig12h/{c}/*/*.csv"):
        os.makedirs(f"{I}/reap/pred", exist_ok=True)
        subprocess.run(["python3", f"{W}/r12/reap/conv_r12.py", f"{I}/reap/out_orig12h/{c}", ros, f"{I}/reap/pred/reap_orig12h_{c}.jsonl",
                        "reap", "--allow-missing"], check=True, stdout=subprocess.DEVNULL)
SPECS = [(f"an_{m}", f"{I}/analytical/out_*/{m}/part_*/{m}_paper_s0_b300/predictions_3d.jsonl") for m in ("em4m", "mosegman", "msmcts")]
SPECS += [("nor_r12final", f"{I}/nor_out/*/*/predictions_*.jsonl"), ("reap_orig12h", f"{I}/reap/pred/reap_orig12h_*.jsonl")]
SPECS += [(os.path.basename(d), f"{d}/*.jsonl") for d in glob.glob(f"{I}/pred_extra/*")]  # other streams: drop prediction jsonl here
done = set()
for f in [f"{W}/r11/baselines/phys_b.jsonl", f"{W}/r11/baselines/phys_fresh.jsonl"] + glob.glob(f"{W}/r11/bl_audit/**/phys_*.jsonl", recursive=True) + [f"{V}/phys_r12.jsonl"]:
    if os.path.exists(f):
        for l in open(f):
            r = json.loads(l)
            if not r.get("censored"): done.add(r["key"])
jobs, sel, seen = [], [], set()
with open(f"{V}/SEALS.jsonl", "a") as sf:
    for m, g in SPECS:
        for f in sorted(glob.glob(g)):
            sf.write(json.dumps(dict(t=time.strftime("%FT%TZ", time.gmtime()), file=f, sha256=hashlib.sha256(open(f, "rb").read()).hexdigest())) + "\n")
            for l in open(f):
                if not l.strip(): continue
                r = json.loads(l); rid = r["root_id"]; base = {"method": m, "root_id": rid, "decision": r["decision"], "src": f}
                if r["decision"] != "REPAIR" or not r.get("moves"):
                    sel.append({**base, "status": "NO_REPAIR", "m": 0}); continue
                order = [[mv["object_id"], [int(mv["destination_cell"]) // 6, int(mv["destination_cell"]) % 6]] for mv in r["moves"]]
                key = f"R11B|{rid}|{json.dumps(order)}"
                sel.append({**base, "status": "QUEUED", "job": key, "m": len(order)})
                if key in seen or key in done: continue
                seen.add(key); rec = json.load(open(P[rid]))
                jobs.append({"key": key, "root_id": rid, "path": P[rid], "kind": "X_CHUNKED", "order": order, "bounds": [len(order)], "y": {"target": "t0", "goal": rec["goal"]}})
json.dump(sel, open(f"{V}/selection_r12.json", "w"))
tag = time.strftime("%Y%m%dT%H%M%S"); jf = f"{V}/jobs_{tag}.json"; json.dump(jobs, open(jf, "w"))
print("new verification jobs", len(jobs), "selection rows", len(sel), flush=True)
rc = 0
if jobs:
    env = dict(os.environ, FIG3_STORE=f"{W}/r11/bl_audit/store", FIN3D_CODE="/home/projects/long-horizon/approachb_final_gen/final3d_v4/code",
               FIN3D_SRC="/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass",
               MUJOCO_GL="disable", PYTHONDONTWRITEBYTECODE="1")
    rc = subprocess.run(["/home/projects/long-horizon/abf_v2/env3d/bin/python", "phys_ext.py", "work", jf, f"{V}/phys_r12.jsonl", "1",
                         os.environ.get("GQ_CPU", "23"), "50000", "30.0"], cwd=f"{W}/r11/code/approach_b_final/fig3_retarget/kgt3/r11", env=env).returncode
# re-submit while R12 planning jobs of this stream remain (pending or running)
# planning now runs on gvlab / Blackwell (user decision): keep sweeping until NO_RESUBMIT; idle sweeps wait 600 s (lane otherwise idle)
if not jobs: time.sleep(600)
if not os.path.exists(f"{V}/NO_RESUBMIT"):
    me = os.environ.get("GQ_JOB", "2_ie_0verify_sweep"); src = f"{Q}/running/{me}.sh"
    nxt = "2_ie_0verify_sweep" if me.endswith("_b") else "2_ie_0verify_sweep_b"
    if os.path.exists(src):
        tmp = f"{Q}/pending/.tmp_vs"; open(tmp, "w").write(open(src).read()); os.chmod(tmp, 0o755); os.replace(tmp, f"{Q}/pending/{nxt}.sh")
sys.exit(rc)
