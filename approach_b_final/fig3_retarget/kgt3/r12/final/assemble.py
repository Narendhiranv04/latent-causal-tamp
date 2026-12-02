#!/usr/bin/env python3
"""Final Table I assembly (R14 FINAL_DIRECTIVE §4-§7). Rerunnable; reads only committed / registry artifacts:
  (a) inventory/R12_DATASET_INVENTORY.json + inventory/cohorts/*.tsv
  (b) R10 TEST_SHORT matched component ablations (fixed-budget R10 FINAL = 81.7, never the adaptive planner) from R10 agg registries
  (c) baselines from R12_TABLE_CELLS.json; Ours (c), (e), (f) from the R13 agent's kgt3/r13/FINAL_*.json when present (else PENDING)
  (d) R10 TEST_FEAS_3D (R10_FINAL_RESULTS.json section feasibility_independent_3d)
  (g) R12_TABLE_CELLS.json OvA seeds 0-2
Writes final/TABLE_I.tex, final/TABLE_I_PROVENANCE.json, final/PAPER_SUMMARY.md.  Usage (from kgt3/r12): python3 final/assemble.py"""
import csv, glob, json, os, statistics as S, time
from collections import Counter
from pathlib import Path
H = Path(__file__).resolve().parent.parent; F = H / "final"; K = H.parent
R10 = Path("/home/naren/Desktop/boltzmann_lfd/.claude/worktrees/fig3/approach_b_final/fig3_retarget/kgt3/reports/r10")
C = json.load(open(H / "R12_TABLE_CELLS.json"))
cell = lambda col, k: next((c for c in C if c["column"] == col and c["cohort"].startswith(k)), None)
PROV, PEND = [], []
HWN = {"gvlab2": "gvlab2 (TR 7960X + RTX 5090)", "gvlab": "gvlab (Xeon Gold 5317)", "blackwell": "Blackwell (Core Ultra 9 285K + RTX PRO 5000)", "server": "Blackwell (Core Ultra 9 285K + RTX PRO 5000)",
       "laptop": "laptop (Ryzen 9 8940HX)", "pop-os": "laptop (Ryzen 9 8940HX)"}


def prov(panel, row, col, value, **kw):
    PROV.append(dict(panel=panel, row=row, column=col, value=value, **kw)); return value


# ---------------- (a) dataset
inv = json.load(open(H / "inventory/R12_DATASET_INVENTORY.json"))
P = inv["partitions"]
def tsv(n): return list(csv.DictReader(open(H / f"inventory/cohorts/{n}.tsv"), delimiter="\t"))
A = []
for part in ("TRAIN", "VAL", "TEST_SHORT", "BENCH_SHORT", "BENCH_COMP"):
    n2 = P.get(f"2d|{part}" if part in ("TRAIN", "VAL") else f"2d|{part}_2D", {}).get("n_unique_scenes", 0) if part != "BENCH_COMP" else 0
    n3 = P.get(f"3d|{part}" if part in ("TRAIN", "VAL") else f"3d|{part}_3D", {}).get("n_unique_scenes")
    A.append((part, n2, n3)); prov("a", part, "2D/3D scenes", f"{n2}/{n3}", source="inventory/R12_DATASET_INVENTORY.json partitions", verification="counts recomputed from LEGOLAS_FINAL_v1 split files (seal a537366e)")
KD = {c: Counter(r["stratum"] for r in tsv(f"3d_{c}")) for c in ("TEST_SHORT", "BENCH_SHORT", "BENCH_COMP")}
for c, d in KD.items(): prov("a", c, "K distribution (3D)", dict(sorted(d.items())), source=f"inventory/cohorts/3d_{c}.tsv (scene ids + strata)")

# ---------------- (b) R10 matched ablations (TEST_SHORT, task success among 241 / 398 corrective)
ARMS = [("Ours (fixed budget, R10 FINAL)", "FINAL"), ("w/o X (Y-only)", "YONLY"), ("order-invariant X", "ORDINV"), ("w/o X/Y coupling", "UNCOUPLED"),
        ("direct Z", "DIRECT"), ("uniform proposals", "UNIFORM4"), ("flow matching", "TASKFM"), ("w/o task", "NOTASK"), ("top-1 destination", "M1"),
        ("single candidate", "C1"), ("CR alone", "CR"), ("CR + our X/Y", "CRXY")]
