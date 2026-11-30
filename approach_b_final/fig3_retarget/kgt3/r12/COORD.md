# R12 coordination (main session owns this file; workstream forks read it)
Branch naren/r12-faithful-baselines, worktree /home/naren/Desktop/boltzmann_lfd/.claude/worktrees/r12, R12 dir approach_b_final/fig3_retarget/kgt3/r12 (= $R).
Plan commit 798ba9b636.

## Workstreams
- DATA  -> code/outputs under $R/data/,  status /home/naren/kgt3_runs/r12/status/DATA.md
- REAP  -> $R/reap/,  status .../status/REAP.md
- DISCO -> $R/disco/, status .../status/DISCO.md
- NOR   -> $R/nor/,   status .../status/NOR.md
- MAIN  -> analytical, common layer ($R/common/), integration, final eval, STATUS.md
Forks: do NOT git commit/push (MAIN commits the worktree periodically); write only inside your own $R/<ws>/ subdir and host namespaces below.
Resource ledger: append JSON lines to /home/naren/kgt3_runs/r12/ledger/<ws>.jsonl (MAIN merges into $R/R12_RESOURCE_LEDGER.jsonl).
Status: overwrite your status file at least every 45 min (UTC+IST, phase, done, running jobs host/PID/measured ETA, blockers, evidence).

## Host namespaces
gvlab2 ~/naren_workspace/r12/<ws>, Blackwell (ssh user1@10.4.25.63) ~/r12/<ws>, gvlab (ssh gvlab) /home/nav/r12/<ws>, laptop /home/naren/kgt3_runs/r12/<ws>.
gvlab2 ssh alias: gvlab2.iiit.ac.in (remote login shell is fish: use `ssh gvlab2.iiit.ac.in bash -s <<'EOF' ... EOF`).

## CPU / GPU partition (hard limits until MAIN revises here)
| host | DATA | REAP | DISCO | NOR | MAIN |
|---|---|---|---|---|---|
| gvlab2 (48 thr, 5090) | 0 | cores 8-21 (12 workers+trainer+validator), GPU | dev-val cores 38-41 (4) | dev-val cores 42-45 (4) | analytical cores 22-37 (16) |
| Blackwell (24 thr, RTX PRO 5000) | 6 workers (cores 0-5) | 12 workers + trainer (cores 6-19), GPU | GPU (small, shared) | GPU (small, shared) | 0 |
| gvlab (24 thr, 2x4090; /home only, /scratch full) | 12 workers | GPU1 only if needed | 6 workers CPU, GPU0 | 0 | 0 |
| laptop (32 thr; <=12 workers total; watch temps <=85C) | 0 | 0 | 4 | 8 (+ RTX 5060) | 0 |
Disk: keep >= 20 GiB free everywhere; gvlab2 /home had 31 GiB free -> R12 total <= 9 GiB there (REAP <= 3, DATA 1, DISCO 2, NOR 1, MAIN 2).
Never: enigma, release_v2, others' processes/tmux, learned_reap writes, raising thermal guards, pkill -f; kill own jobs by PID.

## Shared interfaces
- DATA publishes /home/naren/kgt3_runs/r12/data/R12_DATASET_MANIFEST.json and the marker data/SPLIT_FROZEN (TRAIN/VAL rows + host paths of root json files, copies on every host under ~/.../r12/data/roots/). Sealed TEST cohort: data/TEST_SEALED.sha256 only; rows not readable by method workstreams.
- MAIN publishes the common physical layer (H_max=12 RepairEnv wrapper, goal test, retry rule) at $R/common/ and on hosts .../r12/common/.

## AMENDMENT 1 (main-session decision, relayed by REAP fork, 2026-11-30 ~13:35Z) — gvlab2 partition by PHYSICAL core
gvlab2 = Threadripper 7960X: CPU n and n+24 are the same physical core; CCDs = phys 0-5, 6-11, 12-17, 18-23; Tctl = hottest CCD.
- REAP: CCD0/1 = phys 0-11 = CPUs 0-11 + 24-35 (one run, 12 workers + trainer + validator) + GPU.
- DATA: <= 4 lanes on CCD3 phys 18-21 = CPUs 18-21 only (no use of siblings 42-45).
- CCD2 (phys 12-17 = CPUs 12-17 + 36-41) reserved for dev-val / MAIN analytical later. Leave >= 8 threads idle overall.
- Thermal priority on gvlab2: if Tctl >= 85 with both running, DATA's gvlab2 lanes back off first; REAP guard (85) self-stops only if still hot.
- Blackwell: one guarded REAP attempt allowed; if it trips, no retry loops (REAP's primary home is gvlab2).
Supersedes the gvlab2 row of the partition table above (REAP cores 8-21, DISCO 38-41, NOR 42-45, MAIN 22-37, DATA 38-45 extra lanes).

## AMENDMENT 2 (main-session approval, ~13:45Z): gvlab2 CCD3 (CPUs 18-23, 42-47) stays IDLE while REAP trains
One busy process on CCD3 alone gives Tccd4 82 C / Tctl 86.5 C (CCD0-2 at 58-60 C) and trips REAP's 85 C Tctl guard.
NOR/DISCO/DATA/MAIN share CCD2 (CPUs 12-17, 36-41) only on gvlab2, coordinated by the R12 parent. REAP: CPUs 0-11 + 24-35.
REAP pre-training relaunch watcher capped at 5 relaunches; a mid-training guard trip is reported with temps, not restarted.
