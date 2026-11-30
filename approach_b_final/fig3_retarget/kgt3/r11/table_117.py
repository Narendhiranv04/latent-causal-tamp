#!/usr/bin/env python3
"""R11 Table I(b): all methods on the SAME 117 long roots (BENCH_COMP 99 + fresh long 18), verified success under R11_EXT_12.
Registries only: ours from sealed MIXED_RESULTS.json / FRESH_RESULTS.json per_root outcomes; baselines from the audit's AGG_117.json
(origin/naren/r11-baseline-audit).  Columns: (1) original adapters, (2) corrected / variable-H without retraining, (3) Exp B retrained on 79 independent K4/K5 TRAIN roots (BASELINE_AUDIT_REPORT.md section 8).
    python3 table_117.py MIXED_RESULTS.json FRESH_RESULTS.json AGG_117.json roots_117.json OUTDIR"""
import json, math, statistics, sys
from pathlib import Path

OURS = ["GA-MCTS", "GA-MCTS-ADAPT", "REC-A1", "REC-PERM", "REC-CAL"]
# baseline -> (name, AGG key, column-1 source, column-2 label, CPU-s per root)
# CPU-s: analytical = corrected-rerun planning CPU-h / 117 (BASELINE_AUDIT_REPORT.md section 5); REAP = 25,439 CPU-s / 99 (section 7);
# DISCO / NOR = CPU inference, ms-s, no simulator calls (section 7).
BL = [("E-M4M", "em4m", "corr. cap 12", "%.0f" % (9.0 * 3600 / 117)), ("MO-SeGMan", "mosegman", "corr. cap 12", "%.0f" % (7.0 * 3600 / 117)),
      ("MS-MCTS", "msmcts", "corr. cap 12", "%.0f" % (7.4 * 3600 / 117)), ("REAP (native var.-len.)", "reap", "native", "~257"),
      ("DISCO-Grid s0", "disco_s0", "Exp A H=12", "<1"), ("DISCO-Grid s1", "disco_s1", "Exp A H=12", "<1"),
      ("DISCO-Grid s2", "disco_s2", "Exp A H=12", "<1"), ("NOR-Grid", "nor", "Exp A H=12", "<1")]


def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0, c - h), 3), round(min(1, c + h), 3))


def cell(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} [{lo:.2f}, {hi:.2f}]"