B = []
for dom in ("3d", "2d"):
    reg = json.load(open(R10 / f"agg/short{dom}_r10u.json"))["registry"]
    for lab, arm in ARMS:
        x = next(x for x in reg if x["track"] == "TEST_SHORT" and x["arm"] == arm)
        k, n = x["metrics"]["task_itt"]
        prov("b", lab, dom, f"{k}/{n} = {100*k/n:.1f}", source=f"R10 agg/short{dom}_r10u.json arm {arm}", results_sha256=x["results_sha256"], cohort=f"TEST_SHORT corrective ({n})",
             seed="model seed per R10 freeze", scoring="R10 FINAL (unbatched, R10 protocol)", machine="gvlab2", checkpoint="R10 freeze", verification="R10 teacher, sealed")
        B.append((lab, dom, k, n))

# ---------------- (d) feasibility
FE = json.load(open(R10 / "R10_FINAL_RESULTS.json"))["sections"]["feasibility_independent_3d"]["data"]["primary_certified"]["methods"]
D = []
for lab, m in (("PIGINet", "piginet"), ("Ours (Y)", "ours"), ("GRN", "grn"), ("SceneCollisionNet", "scnet")):
    v = FE[m]; D.append((lab, v["TPR"], v["TNR"], v["AUROC"], v.get("AUROC_ci")))
    prov("d", lab, "TPR/TNR/AUROC", [v["TPR"], v["TNR"], v["AUROC"]], source="R10_FINAL_RESULTS.json feasibility_independent_3d (FEAS_INDEPENDENT.json sha 609baea2)",
         cohort="TEST_FEAS_3D 319 certified (113+/206-), threshold 0.5", verification="labels sealed before join", retraining="none")

# ---------------- R13 FINAL files (Ours (c), (e), (f))
R13 = {Path(f).stem: json.load(open(f)) for f in glob.glob(str(K / "r13/FINAL_*.json"))}


# ---------------- (c) baselines
ROWS = [("Ours (adaptive, batched)", None, None, "ours"), ("E-M4M", "E-M4M (cap 12)", None, "analytical"), ("MO-SeGMan", "MO-SeGMan (cap 12)", None, "analytical"),
        ("MS-MCTS", "MS-MCTS (cap 12)", None, "analytical"), ("REAP", "REAP original 12h", "Train K<=5: REAP Arm B c03500", "K<=3 / K<=5"),
        ("DISCO", "DISCO Arm A s{}", "Train K<=5: DISCO Arm B s{}", "K<=3 / K<=5"), ("NOR", "NOR r12final A s{}", "Train K<=5: NOR r12final B s{}", "K<=3 / K<=5")]


def seedagg(pat, k, label):
    """pre-registered R12 policy: report every seed and mean (sd) over seeds 0-2; no best-seed selection. Seed 0 alone if s1/s2 missing (marked)."""
    cs = []
    for sd in (0, 1, 2):
        nm = pat.format(sd) if "{}" in pat else pat
        if sd and "{}" not in pat: break
        c = cell(nm, k) or cell(nm + " (extra seed)", k)
        cs.append(c)
    done = [c for c in cs if c and c["status"] == "DONE"]
    if not done: return None, cs
    if "{}" in pat and len(done) < 3:
        PEND.append(f"(c) {label} {k}: seeds done {len(done)}/3 -> table shows seed mean over completed seeds, marked")
    return done, cs


def fmt_c(cs, what, nexp=1):
    if not cs: return "pend."
    v = [c[what] for c in cs if c.get(what) is not None]
    if not v: return "--"
    m = sum(v) / len(v); s = (f"$\\pm${S.pstdev(v):.1f}" if len(v) > 1 and what == "SR" else "")
    mark = "" if len(cs) >= nexp else "$^\\ddagger$"
    return f"{m:.1f}{s}{mark}"


