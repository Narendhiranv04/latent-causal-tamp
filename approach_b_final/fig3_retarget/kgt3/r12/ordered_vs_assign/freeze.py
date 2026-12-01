#!/usr/bin/env python3
"""Write R12_ORDERED_VS_ASSIGNMENT_FREEZE.json (BEFORE any benchmark job): code + config + checkpoint + roster hashes and the protocol.
    python freeze.py OUT.json ROSTER_SHAS.json GATES.json"""
import hashlib, json, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent.parent
sys.path[:0] = [str(HERE), str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(KG / "r11"))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


FILES = [HERE / f for f in ("ordered_mcts.py", "ova.py", "g2env.sh", "mkjobs.py", "analyze.py", "tests/test_ordered_mcts.py")] + \
    [KG / "mcts_poc/mcts_ga.py", KG / "compose.py", KG / "planners.py", KG.parent / "views.py", KG / "r11/hcap.py", KG / "r11/pwfix.py", KG / "r11/trace.py",
     KG / "r11/pilot.py", KG / "r11/phys_ext.py", KG.parent / "models.py", KG / "reports/r10/comp_configs/main.json"]


def main(out, rosters, gates):
    import mcts_ga as MG
    import ova
    g = json.loads(Path(gates).read_text())
    fr = {
        "experiment": "R12 ordered (Variant A) vs assignment (Variant B) MCTS", "utc": time.strftime("%FT%TZ", time.gmtime()),
        "git_head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip(),
        "files_sha256": {str(p.relative_to(KG.parent.parent)): sha(p) for p in FILES},
        "checkpoints_sha256": {"X/Y (R7:3d_G1_hi_base_s2)": "d601b07de6aba9f1ad8a27bf87d7b159f30e13840b4c2f9e549a626beb23c4a6",
                               "cVAE (q2init_all_s1)": "4ea33f79fde1b7c4170e2b00004975c2fe2bc4d7008c0ef8ee58fe192da72469",
                               "base (D_s2)": "d9f482ef2921a8eef0851f261f76953312aa466bd5843ea52a376d9af93a5059", "load_assertion": "R10_STRICT=1"},
        "mcts_config_both_arms": {**MG.MCFG, **ova.MCFG}, "seeds": [0, 1, 2], "H_max": 12, "H_eff": "min(H_max, eligible movers, vacant legal non-goal cells)",
        "horizon_s": 300, "select_reserve_s": 5.0, "checkpoints_s": [1, 2, 5, 10, 20, 30, 60, 120, 180, 300],
        "anytime": "incumbents are exact truncations of ONE trace per (root, arm, seed) (timestamped sink); verified points = time grid + final",
        "arms": {"A-ORDERED": "ordered_mcts.OSearch: ordered nodes, append-only expansion, E = sum_j -log pX_singleton(a_j | S~_{<j}, q_ref) - log Y_global(endpoint); "
                              "partition [1]*m; guidance = Y prior + SINGLETON pX at S0 (B uses ordered-pair pX at S0) + cVAE rank + Gumbel",
                 "B-ASSIGN": "mcts_poc.mcts_ga.Search unchanged (canonical unordered assignments; m <= 3 exact joint p11 over all orders; m > 3 exact chunk "
                             "subset DP (has_multi, chunks <= 3) for m <= 8 and the declared hcap beam DP above; R11 pwfix)"},
        "shared": ["frozen cVAE S1 top-4 proposal pool (prop_GA = S1) and its legality filter (mcts_ga.domain)", "grammar: move-once, distinct initially-vacant destinations, target never moved",
                   "UCT c = 0.2, PW (pw_k 2, alpha 0.5) + all-children-done unstick, batch 32, virtual visits, reward exp(-E), same seed derivation",
                   "planners.plan deadline + production NOOP gate + argmin ckey selection", "no adaptive stopping", "no oracle K / witness / labels"],
        "fallback": "DISABLED in both arms (planners.plan floor = None): the production K <= 3 floor (r53.floor_fn, rank.b0 F0 scorer) is not run and not a candidate. "
                    "Production LEGOLAS (R11 GA-MCTS with floor, Blackwell) is kept as a separate reference row only (not protocol-identical: floor + host).",
        "pre_search_noop_gate": "both arms: p_noop(S0) >= 0.5 -> NOOP without search (planners.select returns NOOP independently of candidates; compute saving only)",
        "verification": "R11_EXT_12 (kgt3/r11/phys_ext.py, unchanged physical3d.job): X_CHUNKED with the plan's own reset bounds (A: q_ref after every relocation), "
                        "endpoint Y, continuous replay; SUCCESS iff X = Y = replay = 1; exact-key reuse of earlier R11_EXT_12 records only",
        "hosts": {"benchmark planning + timing + verification": "gvlab2 (RTX 5090, single-thread queue lanes, thermally gated; lane/concurrency logged)",
                  "implementation gates": "Blackwell CPUs 20-23 + GPU share (DEV / VAL roots only)"},
        "cohorts_3d": {"comp99": "BENCH_COMP_3D (L4 68, L5 31)", "fresh18L": "R11 fresh long (L4 12, L5 6)", "test370": "TEST_SHORT_3D", "bench395": "BENCH_SHORT_3D",
                       "fresh100S": "R11 fresh short (AUDIT + TEST)"},
        "roster_sha256": json.loads(Path(rosters).read_text()),
        "excluded": ["21 new R12 roots and any sealed R12 test set", "no scene generation"],
        "gates": {k: v["pass"] for k, v in g.items() if k.startswith("G")}, "gates_all_pass": g.get("ALL_PASS"),
    }
    Path(out).write_text(json.dumps(fr, indent=1))
    print(sha(out))


if __name__ == "__main__":
    main(*sys.argv[1:4])
