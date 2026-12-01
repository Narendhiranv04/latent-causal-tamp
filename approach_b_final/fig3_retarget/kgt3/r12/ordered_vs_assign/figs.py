#!/usr/bin/env python3
"""Figures for the R12 ordered-vs-assignment comparison from PER_SCENE.jsonl / SUMMARY.json (analyze.py) and the public rows.
    python figs.py ANALYSIS_DIR FIG_DIR PUBLIC1.jsonl[,PUBLIC2...]
F1 success vs planning budget, F2 success by reference length, F3 search nodes vs neural evaluation cost, F4 planning-time distributions,
F5 failure types, F6 representative scenes where B succeeds and A fails (B's selected execution order shown), F7 scenes where A succeeds
earlier than B (examples favourable to each method)."""
import collections, json, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TIMES = ("t1", "t2", "t5", "t10", "t20", "t30", "t60", "t120", "t180", "t300")
TV = [int(t[1:]) for t in TIMES]
COR = ("K1", "K2", "K3", "L4", "L5")
COL = {"A-ORDERED": "#c0392b", "B-ASSIGN": "#2471a3"}
LAB = {"A-ORDERED": "A: ordered MCTS, singleton X/Y", "B-ASSIGN": "B: assignment MCTS, multi-action (LEGOLAS)"}