CROWS = []
for name, colA, colB, kind in ROWS:
    if name.startswith("Ours"):
        oc = R13.get("FINAL_c_e")
        if oc is not None:
            row = [name, kind]
            for k, key in (("K<=3", "TEST_SHORT_241"), ("K=4,5", "BENCH_COMP_99")):
                x = oc["cells"]["GA-MCTS-ADAPT"][key]
                flag = "" if not x.get("unverified") else "$^\\dagger$"
                if x.get("unverified"): PEND.append(f"(c) Ours {k}: {x['unverified']} returned plans unverified in FINAL_c_e (conservative SR shown)")
                row += [f"{x['SR_pct_conservative']:.1f}{flag}", f"{x['planning_wall_median_s']:.1f}", f"{x.get('online_motion_planner_calls', 0)}", "0"]
                prov("c", name, k, x, source="kgt3/r13/FINAL_c_e.json", **{kk: oc["provenance"].get(kk) for kk in ("run", "scoring", "host", "concurrency", "models", "policy", "config", "verification")})
            CROWS.append(tuple(row + ["--"])); continue
        if oc is None:
            PEND.append("(c) Ours: awaiting R13 batched final evaluation (kgt3/r13/FINAL_*); historical unbatched R11 value 82.6/65.7 NOT used in the final table")
            CROWS.append((name, kind) + ("pend.",) * 8 + ("--",)); continue
    row = [name, kind]
    for k in ("K<=3", "K=4,5"):
        cs, raw = seedagg(colA, k, name) if colA else (None, [])
        ne = 3 if "{}" in colA else 1
        row += [fmt_c(cs, "SR", ne), fmt_c(cs, "median_planning_s", ne), fmt_c(cs, "mean_mp_calls", ne), fmt_c(cs, "mean_phys_queries", ne)]
        for c in (raw or []):
            if c: prov("c", name, f"{k} {c['column']}", dict(SR=c["SR"], succ=c["successes"], den=c["denominator"], unverified=c["unverified"], med_s=c["median_planning_s"],
                       mp=c["mean_mp_calls"], phys=c["mean_phys_queries"]), status=c["status"], source=c["source"], machine=[HWN.get(h, h) for h in c["plan_hosts"]],
                       verify_hosts=c["verify_hosts"], cohort=c["cohort"], scoring="native baseline implementation (R12 fidelity audit)",
                       verification="R11_EXT_12 (phys_ext.py sha 20658644), plan bounds [L]", concurrency="queue lanes, 1 thread/job; per-job conc in jobs.jsonl")
    if colB:
        csB, rawB = seedagg(colB, "K=4,5", name + " (train K<=5)")
        row.append(fmt_c(csB, "SR", 3 if "{}" in colB else 1))
        for c in rawB:
            if c: prov("c", name + " (train K<=5)", c["column"], dict(SR=c["SR"], succ=c["successes"], den=c["denominator"], unverified=c["unverified"]), status=c["status"], source=c["source"],
                       machine=[HWN.get(h, h) for h in c["plan_hosts"]])
    else:
        row.append("--")
    CROWS.append(tuple(row))

# ---------------- (g) OvA seeds 0-2
G = []
for lab, key in (("Ordered (singleton X)", "OvA A (ordered singleton)"), ("Assignment (composition)", "OvA B (assignment)")):
    row = [lab]
    for k in ("K<=3", "K=4,5"):
        cs = [cell(f"{key} s{s}", k) for s in (0, 1, 2)]
        ok = all(c and c["status"] == "DONE" and c["unverified"] == 0 for c in cs)
        if not ok: PEND.append(f"(g) {lab} {k}: not all seeds fully verified")
        sr = [c["SR"] for c in cs if c]; tt = [c["median_planning_s"] for c in cs if c and c["median_planning_s"] is not None]
        lt = [c["median_total_latency_s"] for c in cs if c and c.get("median_total_latency_s") is not None]
        row += [f"{sum(sr)/len(sr):.1f} [{min(sr):.1f}--{max(sr):.1f}]", f"{sum(tt)/len(tt):.1f}" if tt else "--", f"{sum(lt)/len(lt):.1f}" if lt else "--"]
        for c in cs:
            prov("g", lab, f"{k} {c['column']}", dict(SR=c["SR"], succ=c["successes"], den=c["denominator"], unverified=c["unverified"], med_time_to_plan_s=c["median_planning_s"],
                 med_total_latency_s=c.get("median_total_latency_s")), status=c["status"], machine=[HWN.get(h, h) for h in c["plan_hosts"]], cohort=c["cohort"],
                 scoring="matched OvA scoring (frozen LEGOLAS models; unbatched within this experiment)", verification="R11_EXT_12 with the plan's own bounds (A singleton, B DP chunks)",
                 checkpoint="R10 freeze (R12_ORDERED_VS_ASSIGNMENT_FREEZE.json)", concurrency="Blackwell queue; DISCO B_P2 dev-VAL co-load until ~10:00 IST (s1/s2 rows)")
    G.append(row)

