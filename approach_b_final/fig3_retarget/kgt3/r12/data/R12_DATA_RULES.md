# R12 data rules (FROZEN before any R12 generation, derivation or method label collection)

Frozen: 2026-11-30T10:27Z (15:57 IST; file written before the first R12 derivation was launched at 10:28Z) by the R12 DATA workstream. Any change after this point is a dated amendment appended at the
end of this file, written before the affected roots are consumed by any method workstream.

## 1. Root kinds and labels
- A long-horizon root is a 3D SHELF66V3 scene whose target task is infeasible in the original scene and for which a continuous,
  replayed witness of length L (4 or 5; 6/7 for 4 inventory roots) is physically verified (X = 1 with carried arm state +
  CONNECTOR_TO_QREADY_V1, endpoint Y = 1) and no verified shorter repair was found by the (K-1)-subset probe.
- Its label is `WITNESS_LEN_<L>_MIN_UNKNOWN`: L is a reference repair length, NEVER a certified minimum. Methods never receive L, the
  witness, blocker identities or roles (public rows only).
- "K" in R12 tables = reference witness length L.

## 2. Sources eligible for R12 TRAIN / VAL
1. The 79 R11 Exp B training roots (`r11/baseline_audit/expB/EXPB_TRAINING_SET.json`: 40 new r11x/y/z + 39 inventory).
2. The 41 roots accepted after the R11 Exp B cutoff (same derivation ledgers, r11x/y/z). The R11 cutoff stays binding for R11 only.
3. New derivation children produced in R12 by the unchanged R11 pipeline (`r8b.py derive`, `generate_a4.attempt_x` v2, J = 9,
   pool B for every family: K3 parent -> accepted K4 intermediate (kept as a K4 root) -> K5 child) from these K3 PARENTS:
   - TRAIN parents: V4 3D roots of class 3 in the TRAIN part of `split_v4.json` (sha256 6e07dc1d8e96ca30; 410 with raw records);
   - VAL parents: V4 3D roots of class 3 in the VAL part of `split_v4.json` (64 with raw records).
   Parents are dispatched in the order sha256("R12-parent|" + parent_id) ascending (deterministic, outcome-blind).
- Provenance check per root (all sources): an accepted derivation-ledger record (or, for inventory roots, the R11-audited witness
  record), witness X = 1 and Y = 1 recorded, label `WITNESS_LEN_*_MIN_UNKNOWN`, root json present and sha256 recorded. Failing roots
  are dropped and listed.

## 3. Families and disjointness
- Lineage family of a root = (a) regex family `^(3ds66-<ns>-wNNNN-sNNN)` of the root id and of every ancestor id, and (b) for V4-derived
  roots, the V4 `parent_family_id` of the K3 parent.
- Layout signature = sha256 of the sorted (cell, size, height) of all objects + target cell + goal cell (`data/sig.py`); computed for
  the root and its K3 parent.
- EXCLUDED from TRAIN and VAL: any root whose family, parent `parent_family_id` or layout signature (root or parent) matches any root of
  BENCH_COMP-99 (`r11/baselines/input/public_comp.jsonl`), fresh-118 R11 AUDIT+TEST (`r11/fresh/PUBLIC_fresh.jsonl`), TEST_SHORT-370
  (`r10/k3eval/runs/public/public_r10t_3d.jsonl`), the BENCH_SHORT union (`public_r10u_3d.jsonl`), any V4 TEST-split root
  (`split_v4.json` test, all classes), or any R12 sealed TEST root / family (§5).
- VAL families are disjoint from TRAIN families (guaranteed by the V4 split for V4-derived roots; checked for all).

## 4. Split rule
- VAL = accepted children of V4-VAL K3 parents, at most 1 K4 and 1 K5 per family (first accepted in derivation-ledger order).
  If VAL has fewer than 25 K5 roots when the VAL parents are exhausted, K5 roots of R12 TRAIN-source families are moved to VAL in
  ascending sha256("R12-val|" + family) order (whole families move; their K4 roots go with them) until VAL K5 >= 25. Target VAL ~60.
