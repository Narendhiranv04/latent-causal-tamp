# gvlab2: list every file a planning host needs to run R11_EXT_12 verification for the 982 eval roots (+ parity jobs)
import json, glob, os, random
W = "/home/projects/long-horizon/naren_workspace/"
fl = [W + "r10/k3eval/runs/public/private_r10u_3d.jsonl", W + "r10/comp/PRIVATE_bench_comp_3d.jsonl", W + "r11/fresh/PRIVATE_fresh_g2.json",
      W + "r11/baselines/phys_b.jsonl", W + "r11/baselines/phys_fresh.jsonl", W + "r12/reap/conv_r12.py", W + "r12/ie/analytical/public_bs395.jsonl", W + "r12/ie/public_fresh100.jsonl"]
fl += glob.glob(W + "r11/bl_audit/**/phys_*.jsonl", recursive=True)
for l in open(fl[0]): fl.append(json.loads(l)["path"])
for l in open(fl[1]): fl.append(json.loads(l)["path"])
fl += [v["path"] for v in json.load(open(fl[2])).values()]
for d in (W + "r11/code", W + "r11/bl_audit/store"):
    for r, _, fs in os.walk(d): fl += [os.path.join(r, f) for f in fs if "__pycache__" not in r]
# parity: 20 existing verified jobs (R11 audit rerun + Exp A), mixed outcomes, fixed seed
PH = {}
for f in glob.glob(W + "r11/bl_audit/**/phys_*.jsonl", recursive=True):
    for l in open(f):
        r = json.loads(l)
        if not r.get("censored"): PH[r["key"]] = r
jobs = [j for f in (W + "r11/bl_audit/rerun/jobs_rerun.json", W + "r11/bl_audit/expA/jobs_expA.json") for j in json.load(open(f)) if j["key"] in PH]
lab = lambda r: ((r.get("X") or {}).get("x"), (r.get("Y") or {}).get("y"), (r.get("REPLAY") or {}).get("replay"))
by = {}
for j in jobs: by.setdefault(lab(PH[j["key"]]), []).append(j)
rng = random.Random(12); pick = []
for k in sorted(by, key=str): pick += rng.sample(by[k], min(len(by[k]), 7))
pick = pick[:20]; fl += [j["path"] for j in pick]
os.makedirs(W + "r12/ie/vparity", exist_ok=True)
json.dump(pick, open(W + "r12/ie/vparity/jobs_parity.json", "w")); json.dump({j["key"]: PH[j["key"]] for j in pick}, open(W + "r12/ie/vparity/ref_parity.json", "w"))
fl += [W + "r12/ie/vparity/jobs_parity.json", W + "r12/ie/vparity/ref_parity.json"]
fl = sorted({f for f in fl if os.path.isfile(f)})
open(W + "r12/ie/vfiles.txt", "w").write("\n".join(f.lstrip("/") for f in fl) + "\n")
print(len(fl), {str(k): len(v) for k, v in by.items()}, len(pick))
