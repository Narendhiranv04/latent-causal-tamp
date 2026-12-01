#!/usr/bin/env python3
"""Write gvlab2 queue job files (one bash file per root chunk) for the R12 ordered-vs-assignment benchmark.
    python mkjobs.py plan  SET SEED PRIO CHUNK OUTDIR ROOTS_FILE|- ROSTER RANK [TAG] -> OUTDIR/<prio>_mcts_ova_s<seed>_<rank><tag>_cNNN.sh  (both arms per root, same lane)
    python mkjobs.py phys  RUNDIR NJOB PRIO OUTDIR                   -> verification jobs over RUNDIR/jobs.json split into NJOB single-worker shards
Roots of a set are taken from $W/inputs/PUBLIC_<SET>.jsonl in root-id order (optionally restricted to ROOTS_FILE, one id per line)."""
import json, sys
from pathlib import Path

W = "/home/projects/long-horizon/naren_workspace/r12/ova"
HDR = "#!/bin/bash\n# R12 ordered-vs-assignment ({what}); resumable (skips finished items); single thread\nset -e\nsource {W}/code/approach_b_final/fig3_retarget/kgt3/r12/ordered_vs_assign/g2env.sh\n"


def plan(set_, seed, prio, chunk, out, roots_file=None, roster=None, rank="a", tag=None):
    ids = sorted(json.loads(l)["root_id"] for l in open(roster or f"/dev/stdin"))
    if roots_file:
        keep = {l.strip() for l in open(roots_file) if l.strip()}
        ids = [i for i in ids if i in keep]
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    n = 0
    for c in range(0, len(ids), int(chunk)):
        name = f"{prio}_mcts_ova_s{seed}_{rank}{tag or set_}_c{c // int(chunk):03d}"
        rd = f"{W}/runs/{tag or set_}_s{seed}"
        body = HDR.format(what=f"plan {set_} seed {seed} chunk {c // int(chunk)}", W=W) + \
            f"mkdir -p {rd}; cd $P\n$PYG ova.py plan {W}/inputs/PUBLIC_{set_}.jsonl $CFG {rd}/trace_c{c // int(chunk):03d}.jsonl --seed {seed} --H 12 --horizon 300 " \
            f"--roots {','.join(ids[c:c + int(chunk)])} --audit-open {rd}/OPEN_AUDIT_c{c // int(chunk):03d}.json --tag ova_{set_}_s{seed} " \
            f"> {rd}/plan_c{c // int(chunk):03d}.log 2>&1\necho \"lane=$GQ_LANE cpu=$GQ_CPU conc=$GQ_CONC\" >> {rd}/lanes.txt\n"
        (out / f"{name}.sh").write_text(body); n += 1
    print(n, "jobs", len(ids), "roots")


def phys(rundir, njob, prio, out):
    jobs = json.loads((Path(rundir) / "jobs.json").read_text())
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    tag = Path(rundir).name
    for i in range(int(njob)):
        sh = [j for k, j in enumerate(jobs) if k % int(njob) == i]
        if not sh:
            continue
        jf = Path(rundir) / f"jobs_shard{i:03d}.json"
        jf.write_text(json.dumps(sh))
        body = HDR.format(what=f"physical verification {tag} shard {i}", W=W) + \
            f"cd $P/../../r11\n$PY3D phys_ext.py work {W}/runs/{tag}/{jf.name} {W}/runs/{tag}/phys_shard{i:03d}.jsonl 1 $GQ_CPU 100000 50.0 >> {W}/runs/{tag}/phys_shard{i:03d}.log 2>&1\n"
        (out / f"{prio}_mcts_ovaphys_{tag}_p{i:03d}.sh").write_text(body)
    print(int(njob), "phys jobs", len(jobs), "items")


if __name__ == "__main__":
    if sys.argv[1] == "plan":
        a = sys.argv[2:]
        plan(a[0], a[1], a[2], a[3], a[4], a[5] if a[5] != "-" else None, roster=a[6], rank=a[7], tag=a[8] if len(a) > 8 else None)
    elif sys.argv[1] == "phys":
        phys(*sys.argv[2:6])