def main(ad, fd, pubs):
    ad, fd = Path(ad), Path(fd); fd.mkdir(parents=True, exist_ok=True)
    R = [json.loads(l) for l in open(ad / "PER_SCENE.jsonl")]
    rows = {}
    for p in pubs.split(","):
        for l in open(p):
            r = json.loads(l); rows[r["root_id"]] = r
    cohorts = sorted({r["cohort"] for r in R})
    seeds = sorted({r["seed"] for r in R})
    ok = lambda r, a, t: bool((r["arms"][a]["points"].get(t) or {}).get("success"))  # noqa: E731

    # F1
    fig, axs = plt.subplots(1, len(cohorts), figsize=(4.2 * len(cohorts), 3.4), squeeze=False)
    for ax, c in zip(axs[0], cohorts):
        for a in COL:
            for s in seeds:
                X = [r for r in R if r["cohort"] == c and r["seed"] == s and r["stratum"] in COR]
                if X:
                    ax.plot(TV, [100 * sum(ok(r, a, t) for r in X) / len(X) for t in TIMES], "-o", ms=3, color=COL[a], alpha=1.0 if s == 0 else 0.45,
                            label=f"{LAB[a].split(':')[0]} seed {s}")
        n = len({r['root_id'] for r in R if r['cohort'] == c and r['stratum'] in COR})
        ax.set_xscale("log"); ax.set_xticks(TV); ax.set_xticklabels(TV, fontsize=7); ax.set_title(f"{c} (corrective n={n})", fontsize=9)
        ax.set_xlabel("planning budget (s)"); ax.set_ylabel("verified success (%)"); ax.grid(alpha=.3)
    axs[0][0].legend(fontsize=6)
    fig.tight_layout(); fig.savefig(fd / "F1_success_vs_budget.png", dpi=150); plt.close(fig)

    # F2
    S0 = [r for r in R if r["seed"] == 0]
    strata = [s for s in ("K1", "K2", "K3", "L4", "L5") if any(r["stratum"] == s for r in S0)]
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    for i, a in enumerate(COL):
        v = []
        for s in strata:
            X = [r for r in S0 if r["stratum"] == s]
            v.append(100 * sum(ok(r, a, "final") for r in X) / len(X))
        ax.bar([j + 0.38 * i for j in range(len(strata))], v, 0.38, color=COL[a], label=LAB[a])
    ax.set_xticks([j + 0.19 for j in range(len(strata))])
    ax.set_xticklabels([f"{s}\n(n={sum(r['stratum'] == s for r in S0)})" for s in strata], fontsize=8)
    ax.set_ylabel("verified success at 300 s (%)"); ax.set_title("Seed 0, all 3D cohorts pooled (descriptive)", fontsize=9); ax.legend(fontsize=7); ax.grid(axis="y", alpha=.3)
    fig.tight_layout(); fig.savefig(fd / "F2_success_by_reference_length.png", dpi=150); plt.close(fig)

    # F3
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.6))
    for a in COL:
        X = [r["arms"][a] for r in S0 if not r["arms"][a]["search_skipped"] and r["arms"][a]["nodes"]]
        axs[0].scatter([x["nodes"] for x in X], [(x["counters"] or {}).get("x_unique", 0) + (x["counters"] or {}).get("y_unique", 0) for x in X], s=6, alpha=.5, color=COL[a], label=LAB[a])
        axs[1].scatter([x["nodes"] for x in X], [x["neural_eval_s"] or 0 for x in X], s=6, alpha=.5, color=COL[a])
    for ax, yl in zip(axs, ("unique X + Y neural readouts", "neural evaluation time (s)")):
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("expanded MCTS nodes"); ax.set_ylabel(yl); ax.grid(alpha=.3)
    axs[0].legend(fontsize=6); fig.tight_layout(); fig.savefig(fd / "F3_nodes_vs_neural_cost.png", dpi=150); plt.close(fig)

    # F4
    fig, ax = plt.subplots(figsize=(6, 3.4))
    for a in COL:
        w = sorted(r["arms"][a]["wall_s"] for r in S0 if not r["arms"][a]["search_skipped"])
        if w:
            ax.plot(w, [100 * (i + 1) / len(w) for i in range(len(w))], color=COL[a], label=LAB[a])
    ax.set_xlabel("planning wall time (s, search + selection; gvlab2 lane)"); ax.set_ylabel("cumulative % of searched roots"); ax.grid(alpha=.3); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(fd / "F4_planning_time_cdf.png", dpi=150); plt.close(fig)

    # F5
    cls = ["SUCCESS", "X_FAIL", "Y_FAIL", "REPLAY_FAIL", "ABSTAIN", "NOOP", "TIMEOUT_NO_INCUMBENT", "UNVERIFIABLE", "UNVERIFIED"]
    cc = {"SUCCESS": "#27ae60", "X_FAIL": "#e67e22", "Y_FAIL": "#8e44ad", "REPLAY_FAIL": "#f1c40f", "ABSTAIN": "#7f8c8d", "NOOP": "#bdc3c7",
          "TIMEOUT_NO_INCUMBENT": "#34495e", "UNVERIFIABLE": "#95a5a6", "UNVERIFIED": "#ecf0f1"}
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    for i, a in enumerate(COL):
        cnt = collections.Counter((r["arms"][a]["points"].get("final") or {}).get("cls", "UNVERIFIED") for r in S0 if r["stratum"] in COR)
        left = 0
        for c in cls:
            if cnt[c]:
                ax.barh(i, cnt[c], left=left, color=cc[c], label=c if i == 0 or c not in [x for x in cls[:cls.index(c)]] else None); left += cnt[c]
    ax.set_yticks([0, 1]); ax.set_yticklabels([LAB[a].split(":")[0] for a in COL]); ax.set_xlabel("corrective roots, seed 0 (300 s incumbent)")
    h, l = ax.get_legend_handles_labels(); d = dict(zip(l, h)); ax.legend(d.values(), d.keys(), fontsize=6, ncol=3, loc="lower right")
    fig.tight_layout(); fig.savefig(fd / "F5_failure_types.png", dpi=150); plt.close(fig)

    # F6 / F7 representative scenes (schematic 6 x 6 grid; arrows = relocations numbered in EXECUTION order; dashed boxes = q_ref resets)
    def draw(ax, rid, arm, r):
        row = rows[rid]; inp = row["inputs"]; c0 = inp["cells0"]; tid = int(inp["tid"])
        seq = r["arms"][arm].get("seq_final") or []
        ax.set_xlim(-0.5, 5.5); ax.set_ylim(-0.5, 5.5); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        for i in range(7):
            ax.axhline(i - 0.5, color="#ddd", lw=.5); ax.axvline(i - 0.5, color="#ddd", lw=.5)
        for o, c in enumerate(c0):
            if c is None or c < 0:
                continue
            ax.add_patch(plt.Circle((c % 6, c // 6), 0.3, color="#e74c3c" if o == tid else "#95a5a6"))
            ax.text(c % 6, c // 6, str(o), ha="center", va="center", fontsize=6, color="w")
        g = int(inp["goal_cell"]); ax.add_patch(plt.Rectangle((g % 6 - .45, g // 6 - .45), .9, .9, fill=False, ec="#e74c3c", lw=1.5, ls="--"))
        for k, (o, d) in enumerate(seq):
            s = c0[o]
            ax.annotate("", xy=(d % 6, d // 6), xytext=(s % 6, s // 6), arrowprops=dict(arrowstyle="->", color=COL[arm], lw=1.2))
            ax.text(d % 6 + .25, d // 6 + .3, str(k + 1), fontsize=7, color=COL[arm], weight="bold")
        p = r["arms"][arm]
        ax.set_title(f"{arm.split('-')[0]}: m={p['m']} part={p['partition']} -> {(p['points'].get('final') or {}).get('cls')}", fontsize=7)

    def panel(name, pick, title):
        pick = pick[:4]
        if not pick:
            fig, ax = plt.subplots(figsize=(5, 1)); ax.axis("off"); ax.text(0, .5, f"{title}: no qualifying scene in seed 0", fontsize=8)
            fig.savefig(fd / name, dpi=150); plt.close(fig); return
        fig, axs = plt.subplots(len(pick), 2, figsize=(5.2, 2.6 * len(pick)), squeeze=False)
        for (r), ax2 in zip(pick, axs):
            for a, ax in zip(COL, ax2):
                draw(ax, r["root_id"], a, r)
            ax2[0].set_ylabel(f"{r['root_id'][:26]}\n{r['cohort']} {r['stratum']}", fontsize=6)
        fig.suptitle(title, fontsize=8); fig.tight_layout(); fig.savefig(fd / name, dpi=150); plt.close(fig)
    b_only = [r for r in S0 if r["stratum"] in COR and ok(r, "B-ASSIGN", "final") and not ok(r, "A-ORDERED", "final") and r["arms"]["B-ASSIGN"]["m"] >= 2]
    b_only.sort(key=lambda r: (-r["arms"]["B-ASSIGN"]["m"], r["root_id"]))
    panel("F6_assignment_reorders_B_wins.png", b_only, "B succeeds, A fails (numbers = B's selected EXECUTION order; arrows initial -> destination)")
    first = lambda r, a: next((TV[i] for i, t in enumerate(TIMES) if ok(r, a, t)), None)  # noqa: E731
    a_fast = [r for r in S0 if r["stratum"] in COR and first(r, "A-ORDERED") and (first(r, "B-ASSIGN") is None or first(r, "A-ORDERED") < first(r, "B-ASSIGN"))]
    a_fast.sort(key=lambda r: ((first(r, "B-ASSIGN") or 999) - first(r, "A-ORDERED")), reverse=True)
    panel("F7_ordered_faster_A_wins.png", a_fast, "A succeeds at an earlier budget than B (or B fails)")
    print("figs written", sorted(p.name for p in fd.glob("*.png")))


if __name__ == "__main__":
    main(*sys.argv[1:4])