- TRAIN = all other eligible roots (sources 1, 2 and children of V4-TRAIN parents), at most 3 roots per family
  (first in ledger order) for new R12 derivations; R11 roots kept as accepted.
- Generation stops when TRAIN reaches ~100 roots with L = 4 and ~100 with L >= 5 (L 6/7 inventory roots count separately), or when the
  eligible parents are exhausted. A stage-1 publication is allowed at >= 70 L4 + >= 50 L5 TRAIN with VAL complete; stage-2 roots are
  published only through a dated amendment before any method consumes them.

## 5. Sealed R12 TEST cohort
- Fresh K3 parents from the unchanged production generator (`v34_gen.py` via `gen.sh`) in the NEW namespace `r12t` (slot templates =
  SLOTS_R11K templates with slot ids renamed `r12t-3-NNNN`; new seeds), then `r8b.py derive` with the ORIGINAL r8b roster rule: pool by
  sha256("R8B-pool|" + parent_id) parity (even -> one K4 roster root, odd -> one K5 roster root via a K4 intermediate that is NOT a
  roster root), one roster root per family.
- Every roster root is checked for family / signature disjointness against everything in §3 and all R12 TRAIN/VAL families.
- Target 40-60 roots. Stop rule: dispatch stops when 60 roster roots are accepted or the DATA CPU allocation is exhausted; all
  accepted roster roots up to 60 (ledger order) are kept.
- Sealing: only ids, L, family and sha256 of each root json are written to `TEST_SEALED.sha256` / `TEST_COHORT_META.json`. Root files
  are stored on gvlab2 under `~/naren_workspace/r12/sealed_test/` and are not read by any method workstream before MAIN's R12.5.

## 6. Retained / not retained
- Known infeasible (NONE) and no-op K0 examples remain in each method's original K<=3 corpus; this corpus adds long roots only.
- A planning timeout during derivation is a rejection reason, never an infeasibility label.

## Amendment 1 (2026-11-30T10:32:16Z, before any root is published or consumed)
- Layout-duplicate rule: roots with an identical layout signature (same objects in the same cells, same target and goal; arises when
  two derivation attempts j place the enabler identically) are de-duplicated within TRAIN, VAL and TEST: keep the earliest by
  derivation-ledger utc (ties: root id), drop the rest (listed). Found 7 such pairs among the 120 existing R11 roots.
