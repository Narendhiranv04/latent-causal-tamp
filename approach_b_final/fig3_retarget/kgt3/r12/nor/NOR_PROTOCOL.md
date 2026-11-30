# R12 NOR protocol (frozen 2026-11-30T13:35:13Z, before any R12 NOR training or dev outcome)

## Primary method: NOR (closed-loop native retrieval, `code/closed.py`, NOR_CLOSED_V1)
- Goal test (= the paper's target-reachability check) before every step: RealPhys.terminal = free-gripper connector from the carried
  state to q_ref + target Y from q_ref (benchmark terminal query); success -> NOOP (t = 0) / REPAIR (executed prefix).
- OSNet argmax over eligible objects (movable, not yet moved), RPNet argmin over legal destinations (originally empty, free, not goal);
  relocation executed physically from the carried state (DISCO stage-2 RepairEnv 3D, H_max lifted to 12 by the R11 D1 wrapper).
- Retry rule (paper silent; our interpretation): planning failure (NO_PLAN_FOUND or a capped/UNKNOWN planning call: nothing executed)
  -> next region in RPNet order (<= 3 per object), then the next object in OSNet order (<= 2 objects per step); execution failure
  (GRASP_FAILED / EXECUTION_NOT_VERIFIED) -> stop, failure.  No candidate executable -> stop, failure.
- Loop limit H_max = 12 (paper: 5).  Budget 300 CPU-s (whole process: networks + physics), per-call cap 45 s, wall 1,200 s.
- Decision on failure = ABSTAIN (no plan committed).  Anytime = CPU-s of the first successful goal test (cuts 30/60/120/300).
- Every goal test, transition (incl. failed / cached), OSNet and RPNet call is counted.

## Supervision (paper Sec. III-C/D, unchanged labeller)
- OSNet: normalised blocking counts of up to 6 collision-ignorant reference target paths (homotopy.root_paths3d, 12 tries).
- RPNet: cost 1 for illegal or majority-swept (path-blocking) cells, else 0.9 x distance to the object's current cell / max.
- States: S0, the label-policy greedy rollout to depth H_max (R11: 3), every prefix of a verified successful repair (snapshot TRAIN
  X = Y = 1 repairs; R12 corpus: the verified witness order).
- Arm A: 1,766 snapshot 3D TRAIN roots.  Arm B: Arm A + every R12 TRAIN K4/K5 root of the frozen DATA manifest.
- Checkpoint selection (both arms identical): early stopping on the INDEPENDENT validation loss (OSNet / RPNet MSE) over the 364
  snapshot 3D VALIDATION roots + the R12 long VAL roots (geometry-only labels, never outcomes); patience 8, max 50 epochs (R11 cfg:
  d 128, OSNet 3 / RPNet 2 layers, AdamW 3e-4, wd 1e-4, batch 64, clip 1). Seeds 0, 1, 2 per arm.

## Diagnostic: NOR-OL-STOP (R11 learned-STOP open-loop adapter, H = 12)
- STOP labels = decided endpoint Y only. Snapshot roots: decided Y labels (nor_data.supervision). R12 corpus roots: the generator's
  recorded initial target query y at S0 and the recorded witness endpoint y, used only when present and EVALUATED (never assumed).
  Unresolved intermediate states get no label.  T calibrated on decided VALIDATION endpoint Y.  Reported separately, never primary.

## Development validation (gvlab2; COORD amendment 3: CPUs 16-17, 2 lanes)
- DEV_SHORT = 20 roots per legacy class (K0, K1, K2, K3, NONE) of the snapshot 3D VALIDATION split in sha256("NOR_R12_DEV|" + id)
  order = 100 roots (public_dev_short.jsonl, sha256 5e93a7aafc173cd7d3eddbb17280352ddfde5e71758ad9e28c573e91cff6022b).
- DEV_LONG = every R12 long VAL root of the frozen DATA manifest.
- Models: Arm A / Arm B x seeds 0-2 (6 runs) + NOR-OL-STOP s0 both arms.  REPAIR predictions verified by the unchanged R11_EXT_12
  phys_ext.py.  Dev results are reported; no hyper-parameter or rule is tuned on them (only genuine implementation defects are fixed).

## Gates (NOR_GATES.md)
G1 witness positive control (K1-K5 DEV witness roots through closed.py --script, then phys_ext); G2 invalid actions rejected; G3
variable-length emission; G4 conversion count / id consistency; G5 tiny-set overfit + gradient presence; G6 no oracle inputs;
G7 terminal semantics (NOOP on a goal-feasible root, failure on an infeasible one).

## Amendment N1 (2026-11-30T14:26:45Z, before any R12 NOR model outcome; reason: R12 Amendment 1 deadline + gvlab2 thermal rule = ONE NOR thread on gvlab2)
- Arm B TRAIN = R12 TRAIN K4/K5 roots accepted by the DATA cutoff (~2026-12-01 02:00 IST, DATA manifest) ; long VAL for selection = DATA VAL at that cutoff.
- Training of all 6 models (2 arms x seeds 0-2) completes before the 10:00 IST training cutoff (each model ~1-2 GPU-min).
- Physical dev validation (gvlab2, 1 thread) reduced to the seed-0 model of each arm on DEV_SHORT_30 (first 6 roots per class of
  DEV_SHORT, same hash order) + DEV_LONG_30 (first 30 R12 long VAL roots in sha256("NOR_R12_DEV|"+id) order; all if fewer). Seeds 1-2:
  offline VAL label metrics (object-selection accuracy, destination validity / regret, VAL MSE) only. NOR-OL-STOP diagnostic: trained,
  open-loop predictions on DEV, verified only if gvlab2 time remains.
- A SHAKEDOWN Arm-A s0 model (short-VAL-only selection) is used ONLY for implementation gates G3/G4/G7 and is never reported as a result.