# ---------------- LaTeX
T = ["% TABLE_I.tex -- generated by final/assemble.py (" + time.strftime("%Y-%m-%d %H:%MZ", time.gmtime()) + "); provenance: final/TABLE_I_PROVENANCE.json",
     "\\begin{table*}[t]\\centering\\footnotesize", "\\caption{Table I. Dataset, ablations, baselines, feasibility, termination/composition, time budget, and ordered vs.\\ assignment search. "
     "Unless stated, SR = physically verified success (R11\\_EXT\\_12: execution, endpoint target feasibility, continuous replay) on K$\\le$3 = TEST\\_SHORT corrective (241) and "
     "K=4,5 = BENCH\\_COMP (99). pend.\\ = not yet available (no value is extrapolated).}", "\\label{tab:main}",
     "\\textbf{(a) Dataset (LEGOLAS\\_FINAL\\_v1; scene counts, 2D/3D).} " + "; ".join(f"{p} {a}/{b}" for p, a, b in A) +
     f". 3D comparison subsets: TEST\\_SHORT K0/K1/K2/K3/NONE = {'/'.join(str(KD['TEST_SHORT'][x]) for x in ('K0','K1','K2','K3','NONE'))}; "
     f"BENCH\\_COMP L4/L5 = {KD['BENCH_COMP']['L4']}/{KD['BENCH_COMP']['L5']}. Full dataset counts and comparison subsets are distinct.\\\\[4pt]",
     "\\textbf{(b) Matched component ablations (TEST\\_SHORT corrective; fixed budget, R10).}\\\\", "\\begin{tabular}{lrr}\\toprule Arm & 3D (241) & 2D (398) \\\\ \\midrule"]
for lab, _ in ARMS:
    v3 = next(x for x in B if x[0] == lab and x[1] == "3d"); v2 = next(x for x in B if x[0] == lab and x[1] == "2d")
    T.append(f"{lab} & {100*v3[2]/v3[3]:.1f} & {100*v2[2]/v2[3]:.1f} \\\\")
T += ["\\bottomrule\\end{tabular}\\\\[4pt]",
      "\\textbf{(c) 3D rearrangement baselines.} SR \\% (Med.\\ planning s / mean online MP calls / mean physics queries per scene).\\\\",
      "\\begin{tabular}{llrrrr rrrr r}\\toprule Method & Train & \\multicolumn{4}{c}{K$\\le$3 (241)} & \\multicolumn{4}{c}{K=4,5 (99)} & K$\\le$5-trained \\\\",
      " & & SR & Med. & MP & Phys. & SR & Med. & MP & Phys. & SR K=4,5 \\\\ \\midrule"]
for r in CROWS: T.append(" & ".join(str(x) for x in r) + " \\\\")
T += ["\\bottomrule\\end{tabular}\\\\[4pt]", "\\textbf{(d) 3D target feasibility (TEST\\_FEAS\\_3D, 319 certified; threshold 0.5; no retraining).}\\\\",
      "\\begin{tabular}{lrrr}\\toprule Method & TPR & TNR & AUROC \\\\ \\midrule"]
