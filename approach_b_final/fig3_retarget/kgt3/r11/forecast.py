#!/usr/bin/env python3
"""R11 full-campaign cost forecast from MEASURED pilot rates (no guessed ETAs) -> alternative staged envelopes.
    python forecast.py PILOT_RESULTS.json GEN.json OUT.json
Measured inputs (pilot): planning GPU-process-s and CPU-s per root per arm (Blackwell, 4 concurrent processes on one GPU), sealed
checkpoint verification jobs per root per arm after dedup, CPU-s per verification job, matched local jobs per root and CPU-s, trace MB per
root.  Generation: Blackwell stage-P CPU-h per accepted K3 parent (R8B ledger + the R11 pilot run), R8B derivation CPU-h per roster root
(86.0 CPU-h / 99), K3 -> roster yield 99 / 205.  Baselines: analytical methods at their native 300 CPU-s budget (upper bound), verification
of their plans at the measured job rate.  All forecasts include a 1.3x contingency (declared)."""
from __future__ import annotations

import json, sys
from pathlib import Path

CONT = 1.3


def main(pilot, gen, out):
    P = json.loads(Path(pilot).read_text()); G = json.loads(Path(gen).read_text())
    arms = P["arms"]
    plan_gpu = {a: arms[a]["wall_s"]["mean"] for a in arms}                 # one GPU process per planning process
    plan_cpu = {a: arms[a]["cpu_s"]["mean"] for a in arms}
    jobs_root = P["verification"]["jobs_per_root"]; job_cpu = P["verification"]["cpu_s"]["mean"]
    loc = P.get("local_cost", {"jobs_per_root": 0, "cpu_s_mean": 0})
    trace_mb = sum(arms[a]["record_kb"]["mean"] for a in arms) / 1024
    per_root = {"gpu_h": sum(plan_gpu.values()) / 3600, "cpu_h": (sum(plan_cpu.values()) + jobs_root * job_cpu + loc["jobs_per_root"] * loc["cpu_s_mean"]) / 3600,
                "trace_mb": trace_mb}
    long_root_cpu = G["stageP_cpu_h_per_K3"] / G["k3_to_root_yield"] + G["derive_cpu_h_per_root"]
    short_root_cpu = G["short_cpu_h_per_root"]
    base_root = {"cpu_h": 3 * 300 / 3600 + 4 * job_cpu / 3600, "gpu_h": 3 * 20 / 3600}            # 3 analytical @300 CPU-s + REAP/DISCO/NOR (~20 s GPU each) + 4 verifications
    def env(name, n_dev, n_cal_short, n_cal_long, n_test_short, n_test_long, n_mixed, reruns=2):
        gen_cpu = (n_cal_long + n_test_long) * long_root_cpu + n_test_short * short_root_cpu
        n_traced = n_dev + n_cal_short + n_cal_long + n_test_short + n_test_long
        trace = {"gpu_h": n_traced * per_root["gpu_h"], "cpu_h": n_traced * per_root["cpu_h"]}
        rerun = {"gpu_h": reruns * (n_cal_long + n_test_short + n_test_long + n_mixed) * per_root["gpu_h"] / 3,
                 "cpu_h": reruns * (n_cal_long + n_test_short + n_test_long + n_mixed) * jobs_root * job_cpu / 3600 / 3}
        mixed = {"gpu_h": n_mixed * per_root["gpu_h"], "cpu_h": n_mixed * per_root["cpu_h"] + n_mixed * base_root["cpu_h"]}
        tot = {"cpu_h": CONT * (gen_cpu + trace["cpu_h"] + rerun["cpu_h"] + mixed["cpu_h"]), "gpu_process_h": CONT * (trace["gpu_h"] + rerun["gpu_h"] + mixed["gpu_h"] + n_mixed * base_root["gpu_h"])}
        return {"name": name, "cohorts": {"STOP_DEV_traced": n_dev, "CAL_short(VAL buckets)": n_cal_short, "CAL_long_fresh": n_cal_long, "TEST_short_fresh": n_test_short,
                                          "TEST_long_fresh": n_test_long, "MIXED_FIXED_3D": n_mixed},
                "generation_cpu_h": round(CONT * gen_cpu, 1), "tracing": {k: round(CONT * v, 1) for k, v in trace.items()}, "policy_reruns": {k: round(CONT * v, 1) for k, v in rerun.items()},
                "mixed_eval": {k: round(CONT * v, 1) for k, v in mixed.items()}, "total": {k: round(v, 1) for k, v in tot.items()},
                "disk_gb": round(n_traced * trace_mb / 1024 * 1.5, 1)}
    E = [env("A: existing-data calibration + small fresh long cohort", 168, 254, 60, 0, 60, 469),
         env("A': A without any fresh TEST (fixed-benchmark claims only)", 168, 254, 60, 0, 0, 469),
         env("B: larger fresh cohorts (long CAL 100 + fresh TEST 150 short / 100 long)", 168, 254, 100, 150, 100, 469),
         env("C: minimal (existing data only; no generation)", 168, 254, 0, 0, 0, 469)]
    res = {"inputs": {"per_root_traced": per_root, "plan_gpu_s": plan_gpu, "plan_cpu_s": plan_cpu, "verify_jobs_per_root": jobs_root, "verify_cpu_s_per_job": job_cpu,
                      "local": loc, "long_root_cpu_h": round(long_root_cpu, 2), "short_root_cpu_h": short_root_cpu, "baselines_per_root": base_root, "contingency": CONT}, "envelopes": E}
    Path(out).write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
