#!/usr/bin/env python3
"""R11 full-campaign cost forecast from MEASURED pilot rates (Blackwell; no guessed ETAs) -> alternative staged envelopes.
    python forecast.py STRATIFIED_RATES.json OUT.json
Measured (pilot, Blackwell, H_max 12, GA-MCTS 300 s budget-only, 4 planning processes sharing one GPU):
  per root, short (VAL K<=3) vs long (DEV L_ref 4/5): planning wall (= GPU-process-s = CPU-s) for REC-A1, REC-PERM, GA-MCTS; distinct sealed
  checkpoint verification jobs per root (all distinct incumbents, <= 24 per arm) and the final-only count; CPU-s per verification job;
  matched local jobs (Y0 + X/YC): 15.4 jobs per traced REC root.
Generation (measured ledgers, unchanged generator): Blackwell stage-P 1.52 CPU-h per accepted K3 parent (R8B ledger, 152 attempts) — the
  R11 fresh run is reported separately as a confirmation; K3 -> roster yield 99 / 205 (R8B); derivation 86.0 CPU-h / 99 roster roots;
  cross-host average 5.9 CPU-h per long root (R8B: 496.4 worker-h + 86.0 CPU-h for 99).  Fresh short roots (K 0..3 / NONE with teacher
  labels): R10's own estimate 200 CPU-h / 1,100 roots = 0.18 CPU-h per root (not re-measured here; flagged).
Mixed-horizon baselines: 3 analytical methods at their native 300 CPU-s cap (upper bound) + REAP / DISCO / NOR (~20 GPU-s each, R10
  order of magnitude, flagged) + verification of every method's final plan at the measured job rate.
Adaptive-policy online reruns: one rerun per frozen candidate policy on CAL_AUDIT / TEST / MIXED (2 candidates; adaptive stops are <= the
  budget-only cost, so the budget-only rate is an upper bound).  Contingency 1.3x."""
from __future__ import annotations

import json, sys
from pathlib import Path

CONT = 1.3
GEN = {"stageP_cpu_h_per_K3_blackwell": 1.52, "k3_to_root": 99 / 205, "derive_cpu_h_per_root": 86.0 / 99, "long_cpu_h_cross_host": (496.4 + 86.0) / 99,
       "short_cpu_h_per_root": 200 / 1100}


