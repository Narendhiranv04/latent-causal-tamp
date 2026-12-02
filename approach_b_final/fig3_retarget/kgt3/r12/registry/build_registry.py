#!/usr/bin/env python3
"""R12 consolidated per-scene results registry + missing-cells matrix (rerunnable; laptop).
Inputs: inventory/cohorts/*.tsv (cohort membership + strata), g2_extract.jsonl.gz (reg_extract_g2.py on gvlab2: R10 verification
results + R11 baseline-audit 117 arms), R11 MIXED/FRESH per_root (r11 worktree, LEGOLAS arms), and R12 queue predictions/verification
(added by later collectors as src=R12/...).  Every record carries a reuse status per directive §15:
  VALID          contract identical to the R12 final protocol (same ckpt, H_max 12 effective, R11_EXT_12 or R10 teacher verifier)
  CAP3_CONTRACT  analytical run whose effective cap was 3 (R10 / R11 original, D1) -> HOLD (user decision on cap-12 rerun)
  REUSED_TIMING_BLACKWELL  LEGOLAS R11 results (planning + verification on Blackwell): reused (user decision), timing host Blackwell
  HISTORICAL     superseded arm (old K<=3 learned ckpts, Exp A/B, original cap-3 analytical on 117), kept for the record
  ABLATION       R10 architectural ablation arms (reused as-is, 2D and 3D short)
Usage: build_registry.py G2_EXTRACT OUTDIR"""
import collections, csv, gzip, json, sys
from pathlib import Path

H = Path(__file__).resolve().parent
COH = H.parent / "inventory/cohorts"
R11 = Path("/home/naren/Desktop/boltzmann_lfd/.claude/worktrees/r11/approach_b_final/fig3_retarget/kgt3/r11/reports")
CONTAMINATED_R12_VAL = ["3ds66-lap3-w0151-s013-r8bk4j4", "3ds66-lap3-w0151-s013-r8bk4j4-k5j2"]
CONTAM_NOTE = ("R12 VAL roots 3ds66-lap3-w0151-s013-r8bk4j4 and 3ds66-lap3-w0151-s013-r8bk4j4-k5j2 are in REAP R12 Arm B stage-1 training data and DISCO R1 trees: "
               "any REAP/DISCO R12 VAL metric on them is contaminated; neither is in any evaluation cohort")


def tsv(p):
    with open(p) as f: return list(csv.DictReader(f, delimiter="\t"))


