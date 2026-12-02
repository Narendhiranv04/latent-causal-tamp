# R12/R14 consolidated experimental report (index)

Do not duplicate content here: each item links to its single source.

- **Final Table I:** final/TABLE_I.tex. Cell provenance (run, cohort, seed, scoring, machine, concurrency, checkpoint, verification): final/TABLE_I_PROVENANCE.json.
- **Paper summary:** final/PAPER_SUMMARY.md (strongly / partially / not supported / limitations).
- **Consolidated results:** R12_FINAL_REPORT.md (data, (c)/(g) tables, training/checkpoints, deviations); R12_TABLE_CELLS.md (cell-level numbers incl. unverified counts); registry/R12_RESULTS_REGISTRY.jsonl.gz (per scene).
- **Baseline fidelity audit:** R12_FIDELITY_AUDIT.md (incl. the final evaluation contract).
- **Methodology / configuration freeze:**
  - R12_FREEZE.json: baselines, verifier, data, registry.
  - disco/R12_DISCO_FREEZE.json.
  - ordered_vs_assign/R12_ORDERED_VS_ASSIGNMENT_FREEZE.json.
  - The LEGOLAS final configuration (adaptive threshold 0.8, depth 12, batched scoring) is frozen by the R13 agent in kgt3/r13 (FINAL_*), and is linked here when it lands.
- **Ordered vs assignment report:** ordered_vs_assign/ (tables.py, figs.py, freeze); (g) in TABLE_I.
- **Data inventory:** inventory/R12_DATASET_INVENTORY.json.
- **Superseded results (preserved in their artifacts):**
  - R10 cap-3 analytical rows;
  - R11 Exp A/B baseline rows;
  - R10 cap-3-scored REAP rows;
  - R11 unbatched Ours rows (historical diagnostics once the R13 batched results land).