- The existing-root audit (§2) found 2 inventory roots (3ds66-srv3-w0078-s012 and its child 3ds66-k45d-srv3-w0078-s012-v2j1) whose V4
  parent_family_id fam-5415a4c450 belongs to the V4 TEST split. They are EXCLUDED by §3 (R11's regex-family check could not see this).

## Amendment 2 (2026-11-30T13:26:05Z, before any root is published or consumed)
- Finding: the root field `ids.parent_family_id` ("fam-...") is a GENERATOR TEMPLATE id (hash of the slot spec), not a scene lineage:
  in the 3,031 V4 raw roots, 688 such ids group 2-10+ roots that all have DIFFERENT layouts; fresh namespaces (R11 r11g/h/k/x/y/z and
  R12 r12t) inherit it from the V3.4 VAL slot templates they were generated from. (V4's own split happens to be template-disjoint.)
- Therefore §3 "family" means lineage only: the ids of the root and all its ancestors (and their regex families) plus the layout
  signatures of the root and its K3 parent. The template id is recorded per root and template overlap is REPORTED, not enforced.
- Consequence: the 2 inventory roots excluded in Amendment 1 (template-id match to a V4 TEST template only; no lineage or layout
  match) are RE-INCLUDED. Amendment 1's statement that they belong to a V4 TEST family was wrong.
- Extra derivation lanes (granted by MAIN 2026-11-30 ~13:15Z): TRAIN parent shard B (205) split by position into B1 (gvlab, 103) and
  B2 (gvlab2 cores 38-45, 102 = shards B2+B3; the laptop lane was not started because laptop /home has < 1 GiB free).

## Amendment 3 (2026-11-30T14:26:40Z; user deadline, R12_AMENDMENT_1_deadline.md; before any method outcome or root consumption)
- TRAIN/VAL CUTOFF = 2026-11-30T20:30:00Z (2026-12-01 02:00 IST). The R12 corpus = usable existing R11 roots (§2.1-2) + every R12
  derivation child whose ledger utc <= CUTOFF and that passes §2-§4. Attempts finishing after CUTOFF are not used (listed as excluded).
  At CUTOFF VAL is treated as exhausted for the §4 top-up rule, with the threshold lowered from 25 to 20 VAL L5 roots and at most
  10 TRAIN L5 roots moved. SPLIT_FROZEN is published right after CUTOFF (no stage 2).
- The stage-1 / >= 50 L5 conditions of §4 no longer apply; the generation targets (~100 L4 / ~100 L5 TRAIN, ~60 VAL) are reported as
  achieved fractions.
- TEST CUTOFF = 2026-12-01T02:30:00Z (08:00 IST): roster = accepted r12t roster roots (original r8b rule, ledger order) with utc <=
  TEST CUTOFF, at most 60; smaller cohorts are accepted and reported. To fit the window, TEST parent generation and TEST derivation
  run concurrently on the 6 Blackwell DATA lanes (3 + 3 from 14:30Z; parent generation stops 2026-11-30T19:30Z, then derivation 6).

## Amendment 4 (2026-11-30T14:28:48Z; verification record, no change to inclusion)
- Request (main/DISCO): verify the existing R12-TRAIN-eligible roots with r11g/r11h ids (R11 fresh-cohort generator namespaces;
  12 roots: 5 r11g + 7 r11h children of 8 K3 parents) against fresh-118 (AUDIT + TEST, `r11/fresh/PUBLIC_fresh.jsonl`).
- Result: no root or ancestor id is in fresh-118; no regex family (3ds66-r11g/h-wNNNN-sNNN) of any of them is a fresh-118 family; no
  exact layout signature (cells + sizes + heights + target + goal) of the roots or of their 8 K3 parents (fetched from gvlab
  ~/r11/gen/genG|H) matches any fresh-118 root. They are generator siblings never selected into the fresh cohort (R11 excluded the 27
  that shared fresh families). Kept.
- A coarser cell-level signature (occupied cells + target + goal, ignoring object sizes) matches 2 of the 8 parents to fresh roots
  (r11g-w0018-s000 ~ r11s-w0087-s000; r11h-w0003-s003 ~ r11s-w0073/0074) with entirely different objects. This is a structural
  property of the generator's route templates, not lineage: 228 of 1,448 V4 TRAIN roots share a cell-level layout with a V4 TEST root,
  and 15 fresh-118 roots share one with a V4 TEST root. The exact layout signature (§3) remains the geometry criterion.

## Amendment 5 (2026-11-30T14:39:11Z; before the cutoff and before any method consumes the corpus; raised by NOR)
- 7 existing R11 inventory roots are (or descend from) historical method VALIDATION roots: snapshot abf_9de85710c2a7103f 3D split
  "val" (DISCO/NOR checkpoint selection / dev validation) and split_v4 "val" (REAP validation): 3ds66-lapNt-w0000-s019,
  3ds66-srvNt-w0003-s021, -w0005-s004, -w0011-s022, -w0014-s017, D3H_GVLAB4_a64ab8b1d4 (parent 3ds66-srv3-w0169-s006),
  D3H_GVLAB_92e6ce4c04 (parent 3ds66-srv3-w0061-s002). None is in any TEST split.
- Rule: a root whose id or any ancestor id is in the snapshot-3D val split or the split_v4 val split (union stored as
  work/excl/METHOD_VAL_IDS.json, 406 ids) is NOT a TRAIN root; it is assigned to R12 VAL (keeping validation roots on the
  validation side for every method), subject to the §4 VAL family caps. All other split rules unchanged.