for lab, tpr, tnr, au, ci in D: T.append(f"{lab} & {tpr:.3f} & {tnr:.3f} & {au:.3f} \\\\")
T += ["\\bottomrule\\end{tabular}\\\\[4pt]"]
# (f) from kgt3/r13/FINAL_panel_f.json
PF = R13.get("FINAL_panel_f")
if PF:
    pts = [("t5", "5"), ("t10", "10"), ("t20", "20"), ("t30", "30"), ("t60", "60"), ("t180", "180"), ("final", "300")]
    T.append(f"\\textbf{{(f) GA vs.\\ MCTS time budget ({PF['cohort']}, seed {PF['seed']}, {PF['scoring']} scoring, {PF['host']}).}} Verified successes by budget checkpoint (s); "
             "checkpoint results are the plan published by that time (no retrospective selection).\\\\")
    T.append("\\begin{tabular}{l" + "r" * len(pts) + "rrrr}\\toprule Planner & " + " & ".join(b for _, b in pts) + " & Med. s & Mean s & Assign. evals & Evals/s \\\\ \\midrule")
    for arm in ("GA", "MCTS"):
        a = PF["arms"][arm]; sc = a["success_by_checkpoint[verified, fail_or_none, unverified]"]
        unv = sc["final"][2]
        if unv: PEND.append(f"(f) {arm}: {unv} plan(s) unverified at final")
        T.append(f"{arm} & " + " & ".join(str(sc[t][0]) for t, _ in pts) + f" & {a['wall_median_s']:.1f} & {a['wall_mean_s']:.1f} & {a['assignment_evals_sum']} & {a['assign_evals_per_s']:.1f} \\\\")
        prov("f", arm, "success_by_checkpoint", sc, source=PF["source"], cohort=PF["cohort"], seed=PF["seed"], scoring=PF["scoring"], machine=PF["host"], concurrency=PF["concurrency"],
             termination=a.get("termination"), checkpoint_consistency=a.get("checkpoint_consistency"), verification="R11_EXT_12 per checkpoint plan", unverified_final=unv)
    T.append("\\bottomrule\\end{tabular}\\\\[4pt]")
CE = R13.get("FINAL_c_e")
if CE:
    T.append("\\textbf{(e) Termination and composition (matched batched evaluation, " + CE["provenance"]["host"] + ", " + CE["provenance"]["concurrency"].split(",")[0] + ").} "
             "SR \\% conservative (unverified counted as failure), median planning wall s, median time the returned plan was found s.\\\\")
    T.append("\\begin{tabular}{l rrr rrr}\\toprule & \\multicolumn{3}{c}{K$\\le$3 (241)} & \\multicolumn{3}{c}{K=4,5 (99)} \\\\ Arm & SR & Med. & T$_{found}$ & SR & Med. & T$_{found}$ \\\\ \\midrule")
    for arm, lab in (("GA-MCTS-ADAPT", "MCTS, adaptive stop ($\\tau$=0.8)"), ("GA-MCTS", "MCTS, full budget"), ("REC-PERM", "Recursive (REC-PERM)")):
        r = [lab]
        for key in ("TEST_SHORT_241", "BENCH_COMP_99"):
            x = CE["cells"][arm][key]; fl = f"$^\\dagger$({x['unverified']})" if x.get("unverified") else ""
            if x.get("unverified"): PEND.append(f"(e) {arm} {key}: {x['unverified']} unverified in FINAL_c_e")
            r += [f"{x['SR_pct_conservative']:.1f}{fl}", f"{x['planning_wall_median_s']:.1f}", f"{x['t_returned_plan_found_median_s']:.2f}"]
            prov("e", lab, key, x, source="kgt3/r13/FINAL_c_e.json", **{kk: CE["provenance"].get(kk) for kk in ("run", "scoring", "host", "concurrency", "policy", "config", "verification")})
        T.append(" & ".join(r) + " \\\\")
    T.append("\\bottomrule\\end{tabular}\\\\[4pt]")
for pn, key, title in (() if CE else (("e", "FINAL_E", "Termination and composition (matched batched evaluation)"),)):
    T.append(f"\\textbf{{({pn}) {title}.}} " + ("see final/TABLE_I\\_{}.tex (R13)".format(pn) if key in R13 else "pend.\\ (R13 final evaluation)") + "\\\\[4pt]")
    if key not in R13: PEND.append(f"({pn}) awaiting kgt3/r13/{key}.json")
T += ["\\textbf{(g) Ordered (singleton X) vs.\\ assignment (multi-action composition) MCTS, frozen models, 300 s, seeds 0--2.} SR mean [min--max]; "
      "T$_{plan}$ = median time at which the returned plan was first found; T$_{tot}$ = median total planning latency (s; seed mean). "
      "Two complete approaches are compared (search representation and scoring change together); chunking and unordered search are not isolated.\\\\",
      "\\begin{tabular}{l rrr rrr}\\toprule & \\multicolumn{3}{c}{K$\\le$3 (241)} & \\multicolumn{3}{c}{K=4,5 (99)} \\\\ Variant & SR & T$_{plan}$ & T$_{tot}$ & SR & T$_{plan}$ & T$_{tot}$ \\\\ \\midrule"]