def main():
    g2, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    coh = {}  # root_id -> (cohort, stratum)
    for c in ("TEST_SHORT", "BENCH_SHORT", "BENCH_COMP", "FRESH"):
        for r in tsv(COH / f"3d_{c}.tsv"):
            name = c if c != "FRESH" else ("FRESH_LONG18" if r["stratum"].startswith("L") else "FRESH_SHORT100")
            coh[r["root_id"]] = (name, r["stratum"], r.get("split", ""))
    coh2 = {r["root_id"]: ("2D_" + c, r["stratum"], c) for c in ("TEST_SHORT", "BENCH_SHORT") for r in tsv(COH / f"2d_{c}.tsv")}
    recs = []

    HOSTS = {"R10": ("gvlab2", "gvlab2"), "R11/orig": ("gvlab2", "gvlab2"), "R11audit": ("gvlab2", "gvlab2"), "R11/MIXED": ("blackwell", "blackwell"),
             "R11/AUDIT": ("blackwell", "blackwell"), "R11/TEST": ("blackwell", "blackwell")}

    def add(dom, rid, method, ckpt, seed, src, status, outcome, decision=None, m=None, wall=None, extra=None):
        C = (coh if dom == "3d" else coh2).get(rid)
        if C is None: return
        extra = dict(extra or {})
        if "plan_host" not in extra:
            ph, vh = next((v for k, v in HOSTS.items() if src.startswith(k)), ("?", "?")); extra.update(plan_host=ph, verify_host=vh)
        corrective = C[1] not in ("K0", "NONE")
        recs.append(dict(dom=dom, cohort=C[0], split=C[2], root_id=rid, stratum=C[1], corrective=corrective, method=method, ckpt=ckpt,
                         seed=seed, src=src, status=status, outcome=outcome, decision=decision, m=m, wall_s=wall, **(extra or {})))

    AN = {"em4m": "E-M4M", "mosegman": "MO-SeGMan", "msmcts": "MS-MCTS"}
    T = {}
    for l in gzip.open(g2, "rt"):
        r = json.loads(l); a, s = r["arm"], r["src"]
        o = r["outcome"]; o = {"SUCCESS": "success"}.get(o, o)
        if s == "TIMING":
            T[(r["fam"], r["root_id"])] = r; continue
        if s == "R12":
            X = {k: r.get(k) for k in ("plan_host", "verify_host", "cpu_s", "termination", "point", "sel_status", "abstain_reason", "t_incumbent_s", "plan_wall_s") if r.get(k) is not None}
            if r.get("planner_calls") is not None: X["mp_calls"] = r["planner_calls"]       # DISCO: online motion-planner calls during planning
            if r.get("physical_calls") is not None: X["phys_queries"] = r["physical_calls"]  # DISCO: physics queries during planning
            X.setdefault("verify_host", None)
            if a in AN:
                add("3d", r["root_id"], AN[a], "none", 0, "R12/cap12", "VALID", o, r["decision"], r["m"], extra=X)
            elif a.startswith("nor_r12final_"):
                add("3d", r["root_id"], "NOR r12final " + a[-1], r["ckpt"], r["seed"], "R12", "VALID", o, r["decision"], r["m"], extra=X)
            elif a == "reap":
                add("3d", r["root_id"], "REAP", "orig_12h", 0, "R12", "VALID", o, r["decision"], r["m"], extra=X)
            else:
                if a.startswith("DISCO-R12-"):  # DISCO-R12-<arm>-s<seed>
                    arm = a.split("-")[2]; add("3d", r["root_id"], f"DISCO R12 {arm}", f"R12_{arm}_s{r.get('seed') or 0}", r.get("seed") or 0, "R12", "VALID", o, r["decision"], r["m"], r.get("wall_s"), extra=X)
                    continue
                add("3d", r["root_id"], a if a.startswith("LEGOLAS:") else ("REAP armB c03500" if a.startswith("reapB") else "MCTS:" + a), r.get("ckpt") or "R10_freeze", r.get("seed") or 0, "R12", "VALID", o, r["decision"], r["m"], r.get("wall_s"), extra=X)
            continue
        if s.startswith("R10"):
            if a.startswith("BL_"):
                b = a[3:]
                if b.startswith(("em4m", "mosegman", "msmcts")):
                    if "cut" in b: continue
                    add("3d", r["root_id"], AN[b.split("_")[0]], "none", 0, s, "HISTORICAL", o, r["decision"], r["m"], r["wall_s"])
                elif b == "reap":
                    add("3d", r["root_id"], "REAP", "orig_12h", 0, s, "HISTORICAL", o, r["decision"], r["m"], r["wall_s"])  # R10 cap-3 scoring (>3-move plans auto-failed); R11 re-verified the same plans with R11_EXT_12 -> R11/orig rows are the VALID copy
                else:
                    add(r["dom"], r["root_id"], "DISCO" if "disco" in b else "NOR", "R10_K3_" + b, int(b[-1]) if b[-1].isdigit() else 0, s,
                        "HISTORICAL", o, r["decision"], r["m"], r["wall_s"])
            else:
                add(r["dom"], r["root_id"], "LEGOLAS-R10:" + a, "R10_freeze", {"SEED1": 1, "SEED2": 2}.get(a, 0), s, "ABLATION", o,
                    r["decision"], r["m"], r["wall_s"])
            continue
        if a in AN:
            st = "VALID" if s == "R11audit/rerun" else "CAP3_CONTRACT" if coh.get(r["root_id"], ("",))[0] in ("FRESH_SHORT100", "TEST_SHORT") else "HISTORICAL"
            add("3d", r["root_id"], AN[a], "none", 0, s, st, o, r["decision"], r["m"])
        elif a.startswith("reap"):
            st = "VALID" if a == "reap" else "HISTORICAL"
            add("3d", r["root_id"], "REAP", {"reap": "orig_12h", "reap_ctrl12h": "orig_12h(harness ctrl)", "reap_expB": "R11_expB"}[a], 0, s, st, o, r["decision"], r["m"])
        else:
            fam = "DISCO" if "disco" in a else "NOR"
            add("3d", r["root_id"], fam, a + "@" + s, int(a[-1]) if a[-1].isdigit() else 0, s, "HISTORICAL", o, r["decision"], r["m"])
    for fname, key in (("a3_mixed/MIXED_RESULTS.json", None), ("a3_fresh/final/FRESH_RESULTS.json", "AUDIT"), ("a3_fresh/final/FRESH_RESULTS.json", "TEST")):
        d = json.load(open(R11 / fname)); d = d[key] if key else d
        for rid, arms in d["per_root"].items():
            for a, v in arms.items():
                if a.startswith("BL:") or "+G-" in a: continue  # baselines come from g2 extract; same-path diagnostics not registered
                add("3d", rid, "LEGOLAS:" + a, "R10_freeze", 0, "R11/" + (key or "MIXED"), "REUSED_TIMING_BLACKWELL",
                    "success" if v.get("o") == 1 else "fail", v.get("dec"), v.get("m"), v.get("wall"), dict(stopped=v.get("stopped")))
    # planning wall / CPU / planning-time physics ("calls" = motion-planner/physics calls DURING planning; Ours = 0 by construction)
    RAN = {v: k for k, v in AN.items()}
    for r in recs:
        fam = None
        if r["method"] in RAN and r["status"] == "VALID": fam = "an_cap12:" + RAN[r["method"]]
        elif r["method"].startswith("NOR r12final"): fam = "nor_r12final:" + str(r["ckpt"]).split("/")[-1]
        elif r["method"] == "REAP" and r["status"] == "VALID": fam = "reap_orig"
        elif r["method"] == "REAP armB c03500": fam = "reap_armB_c03500"
        t = T.get((fam, r["root_id"])) if fam else None
        if t:
            r["wall_s"] = r.get("wall_s") if r.get("wall_s") is not None else t["wall_s"]
            r.update(cpu_s=r.get("cpu_s") or t["cpu_s"], mp_calls=t.get("mp_calls"), phys_queries=t.get("phys_queries"), calls_detail=t["calls_detail"])
            if t.get("plan_host") not in (None, "?"): r["plan_host"] = t["plan_host"]
        elif r["method"].startswith(("LEGOLAS", "MCTS:")): r.update(mp_calls=0, phys_queries=0)  # DISCO rows carry their own counters
    with gzip.open(out / "R12_RESULTS_REGISTRY.jsonl.gz", "wt") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
    # missing-cells matrix: final R12 method rows x 3D cohorts (seed 0 primary; extra seeds listed)
    N = collections.Counter(v[0] for v in coh.values())
    cell = collections.defaultdict(lambda: collections.Counter())
    for r in recs:
        if r["dom"] == "3d" and r.get("point") in (None, "final"):
            ck = "R10_freeze" if r["method"].startswith("LEGOLAS") else r["ckpt"]
            cell[(r["method"], ck, r["seed"], r["cohort"])][r["status"] if r["outcome"] != "unverified" else "PLANNED_UNVERIFIED"] += 1
    rows = [("LEGOLAS:GA-MCTS", "R10_freeze", 0), ("LEGOLAS:GA-MCTS-ADAPT", "R10_freeze", 0), ("LEGOLAS:REC-PERM", "R10_freeze", 0),
            ("E-M4M", "none", 0), ("MO-SeGMan", "none", 0), ("MS-MCTS", "none", 0), ("REAP", "orig_12h", 0)] + [(f"NOR r12final {a}", f"r12final/{a}_s{sd}", sd) for a in "AB" for sd in (0, 1, 2)]
    queued = {("E-M4M", "BENCH_SHORT"), ("MO-SeGMan", "BENCH_SHORT"), ("MS-MCTS", "BENCH_SHORT"), ("REAP", "BENCH_SHORT"), ("REAP", "FRESH_SHORT100")} | {(f"NOR r12final {a}", c) for a in "AB" for c in ("BENCH_COMP", "FRESH_LONG18", "TEST_SHORT", "BENCH_SHORT", "FRESH_SHORT100")} | {(m, c) for m in ("E-M4M", "MO-SeGMan", "MS-MCTS") for c in ("TEST_SHORT", "FRESH_SHORT100")} | {(f"LEGOLAS:{a}", "BENCH_SHORT") for a in ("GA-MCTS", "GA-MCTS-ADAPT", "REC-PERM")}
    cohorts = ["BENCH_COMP", "FRESH_LONG18", "TEST_SHORT", "BENCH_SHORT", "FRESH_SHORT100"]
    M = {}
    for meth, ck, sd in rows:
        for c in cohorts:
            st = cell.get((meth, ck, sd, c), {})
            best = "VALID" if st.get("VALID", 0) + st.get("REUSED_TIMING_BLACKWELL", 0) >= N[c] and not st.get("PLANNED_UNVERIFIED") else "PARTIAL" if st.get("VALID") or st.get("PLANNED_UNVERIFIED") else max(st, key=lambda k: (k != "HISTORICAL", st[k])) if st else ("QUEUED" if (meth, c) in queued else "MISSING")
            if best != "VALID" and (meth, c) in queued: best = "QUEUED(" + best + ")" if st else "QUEUED"
            key = meth if not meth.startswith("NOR") else f"{meth} s{sd}"
            if meth.startswith("NOR") and sd and best == "QUEUED": best = "NOT_QUEUED(extra seed)"
            M[f"{key}|{c}"] = dict(status=best, n=(sum(st.get(x, 0) for x in ("VALID", "REUSED_TIMING_BLACKWELL", "PLANNED_UNVERIFIED")) if "VALID" in best or "PARTIAL" in best else st.get(best.split("(")[-1].rstrip(")"), 0)), of=N[c], by_status=dict(st))
    for arm in ("DISCO R12 A s0-2", "DISCO R12 B s0-2", "REAP R12 extended (Arm B)"):
        for c in cohorts: M[f"{arm}|{c}"] = dict(status="AWAITING_CHECKPOINT", n=0, of=N[c])
    meta = dict(n_records=len(recs), cohort_sizes=dict(N), contaminated_r12_val=CONTAM_NOTE,
                status_legend=__doc__.split("status per directive §15:")[1].split("Usage")[0].strip().splitlines())
    json.dump(dict(meta=meta, matrix=M), open(out / "MISSING_CELLS.json", "w"), indent=1)
    lines = ["| method | " + " | ".join(cohorts) + " |", "|---" * (len(cohorts) + 1) + "|"]
    for k in sorted({k.split("|")[0] for k in M}, key=lambda x: ([r[0] for r in rows].index(x.rsplit(" s", 1)[0] if x.startswith("NOR") else x) if (x.rsplit(" s", 1)[0] if x.startswith("NOR") else x) in [r[0] for r in rows] else 99, x)):
        lines.append(f"| {k} | " + " | ".join(f"{M[k + '|' + c]['status']} ({M[k + '|' + c]['n']}/{M[k + '|' + c]['of']})" for c in cohorts) + " |")
    (out / "MISSING_CELLS.md").write_text("# R12 missing-cells matrix (3D, seed 0 unless stated)\n\n" + "\n".join(lines) + "\n\n" + CONTAM_NOTE + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
