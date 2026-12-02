#!/usr/bin/env python3
"""R12 incremental physical verification sweep (queue job; self-resubmitting).  Runs on gvlab2 AND on the planning hosts (user decision
2026-12-01: verification also on gvlab / Blackwell after a 20-plan label-parity check).
Rule = r11/baseline_audit/bjobs_audit.py unchanged: every REPAIR -> one X_CHUNKED R11_EXT_12 job, bounds [L], key R11B|root|ordered moves,
exact-key dedup; keys already verified in ANY ledger (R11 baselines, R11 audit, every R12 host ledger r12/ie/verify/phys_*.jsonl) are reused
(§15: same plan, scene and verification contract).  sha256 of every prediction file read is appended to SEALS_<host>.jsonl first.
Env:  VS_MIRROR  path prefix of the gvlab2 tree on this host ("" on gvlab2, /home/nav/r12/gqp/m on gvlab, /home/user1/r12/gqp/m on Blackwell)
      VS_SHARD   k/n: this sweep verifies only keys with sha256(key) % n == k (one sweep job per lane)
      VS_REVERSE 1 = take keys from the end (gvlab2, to avoid racing the planning hosts)
Output ledger r12/ie/verify/phys_<host>_s<k>.jsonl (each record gets "host").  REAP CSVs converted with r12/reap/conv_r12.py first.
Idle (no new keys): re-submits itself with '#GQ after=<now+300>' instead of holding a lane."""
import glob, hashlib, json, os, socket, subprocess, sys, time
MR = os.environ.get("VS_MIRROR", ""); HOST = socket.gethostname().split(".")[0]
k, n = map(int, os.environ.get("VS_SHARD", "0/1").split("/")); sj, sm = map(int, os.environ.get("VS_SUB", "0/1").split("/")); REV = os.environ.get("VS_REVERSE") == "1"
W = MR + "/home/projects/long-horizon/naren_workspace"; I = f"{W}/r12/ie"; V = f"{I}/verify"; Q = os.environ.get("GQ", f"{W}/r12/gq")
os.makedirs(V, exist_ok=True)
def mine(key):  # shard k/n of sha256(key), optionally sub-shard j/m of it (VS_SUB) for hosts with many lanes
    h = int(hashlib.sha256(key.encode()).hexdigest(), 16)
    return h % n == k and (h // n) % sm == sj


def fix(p):  # map a gvlab2 path, or another host's mirror path, to this host's mirror
    for pre in ("/home/user1/r12/gqp/m", "/home/nav/r12/gqp/m", "/home/naren/kgt3_runs/r12/lm"):
        if p.startswith(pre + "/home/projects/"): p = p[len(pre):]; break
    return MR + p if MR and p.startswith("/home/projects/") else p
P = {}
for l in open(f"{W}/r10/k3eval/runs/public/private_r10u_3d.jsonl"):
    r = json.loads(l); P[r["root_id"]] = r["path"]
for l in open(f"{W}/r10/comp/PRIVATE_bench_comp_3d.jsonl"):
    r = json.loads(l); P[r["root_id"]] = r["path"]
P.update({r: v["path"] for r, v in json.load(open(f"{W}/r11/fresh/PRIVATE_fresh_g2.json")).items()})
if os.path.exists(f"{I}/r13_roots/PRIVATE_extra.json"):  # R13 VAL / dev roots referenced by r13 inbox jobs (sha-checked copies on every host)
    for r, v in json.load(open(f"{I}/r13_roots/PRIVATE_extra.json")).items(): P.setdefault(r, v)
ROSTER = {"bs395": f"{I}/analytical/public_bs395.jsonl", "fresh100": f"{I}/public_fresh100.jsonl"}
for c, ros in ROSTER.items():
    if glob.glob(f"{I}/reap/out_orig12h/{c}/*/*.csv"):
        os.makedirs(f"{I}/reap/pred", exist_ok=True)
        tmp = f"{I}/reap/pred/.reap_orig12h_{c}.{HOST}.jsonl"
        subprocess.run(["python3", f"{W}/r12/reap/conv_r12.py", f"{I}/reap/out_orig12h/{c}", ros, tmp, "reap", "--allow-missing"], check=True, stdout=subprocess.DEVNULL)
        os.replace(tmp, f"{I}/reap/pred/reap_orig12h_{c}.jsonl")
# REAP Arm B (selected checkpoint c03500; REAP stream, Blackwell ~/r12/reap/benchB/out/<set>): same conv_r12.py -> inbox pred_extra/reapB_c03500
RB = os.path.expanduser("~/r12/reap/benchB/out"); RBR = os.path.expanduser("~/r12/ova/inputs")
if os.path.isdir(RB):
    ros = {"bs395": f"{I}/analytical/public_bs395.jsonl", "fresh100": f"{I}/public_fresh100.jsonl", "test370": f"{RBR}/PUBLIC_test370.jsonl",
           "comp99": f"{RBR}/PUBLIC_comp99.jsonl", "fresh": f"{RBR}/PUBLIC_fresh118.jsonl", "fresh2": f"{RBR}/PUBLIC_fresh118.jsonl"}
    X = f"{I}/pred_extra/reapB_c03500"; os.makedirs(X, exist_ok=True); seen_r = {}
    for c in ("bs395", "test370", "comp99", "fresh100", "fresh", "fresh2"):
        if not glob.glob(f"{RB}/{c}/*/*.csv"): continue
        tmp = f"{X}/.{c}.tmp"
        # roots outside the evaluation roster (e.g. the excluded 119th fresh wave-1 root) are dropped from a filtered CSV copy, never converted
        import csv as _csv, shutil
        keep = {json.loads(l)["root_id"] for l in open(ros[c])}; FD = f"{X}/.csv_{c}"; shutil.rmtree(FD, ignore_errors=True)
        for f in glob.glob(f"{RB}/{c}/*/*__*.csv"):
            rows = list(_csv.DictReader(open(f))); os.makedirs(f"{FD}/{os.path.basename(os.path.dirname(f))}", exist_ok=True)
            with open(f"{FD}/{os.path.basename(os.path.dirname(f))}/{os.path.basename(f)}", "w", newline="") as g:
                if rows:
                    wr = _csv.DictWriter(g, fieldnames=list(rows[0])); wr.writeheader()
                    wr.writerows(r for r in rows if r["problem"].rsplit(".pddl", 1)[0] in keep)
        cp = subprocess.run(["python3", f"{W}/r12/reap/conv_r12.py", FD, ros[c], tmp, "reapB_c03500", "--allow-missing"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if cp.returncode != 0:
            print("REAP-B conversion skipped for", c, cp.stderr.strip().splitlines()[-1:], flush=True); continue
        rows = []
        for l in open(tmp):
            try: r = json.loads(l)
            except ValueError: continue
            if r.get("abstain_reason") in ("no_result_eval_failed", "missing", "no_result_row") or r["root_id"] in seen_r: continue  # unplanned roster rows / duplicates across fresh sets
            seen_r[r["root_id"]] = c; r.update(method="reapB_c03500", ckpt="R12_armB_c03500", host="blackwell"); rows.append(json.dumps(r))
        open(f"{X}/{c}.jsonl.tmp", "w").write("\n".join(rows) + ("\n" if rows else "")); os.replace(f"{X}/{c}.jsonl.tmp", f"{X}/{c}.jsonl"); os.remove(tmp)
SPECS = [(f"an_{m}", f"{I}/analytical/out_*/{m}/part_*/{m}_paper_s0_b300/predictions_3d.jsonl") for m in ("em4m", "mosegman", "msmcts")]
SPECS += [("nor_r12final", f"{I}/nor_out/*/*/predictions_*.jsonl"), ("reap_orig12h", f"{I}/reap/pred/reap_orig12h_*.jsonl")]
SPECS += [(os.path.basename(d), f"{d}/*.jsonl") for d in glob.glob(f"{I}/pred_extra/*")]
SPECS.sort(key=lambda x: "disco" not in x[0].lower())  # MAIN 2026-12-02: DISCO predictions are verified first (stable order otherwise)
# Inbox r12/ie/pred_extra/<name>/:  *.jsonl prediction lines {root_id, decision, moves:[{object_id, destination_cell}], bounds?}
#   bounds = the plan's own chunk ends (reference-configuration resets), e.g. ordered-singleton [1,2,..,L], LEGOLAS chunks [2,4];
#   absent or [L] = one continuous chunk (baseline contract, key R11B).  Any other partition gets its own key R12P|root|order|bounds,
#   so a label is never reused across a different partition.   jobs*.json = ready phys_ext job lists (e.g. R11 pilot.py jobs: R11P keys
#   with the plan's own partition bounds), verified as given (path mapped to this host's mirror).
done = set()
for f in [f"{W}/r11/baselines/phys_b.jsonl", f"{W}/r11/baselines/phys_fresh.jsonl"] + glob.glob(f"{W}/r11/bl_audit/**/phys_*.jsonl", recursive=True) + glob.glob(f"{V}/phys_*.jsonl"):
    if os.path.exists(f):
        for l in open(f):
            try: r = json.loads(l)
            except ValueError: continue
            if not r.get("censored"): done.add(r["key"])
jobs, seen = [], set()
# seal log: one line per (file, sha256) change only (the full per-scan log grew to 600 MB); last seen sha per file kept in SEALS_<host>.last.json
_SL = f"{V}/SEALS_{HOST}.last.json"
try: LAST = json.load(open(_SL))
except (OSError, ValueError): LAST = {}
class _SealW:
    def __init__(self, f): self.f = f
    def write(self, line):
        r = json.loads(line)
        if LAST.get(r["file"]) != r["sha256"]: LAST[r["file"]] = r["sha256"]; self.f.write(line)
with open(f"{V}/SEALS_{HOST}.jsonl", "a") as _sf:
    sf = _SealW(_sf)
    for m, g in SPECS:
        for f in sorted(glob.glob(g)):
            sf.write(json.dumps(dict(t=time.strftime("%FT%TZ", time.gmtime()), host=HOST, file=f[len(MR):], sha256=hashlib.sha256(open(f, "rb").read()).hexdigest())) + "\n")
            for l in open(f):
                if not l.strip(): continue
                try: r = json.loads(l); rid = r["root_id"]
                except (ValueError, KeyError): continue  # partial line of a file still being written / relayed
                if r.get("decision") != "REPAIR" or not r.get("moves"): continue
                order = [[mv["object_id"], [int(mv["destination_cell"]) // 6, int(mv["destination_cell"]) % 6]] for mv in r["moves"]]
                b = [int(x) for x in r.get("bounds") or [len(order)]]
                assert b == sorted(set(b)) and b[-1] == len(order) and b[0] >= 1, f"bad bounds {rid} {b}"
                key = f"R11B|{rid}|{json.dumps(order)}" if b == [len(order)] else f"R12P|{rid}|{json.dumps(order)}|{json.dumps(b)}"
                if key in seen or key in done or not mine(key): continue
                seen.add(key); path = fix(P[rid]); rec = json.load(open(path))
                jobs.append({"key": key, "root_id": rid, "path": path, "kind": "X_CHUNKED", "order": order, "bounds": b, "y": {"target": "t0", "goal": rec["goal"]},
                             **({"_disco": 1} if "disco" in m.lower() else {})})
    for f in sorted(glob.glob(f"{I}/pred_extra/*/jobs*.json")):
        sf.write(json.dumps(dict(t=time.strftime("%FT%TZ", time.gmtime()), host=HOST, file=f[len(MR):], sha256=hashlib.sha256(open(f, "rb").read()).hexdigest())) + "\n")
        try: JL = json.load(open(f))
        except ValueError: JL = []  # inbox job list mid-copy: next sweep
        for j in JL:
            key = j["key"]
            if key in seen or key in done or not mine(key): continue
            # the scene file is resolved through OUR private index (canonical raw root of that root_id, mirrored on this host); inbox paths
            # written on another host (e.g. /home/user1/mcts_poc/...) are not trusted to exist here.  Unknown roots are skipped, not failed.
            if j.get("root_id") not in P: print("skip inbox job, root not in private index:", j.get("root_id"), flush=True); continue
            seen.add(key); jobs.append({**j, "path": fix(P[j["root_id"]])})
json.dump(LAST, open(_SL + ".tmp", "w")); os.replace(_SL + ".tmp", _SL)
if REV: jobs.reverse()
PR = {}
for f in glob.glob(f"{I}/pred_extra/r13_*/jobs*.json"):  # every R13 inbox (e2b, e1, e3, e4, e4f, ...) right after DISCO (user priority)
    try: PR.update({j["key"]: 1 for j in json.load(open(f))})
    except ValueError: pass
jobs.sort(key=lambda j: 0 if "disco" in str(j.get("arm", "")).lower() or j.get("_disco") else PR.get(j["key"], 2))
print(HOST, f"shard {k}/{n} sub {sj}/{sm}", "new verification jobs", len(jobs), flush=True)
rc = 0
if jobs:
    jf = f"{V}/jobs_{HOST}_s{k}x{sj}_{time.strftime('%Y%m%dT%H%M%S')}.json"; json.dump(jobs, open(jf, "w"))
    out = f"{V}/phys_{HOST}_s{k}{'x%d' % sj if sm > 1 else ''}.jsonl"; before = sum(1 for _ in open(out)) if os.path.exists(out) else 0
    env = dict(os.environ, FIG3_STORE=f"{W}/r11/bl_audit/store", FIN3D_CODE=fix("/home/projects/long-horizon/approachb_final_gen/final3d_v4/code"),
               FIN3D_SRC=fix("/home/projects/long-horizon/approachb_final_gen/final3d_v4/src/dataset_bd_classquota_without_home_position_no_overpass"),
               MUJOCO_GL="disable", PYTHONDONTWRITEBYTECODE="1")
    # max 30 CPU-h per sweep call; at most 40 jobs per call so the lane is returned regularly (planning keeps flowing)
    rc = subprocess.run([fix("/home/projects/long-horizon/abf_v2/env3d/bin/python"), "phys_ext.py", "work", jf, out, "1", os.environ.get("GQ_CPU", "0"), str(before + 40), "30.0"],
                        cwd=f"{W}/r11/code/approach_b_final/fig3_retarget/kgt3/r11", env=env).returncode
    if os.path.exists(out):  # tag new rows with the host (phys_ext rows carry no host field)
        rows = open(out).read().splitlines(); rows[before:] = [json.dumps({**json.loads(x), "host": HOST}) if x.strip() and '"host"' not in x else x for x in rows[before:]]
        open(out + ".tmp", "w").write("\n".join(rows) + "\n"); os.replace(out + ".tmp", out)
if not os.path.exists(f"{V}/NO_RESUBMIT"):
    me = os.environ.get("GQ_JOB", f"0_vs_s{k}"); src = f"{Q}/running/{me}.sh"
    nxt = me[:-2] if me.endswith("_b") else me + "_b"
    if os.path.exists(src):
        body = "".join(l for l in open(src) if not l.startswith("#GQ after="))
        if not jobs: body = body.replace("#!/bin/bash\n", f"#!/bin/bash\n#GQ after={int(time.time()) + 300}\n", 1)
        tmp = f"{Q}/pending/.tmp_vs{k}x{sj}"; open(tmp, "w").write(body); os.chmod(tmp, 0o755); os.replace(tmp, f"{Q}/pending/{nxt}.sh")
sys.exit(rc)