for r in G: T.append(" & ".join(r) + " \\\\")
XA = json.load(open(H / "ordered_vs_assign/EXEC_ACTUAL_SUMMARY.json")) if (H / "ordered_vs_assign/EXEC_ACTUAL_SUMMARY.json").exists() else None
if XA:
    g = XA["groups"]; ea = lambda K, a: (g.get(K, {}).get(a, {}).get("sim_total_s") or {}).get("median")  # noqa: E731
    rs = lambda K, a: (g.get(K, {}).get(a, {}).get("resets") or {}).get("median")  # noqa: E731
    pd = g["ALL"]["paired_A_minus_B_sim_s"]
    T.append("\\midrule\\multicolumn{7}{l}{Physical execution (MuJoCo sim clock, verifier replay and controller; verified-successful plans, all seeds; separate from planning): median "
             f"A {ea('ALL','A')} s vs.\\ B {ea('ALL','B')} s (resets {rs('ALL','A')} vs.\\ {rs('ALL','B')}); paired A$-$B {pd['mean']} s [{pd['ci95'][0]}, {pd['ci95'][1]}] (n={pd['n']}); "
             f"K1/K2/K3 A {ea('K1','A')}/{ea('K2','A')}/{ea('K3','A')}, B {ea('K1','B')}/{ea('K2','B')}/{ea('K3','B')}; L4/L5 A {ea('L4','A')}/{ea('L5','A')}, B {ea('L4','B')}/{ea('L5','B')}.}} \\\\")
    prov("g", "execution time (actual)", "median sim_total_s", {k: {a: v[a]["sim_total_s"] for a in "AB"} for k, v in g.items()},
         source="Blackwell ~/r12/ova/exec/EXEC_ACTUAL_SUMMARY.json (copied to ordered_vs_assign/); exec_actual.py, MuJoCo sim clock",
         flagged_verified_but_exec_failed=len(XA.get("flag_verified_but_execution_failed", [])))
EX = json.load(open(H / "ordered_vs_assign/EXEC_TIME_SUMMARY.json")) if (H / "ordered_vs_assign/EXEC_TIME_SUMMARY.json").exists() else None
if EX:                                                                     # kinematic estimate: diagnostic provenance only (not in the table)
    g = EX["groups"]
    prov("g", "execution time (kinematic estimate, diagnostic)", "median exec_s", {k: {a: v[a]["exec_s"] for a in v if isinstance(v[a], dict) and "exec_s" in v[a]} for k, v in g.items()},
         source="Blackwell ~/r12/ova/exec/EXEC_TIME_SUMMARY.json; superseded in the table by EXEC_ACTUAL", contract=EX.get("contract"))
T += ["\\bottomrule\\end{tabular}",
      "\\par\\smallskip\\raggedright Footnotes: Analytical planners (no training) and NOR/DISCO use a 300 CPU-s per-scene budget (single thread); REAP uses a 300 s wall limit; "
      "Ours/OvA use a 300 s wall budget on a GPU host. Budgets are therefore not identical in semantics, and hosts differ "
      "(gvlab2 TR 7960X, gvlab Xeon Gold 5317, Blackwell Core Ultra 9 285K, laptop Ryzen 9 8940HX; plan/label parity checked). "
      "No strict latency-superiority claim is made across hosts or protocols. MP/physics columns count online queries during planning only; final physical verification is excluded. "
      "Learned baselines: K$\\le$3-trained (REAP 12h, DISCO A\\_P2, NOR A) vs.\\ K$\\le$5-trained (REAP c03500, DISCO B\\_P2 by the pre-stated round-3 rule, NOR B); "
      "seeds are aggregated as mean $\\pm$ sd over seeds 0--2 by the pre-registered policy (no best-seed selection); $^\\ddagger$ = not all seeds complete. "
      "(b) uses the fixed-budget R10 planner (81.7), not the adaptive one.", "\\end{table*}"]
F.mkdir(exist_ok=True); (F / "TABLE_I.tex").write_text("\n".join(T) + "\n")
json.dump(dict(generated_utc=time.strftime("%FT%TZ", time.gmtime()), pending=PEND, cells=PROV), open(F / "TABLE_I_PROVENANCE.json", "w"), indent=1)
print(len(PROV), "provenance cells;", len(PEND), "pending:"); [print(" -", p) for p in PEND]
