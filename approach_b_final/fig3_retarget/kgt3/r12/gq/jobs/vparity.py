#!/usr/bin/env python3
"""Verifier parity on a planning host: re-verify 20 existing gvlab2-verified plans (R11 audit rerun + Exp A, mixed outcomes) with the
unchanged R11_EXT_12 phys_ext.py; PASS iff every (X, Y, REPLAY) label equals gvlab2's.  On PASS moves hold/0_vs_*.sh to pending/.
Env VS_MIRROR, GQ.  Output r12/ie/vparity/PARITY_<host>.json"""
import json, os, socket, subprocess, sys
MR = os.environ["VS_MIRROR"]; HOST = socket.gethostname().split(".")[0]; Q = os.environ["GQ"]
W = MR + "/home/projects/long-horizon/naren_workspace"; D = f"{W}/r12/ie/vparity"
fix = lambda p: MR + p if p.startswith("/home/projects/") else p
jobs = json.load(open(f"{D}/jobs_parity.json")); ref = json.load(open(f"{D}/ref_parity.json"))
for j in jobs: j["path"] = fix(j["path"])
jf = f"{D}/jobs_parity_{HOST}.json"; json.dump(jobs, open(jf, "w")); out = f"{D}/phys_parity_{HOST}.jsonl"
if os.path.exists(out): os.remove(out)
env = dict(os.environ, FIG3_STORE=f"{W}/r11/bl_audit/store", FIN3D_CODE=fix("/home/projects/long-horizon/approachb_final_gen/final3d_v4/code"),
           FIN3D_SRC=fix("/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass"), MUJOCO_GL="disable", PYTHONDONTWRITEBYTECODE="1")
subprocess.run([fix("/home/projects/long-horizon/abf_v2/env3d/bin/python"), "phys_ext.py", "work", jf, out, "1", os.environ.get("GQ_CPU", "0"), "1000", "5.0"],
               cwd=f"{W}/r11/code/approach_b_final/fig3_retarget/kgt3/r11", env=env, check=True)
lab = lambda r: [(r.get("X") or {}).get("x"), (r.get("Y") or {}).get("y"), (r.get("REPLAY") or {}).get("replay")]
new = {json.loads(l)["key"]: json.loads(l) for l in open(out)}
rows = [dict(key=k, ref=lab(ref[k]), new=lab(new[k]) if k in new else None, cpu_ref=ref[k].get("cpu_s"), cpu_new=(new.get(k) or {}).get("cpu_s")) for k in ref]
ok = all(r["ref"] == r["new"] for r in rows)
json.dump(dict(host=HOST, PASS=ok, n=len(rows), match=sum(r["ref"] == r["new"] for r in rows), rows=rows), open(f"{D}/PARITY_{HOST}.json", "w"), indent=1)
print(HOST, "PASS" if ok else "FAIL", sum(r["ref"] == r["new"] for r in rows), "/", len(rows))
if ok:
    for f in os.listdir(f"{Q}/hold"):
        if f.startswith("0_vs_"): os.replace(f"{Q}/hold/{f}", f"{Q}/pending/{f}")
else:
    open(f"{Q}/VPARITY_FAILED", "w").write("see " + D)
sys.exit(0 if ok else 3)