def main(rates, out):
    R = json.loads(Path(rates).read_text())
    loc = R["local"]
    def per(g, final_only=False):
        x = R[g]
        plan = sum(x[a]["wall_s_mean"] for a in ("REC-A1", "REC-PERM", "GA-MCTS"))
        nj = x["verify_jobs_per_root_final_only" if final_only else "verify_jobs_per_root"]
        ver = nj * x["verify_cpu_s_mean"]
        lc = 15.4 * (loc["cpu_s_mean_Y0"] / 3 + 2 * loc["cpu_s_mean_XC"] / 3)
        return {"gpu_h": plan / 3600, "cpu_h": (plan + ver + (0 if final_only else lc)) / 3600,
                "mb": sum(x[a]["record_kb_mean"] for a in ("REC-A1", "REC-PERM", "GA-MCTS")) / 1024}
    Sh, Lo, ShF, LoF = per("short"), per("long"), per("short", True), per("long", True)
    long_gen = GEN["stageP_cpu_h_per_K3_blackwell"] / GEN["k3_to_root"] + GEN["derive_cpu_h_per_root"]
    base = {"cpu_h": (3 * 300 + 6 * 20) / 3600, "gpu_h": 3 * 20 / 3600}

    def env(name, dev_s, dev_l, cal_s, cal_l_fresh, test_s_fresh, test_l_fresh, mixed_s=370, mixed_l=99, reruns=2, note=""):
        gen = cal_l_fresh * long_gen + test_l_fresh * long_gen + test_s_fresh * GEN["short_cpu_h_per_root"]
        trace_g = (dev_s + cal_s + test_s_fresh) * Sh["gpu_h"] + (dev_l + cal_l_fresh + test_l_fresh) * Lo["gpu_h"]
        trace_c = (dev_s + cal_s + test_s_fresh) * Sh["cpu_h"] + (dev_l + cal_l_fresh + test_l_fresh) * Lo["cpu_h"]
        rer_g = reruns * ((test_s_fresh + mixed_s + cal_s // 2) * ShF["gpu_h"] + (test_l_fresh + mixed_l + cal_l_fresh // 2) * LoF["gpu_h"])
        rer_c = reruns * ((test_s_fresh + mixed_s + cal_s // 2) * ShF["cpu_h"] + (test_l_fresh + mixed_l + cal_l_fresh // 2) * LoF["cpu_h"])
        mix_g = mixed_s * ShF["gpu_h"] + mixed_l * LoF["gpu_h"] + (mixed_s + mixed_l + test_s_fresh + test_l_fresh) * base["gpu_h"]
        mix_c = mixed_s * ShF["cpu_h"] + mixed_l * LoF["cpu_h"] + (mixed_s + mixed_l + test_s_fresh + test_l_fresh) * base["cpu_h"]
        cpu, gpu = CONT * (gen + trace_c + rer_c + mix_c), CONT * (trace_g + rer_g + mix_g)
        mb = (dev_s + cal_s + test_s_fresh) * Sh["mb"] + (dev_l + cal_l_fresh + test_l_fresh) * Lo["mb"]
        return {"name": name, "note": note, "cohorts": {"STOP_DEV short (VAL bucket)": dev_s, "STOP_DEV long (DEV + optional exposed 99)": dev_l, "CAL short (VAL SELECT+AUDIT)": cal_s,
                "CAL long fresh": cal_l_fresh, "TEST_FRESH short": test_s_fresh, "TEST_FRESH long": test_l_fresh, "MIXED_FIXED_3D": mixed_s + mixed_l},
                "generation_cpu_h": round(CONT * gen, 1), "generation_cpu_h_cross_host_rate": round(CONT * ((cal_l_fresh + test_l_fresh) * GEN["long_cpu_h_cross_host"] + test_s_fresh * GEN["short_cpu_h_per_root"]), 1),
                "tracing": {"cpu_h": round(CONT * trace_c, 1), "gpu_process_h": round(CONT * trace_g, 1)}, "policy_reruns": {"cpu_h": round(CONT * rer_c, 1), "gpu_process_h": round(CONT * rer_g, 1)},
                "mixed_eval_incl_baselines": {"cpu_h": round(CONT * mix_c, 1), "gpu_process_h": round(CONT * mix_g, 1)},
                "total": {"cpu_h": round(cpu, 1), "gpu_process_h": round(gpu, 1), "cpu_h_excl_generation": round(cpu - CONT * gen, 1)},
                "disk_gb": round(1.5 * mb / 1024, 1),
                "wall_h_estimate": {"generation_16_workers": round(CONT * gen / 16, 1), "gpu_8_concurrent_processes": round(gpu / 8, 1)}}
    E = [env("C  existing data only (no generation)", 148, 119, 254, 0, 0, 0, note="calibration/audit on VAL buckets (model-selection exposed) + exposed long (DEV 20 + BENCH_COMP 99 exploratory); no independence claim; fixed-benchmark follow-up only"),
         env("A1 existing data + small fresh long TEST (30)", 148, 119, 254, 0, 60, 30, note="long-aware layer fit on exposed long; fresh TEST 30 long + 60 short gives ~+/-17 pp (long) descriptive precision; no long-specific risk certificate"),
         env("A2 existing data + fresh long AUDIT 40 + fresh TEST 60 long / 100 short", 148, 119, 254, 40, 100, 60, note="long audit: 0 failures among ~59 accepted needed for a 5 % one-sided bound -> 40 audit roots only bound ~10-15 %; TEST 60 long: +/-12 pp"),
         env("B  larger fresh cohorts (long CAL 100 + TEST 150 short / 100 long)", 148, 119, 254, 100, 150, 100, note="long-specific 5 % risk bound feasible if coverage >= .6; paired MDL ~9-13 pp at n=100-150")]
    res = {"per_root_measured": {"short_traced": Sh, "long_traced": Lo, "short_final_only": ShF, "long_final_only": LoF}, "generation_rates": {**GEN, "long_cpu_h_per_root_blackwell": round(long_gen, 2)},
           "baseline_per_root_upper": base, "contingency": CONT, "envelopes": E}
    Path(out).write_text(json.dumps(res, indent=1))
    for e in E:
        print(e["name"], e["total"], "gen", e["generation_cpu_h"], "(cross-host", e["generation_cpu_h_cross_host_rate"], ")", "disk", e["disk_gb"], e["wall_h_estimate"])
    print(json.dumps(res["per_root_measured"], indent=0))


if __name__ == "__main__":
    main(*sys.argv[1:3])
