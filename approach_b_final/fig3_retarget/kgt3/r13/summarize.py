#!/usr/bin/env python3
"""R13 stage-1 JSON summary (key numbers from phaseA_replay.json + phaseC_profile.json, plus the proposed next-stage budget).
    python summarize.py  -> R13_STAGE1_SUMMARY.json"""
import json
from pathlib import Path

H = Path(__file__).resolve().parent
A = json.load(open(H / "phaseA_replay.json")); C = json.load(open(H / "phaseC_profile.json"))
KEEP = ("succ_pes", "succ_opt", "unknown", "loss", "loss_known", "rescue", "rel_stops", "rel_fail_pes", "rel_fail_known", "conv_stops", "conv_succ_pes",
        "why", "wall_mean", "wall_median", "wall_p90")
S = {
    "stage": "R13 stage 1 (low-cost): trace replay + controlled profiling; NOTHING adopted or frozen",
    "phaseA": {
        "dev": A["dev"], "comp99": A["comp99"], "selected_on_dev": A["selected"], "R_star_candidate": A["R_star"],
        "dev_results": {k: {x: v[x] for x in KEEP} for k, v in A["dev_results"].items()},
        "comp99_descriptive": {k: {**{x: v[x] for x in KEEP}, "L5": {x: v["by_stratum"]["L5"][x] for x in ("succ_pes", "succ_opt", "wall_mean")}}
                               for k, v in A["comp99_results"].items()},
        "LORO": {k: {x: v[x] for x in KEEP} for k, v in A["LORO"].items()},
        "dev_reliability_support_by_group[stops,failures]": A["dev_reliability_support_by_group"],
        "replay_validation": {"S1_on_comp99_budget_path": "65/99, 42 reliability stops (7 failures) vs the online A3 run 65/99, 42 stops (6 failures)",
                              "S1d_on_DEV": "69 accepted, 1 failure (R11 freeze, LORO: 69 accepted, 2 failures)"},
        "verification_load": A["comp99_verification_load"],
    },
    "phaseC": {k: v for k, v in C.items()},
    "phaseB": {"status": "plan and cost only; no compatible R10 H5 run exists",
               "roots_where_H5_differs(H_eff>5)": {"DEV": 44, "comp99": 45}},
    "next_stage_budget": {
        "E1_verify_comp99_unlabelled_incumbents": {"jobs": 217, "roots": 76, "cpu_h": 1.5, "cpu_h_upper": 2.5, "gpu_h": 0, "host": "R12 inbox (gvlab2), MAIN approval"},
        "E2_STOP_CAL_SELECT_dev_traces": {"roots": 147, "planning_process_h": 5.1, "planning_process_h_upper": 12.3, "verif_jobs": 610, "verif_cpu_h": 4.3, "verif_cpu_h_upper": 7.0},
        "E2b_STOP_CAL_AUDIT_untouched_confirmation": {"roots": 107, "planning_process_h": 3.7, "planning_process_h_upper": 8.9, "verif_jobs": 450, "verif_cpu_h": 3.2},
        "E2c_optional_new_long_families": {"roots": 60, "generation_cpu_h": 400, "note": "only if E1/E2 leave m>=5 unsupported; separate approval"},
        "E3_phaseB_depth_H5_vs_H12": {"runs": "comp99 45 roots x 3 seeds (H5; H12 reused from R12 ova B-ASSIGN) + DEV 44 roots x 3 seeds x 2 arms",
                                      "planning_process_h": 33.0, "verif_jobs_upper": 2000, "verif_cpu_h_upper": 14.0, "host": "Blackwell 20 lanes after panel (g)"},
        "E4_panel_f_GA_vs_MCTS": {"runs": "GA (planners.ga, R10, H_max 12, no floor) 99 roots x 1 trajectory (+2 timing replicates optional)",
                                  "planning_process_h": 8.25, "planning_process_h_upper": 24.75, "verif_jobs": 450, "verif_cpu_h": 3.2, "pair_with": "R12 ova B-ASSIGN seeds 0-2"},
        "E5_phaseC_gpu_profiling": {"gpu_h": 0.5, "cpu_h": 1.0, "wall_min": 45, "host": "gvlab2 when Tctl < 80 C (blocked all session at 86 C) or Blackwell after panel (g)"},
        "totals": {"planning_process_h": "~52 (upper ~80)", "verification_cpu_h": "~22 (upper ~35)", "generation_cpu_h_optional": 400},
    },
}
(H / "R13_STAGE1_SUMMARY.json").write_text(json.dumps(S, indent=1))
print("ok")