def main(mixed, fresh, agg, roots, od):
    M = json.loads(Path(mixed).read_text())["per_root"]
    F = {}
    for R in json.loads(Path(fresh).read_text()).values():
        F.update(R["per_root"])
    A = json.loads(Path(agg).read_text()); RT = json.loads(Path(roots).read_text())
    sets = {"comp99": [(r, M[r]) for r in RT["comp99"]], "fresh18": [(r, F[r]) for r in RT["fresh18"]]}
    assert len(sets["comp99"]) == 99 and len(sets["fresh18"]) == 18
    out = {"ours": {}, "baselines": {}}
    rows = ["| Method | Column | comp99 | fresh18 | all 117 | CPU-s / root | GPU-process wall s / root (mean / median) |", "|---|---|---|---|---|---|---|"]
    for a in OURS:
        res = {}
        for s, L in sets.items():
            res[s] = sum(v[a]["o"] for _, v in L), len(L)
        k = res["comp99"][0] + res["fresh18"][0]
        w = [v[a]["wall"] for L in sets.values() for _, v in L if v[a].get("wall") is not None]
        out["ours"][a] = {"comp99": res["comp99"], "fresh18": res["fresh18"], "all117": (k, 117), "wilson117": wilson(k, 117),
                          "wall_mean": round(statistics.mean(w), 1), "wall_median": round(statistics.median(w), 1)}
        rows.append(f"| {a} (ours) | — | {cell(*res['comp99'])} | {cell(*res['fresh18'])} | {cell(k, 117)} | ledger only | "
                    f"{out['ours'][a]['wall_mean']} / {out['ours'][a]['wall_median']} |")
    for name, key, lab2, cpu in BL:
        B = A.get(key, {})
        for col, tag, lab in (("1 original (INVALID D1)" if key in ("em4m", "mosegman", "msmcts") else "1 original (H=3, our restriction)", "original", "orig"),
                              (f"2 {lab2}", "corrected", lab2)):
            c, f_, t = (B.get(f"{tag}|{s}") for s in ("comp99", "fresh_long18", "all117"))
            if not c:
                continue
            if key == "reap" and tag == "original":
                rows.append(f"| {name} | 1 original | {cell(c['succ'], c['n'])} | not converted (D3) | — | {cpu} | CPU only |"); continue
            out["baselines"][f"{key}|{tag}"] = {s: (x["succ"], x["n"]) for s, x in (("comp99", c), ("fresh18", f_), ("all117", t))}
            rows.append(f"| {name} | {col} | {cell(c['succ'], c['n'])} | {cell(f_['succ'], f_['n'])} | {cell(t['succ'], t['n'])} | {cpu} | CPU only |")
        if key in ("disco_s0", "disco_s1", "disco_s2", "nor", "reap"):
            kb = {"disco_s0": "disco_expB_s0", "disco_s1": "disco_expB_s1", "disco_s2": "disco_expB_s2", "nor": "nor_expB_s0", "reap": "reap_expB"}[key]
            keys = [kb] + (["nor_expB_s1", "nor_expB_s2"] if key == "nor" else [])
            for k2 in keys:
                E = A.get(k2, {})
                c, f_, t = (E.get(f"corrected|{s}") for s in ("comp99", "fresh_long18", "all117"))
                lab3 = "3 Exp B retrained (+79 K4/K5 TRAIN roots, H=12)" + (f" s{k2[-1]}" if key == "nor" else "") + (" [Q-only fine-tune; harness control 28/117]" if key == "reap" else "")
                if not c:
                    rows.append(f"| {name} | {lab3} | pending | pending | pending | — | — |"); continue
                out["baselines"][f"{k2}|expB"] = {s: (x["succ"], x["n"]) for s, x in (("comp99", c), ("fresh18", f_), ("all117", t))}
                rows.append(f"| {name} | {lab3} | {cell(c['succ'], c['n'])} | {cell(f_['succ'], f_['n'])} | {cell(t['succ'], t['n'])} | {cpu} | CPU only |")
    note = ("Verified success under the same R11_EXT_12 evaluator (X + endpoint Y + continuous replay) on the same 117 long roots. "
            "Ours: sealed MIXED / FRESH per-root outcomes (GPU planning process + CPU; per-root CPU-s not instrumented, aggregate in "
            "out/resources_a3.jsonl). Analytical baselines: 300 CPU-s budget, one core, physics included. Column 1 analytical = INVALID (D1: "
            "inherited disco_grid/data.py:214 length_gt_3 made the declared cap 12 an effective cap 3). DISCO / NOR column 1 = H = 3, a "
            "restriction of OUR adaptation (not native); column 2 = frozen K<=3 checkpoints with H = 12 inference (Exp A, no retraining). "
            "fresh18 = 6 AUDIT + 12 TEST long roots. Column 3 = Exp B: DISCO one depth-6 collection round + unchanged distillation (succonly arm), "
            "NOR depth-6 relabel + retrain, REAP one 3 h fine-tune; training set 79 roots (40 new + 39 inventory incl. 11 STOP_DEV), family-disjoint from all evaluation sets.")
    od = Path(od); od.mkdir(parents=True, exist_ok=True)
    (od / "TABLE_I_b_117.md").write_text("# Table I(b): same 117 long roots\n\n" + "\n".join(rows) + "\n\n" + note + "\n")
    (od / "TABLE_I_b_117.json").write_text(json.dumps(out, indent=1))
    print("\n".join(rows))


if __name__ == "__main__":
    main(*sys.argv[1:6])
