# R12 Amendment 1 — hard deadline (user, 2026-11-30 ~20:00 IST)

User: "make sure everything is done in like 18-24 hours max."  Earlier same evening: "use gvlab2 only [for REAP], but don't get it to overheat."

Binding: ALL R12 results (training, final gvlab2 evaluation, tables, report, push) done by 2026-12-01 ~18:00 IST (hard max 20:00 IST). This supersedes the directive's "no arbitrary deadline" clause; everything else in the directive still holds, in particular: never describe incomplete training as complete — report the exact fraction of native schedule/experience achieved.

Main-session default schedule (agent may refine with measured numbers, must commit it):
- T0 = 2026-11-30 20:00 IST.
- Data cutoff (frozen rule, amend before outcomes): 2026-12-01 ~02:00 IST — training corpus = whatever K4/K5 TRAIN/VAL is accepted by then + existing usable R11 roots (82 L4 / 25 L5 ...). Sealed TEST cohort = whatever is accepted by ~08:00 IST (target 40-60 roots, accept smaller; report).
- Training cutoff: 2026-12-01 ~10:00 IST. Checkpoints frozen (R12_FREEZE.json) by 11:00.
- Final gvlab2 evaluation 11:00-17:00 under the thermal limit; aggregation/report/push 17:00-19:00.
Priorities:
- REAP (gvlab2 only, thermal-adaptive, CCD0/1): Arm A = the existing original fully-trained REAP checkpoint (already a complete native K<=3 run; re-verify provenance). Arm B = continuation from that original checkpoint on mixed K<=3 + K4/K5 with the native update-to-data ratio, plus a matched short-only continuation control of equal experience if thermals allow running both concurrently. Report experience fraction vs a native full run. One seed is acceptable; more only if they fit.
- DISCO: R1 + R2 collection within budget (cap per-tree calls by the pilot), distillation seeds 0/1/2 on the same collected data (cheap GPU).
- NOR: retrain 3 seeds both arms (cheap); closed-loop native primary.
- Analytical: reuse R11 corrected cap-12 results on existing scenes unless the fidelity audit changed them; run them on the new sealed cohort.
- LEGOLAS: reuse frozen historical results on existing scenes; run frozen GA-MCTS / GA-MCTS-ADAPT only on the new sealed cohort.
- Final eval scope if time is short: new sealed cohort + 117 long roots first; the short benchmark second (it can reuse R11 short results for methods whose implementation did not change).
