#!/usr/bin/env python3
"""R11 A3 manuscript tables + figures from registry JSONs (MIXED_RESULTS.json; optional FRESH_RESULTS.json).  No hand-copied numbers.
    python3 tables_figs.py MIXED_RESULTS.json OUTDIR [FRESH_RESULTS.json]"""
import json, sys
from pathlib import Path

ORDER = ["GA-MCTS", "GA-MCTS-ADAPT", "GA-MCTS+G-CAL", "GA-MCTS+G-SHORT", "REC-A1", "REC-A1+G-CAL", "REC-PERM", "REC-PERM+G-CAL", "REC-CAL",
         "BL:reap", "BL:em4m_fix", "BL:mosegman_fix", "BL:msmcts_fix", "BL:em4m", "BL:msmcts", "BL:disco_s0", "BL:mosegman", "BL:nor"]
NAME = {"GA-MCTS": "GA-MCTS (budget-only, 300 s)", "GA-MCTS-ADAPT": "GA-MCTS-ADAPT (online, G-CAL)", "GA-MCTS+G-CAL": "GA-MCTS + G-CAL (same path)",
        "GA-MCTS+G-SHORT": "GA-MCTS + G-SHORT (short-only, same path)", "REC-A1": "REC-A1 ($\\Delta Y\\ge.10$)", "REC-A1+G-CAL": "REC-A1 + G-CAL (same path)",
        "REC-PERM": "REC-PERM (no $\\Delta Y$ gate)", "REC-PERM+G-CAL": "REC-PERM + G-CAL (same path)", "REC-CAL": "REC-CAL (online)", "BL:reap": "REAP",
        "BL:em4m_fix": "E-M4M (corrected, K$\\le$12)", "BL:mosegman_fix": "MO-SeGMan (corrected, K$\\le$12)", "BL:msmcts_fix": "MS-MCTS (corrected, K$\\le$12)", "BL:em4m": "E-M4M (300 CPU-s)", "BL:msmcts": "MS-MCTS (300 CPU-s)", "BL:disco_s0": "DISCO-Grid", "BL:mosegman": "MO-SeGMan (300 CPU-s)", "BL:nor": "NOR-Grid"}


def table(R, strata, label, caption):
    A = R["arms"]
    cols = [s for s in strata if any(s in A[a]["by_stratum"] for a in A)]
    L = ["\\begin{table}[t]", "\\centering", f"\\caption{{{caption}}}", f"\\label{{{label}}}", "\\small",
         "\\begin{tabular}{l" + "r" * (len(cols) + 3) + "}", "\\toprule",
         "Method & " + " & ".join(cols) + " & Corrective & 95\\% CI & mean wall (s)\\\\", "\\midrule"]
    for a in ORDER:
        if a not in A:
            continue
        v = A[a]; c = v["corrective"]
        cells = [f"{v['by_stratum'][s]['succ']}/{v['by_stratum'][s]['n']}" if s in v["by_stratum"] else "--" for s in cols]
        w = v.get("wall_s", {}).get("mean")
        L.append(f"{NAME.get(a, a)} & " + " & ".join(cells) + f" & {c['succ']}/{c['n']} & [{c['wilson'][0]:.2f}, {c['wilson'][1]:.2f}] & {w if w is not None else '--'}\\\\")
    L += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
    return "\n".join(L)


def figs(R, od, tag):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    A = R["arms"]
    ours = [a for a in ("GA-MCTS", "GA-MCTS-ADAPT", "REC-A1", "REC-PERM", "REC-CAL") if a in A]
    fig, ax = plt.subplots(figsize=(5, 3.4))
    for a in ours:
        w = A[a].get("wall_s", {}).get("mean"); c = A[a]["corrective"]
        if w is None:
            continue
        ax.errorbar(w, c["rate"], yerr=[[c["rate"] - c["wilson"][0]], [c["wilson"][1] - c["rate"]]], fmt="o", capsize=3, label=a)
    ax.set_xscale("log"); ax.set_xlabel("mean planning wall (s, log)"); ax.set_ylabel("verified success (corrective)"); ax.legend(fontsize=7); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(od / f"fig_time_success_{tag}.png", dpi=180); plt.close(fig)
    strata = sorted({s for a in A for s in A[a]["by_stratum"]})
    fig, ax = plt.subplots(figsize=(7, 3.4)); W = 0.8 / (len(ours) + 2)
    shown = ours + [b for b in ("BL:reap", "BL:em4m") if b in A]
    for i, a in enumerate(shown):
        ys = [A[a]["by_stratum"].get(s, {}).get("rate") or 0 for s in strata]
        ax.bar([j + i * W for j in range(len(strata))], ys, W, label=a)
    ax.set_xticks([j + 0.4 for j in range(len(strata))]); ax.set_xticklabels(strata); ax.set_ylabel("success rate"); ax.legend(fontsize=6, ncol=2); ax.grid(axis="y", alpha=.3)
    fig.tight_layout(); fig.savefig(od / f"fig_by_stratum_{tag}.png", dpi=180); plt.close(fig)


def main(mixed, od, fresh=None):
    od = Path(od); od.mkdir(parents=True, exist_ok=True)
    M = json.loads(Path(mixed).read_text())
    T = [table(M, ["K0", "K1", "K2", "K3", "L4", "L5", "NONE"], "tab:r11-mixed",
               "MIXED-469 (dev-exposed fixed benchmark): verified success under the common R11\\_EXT\\_12 evaluator. K0 counts NOOP or verified repair; NONE counts verified repairs found (historical $\\le$3 no-witness, not certified infeasible). Corrective = K1--K3 + L$_{ref}$ 4/5 (n = 340).")]
    P = M["paired_corrective"]
    T.append("% paired (corrective, exact sign test): " + "; ".join(f"{k}: +{v['gain']}/-{v['loss']} ({v['diff_pp']} pp, p={v['p_sign']:.3g})" for k, v in P.items()))
    figs(M, od, "mixed")
    if fresh:
        F = json.loads(Path(fresh).read_text())
        for split, Fr in F.items():
            T.append(table(Fr, ["K0", "K1", "K2", "K3", "L4", "L5", "NONE"], f"tab:r11-fresh-{split.lower()}",
                           f"Fresh independent cohort, {split} (frozen policies; no tuning). Small n: wide CIs."))
            figs(Fr, od, f"fresh_{split.lower()}")
    (od / "R11_MANUSCRIPT_TABLES.tex").write_text("\n\n".join(T) + "\n")
    print("wrote", od)


if __name__ == "__main__":
    main(*sys.argv[1:4])
