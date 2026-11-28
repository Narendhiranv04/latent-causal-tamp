#!/bin/bash
# Evaluator-side inputs for physical verification, copied gvlab2 -> laptop relay -> Blackwell AFTER `bw.sh seal` (PLANS_EVAL.jsonl.SEAL exists).
# Copies: PRIVATE_bench_comp_3d.jsonl, the scene/root files it points to, the sealed R8C records (jobs/phys/R6/plans).  sha256 recorded both ends.
set -e
B=user1@10.4.25.63; G=gvlab2.iiit.ac.in; NW=/home/projects/long-horizon/naren_workspace; T=$(mktemp -d)
ssh $B 'test -f ~/mcts_poc/out/eval/PLANS_EVAL.jsonl.SEAL' || { echo "plans not sealed on Blackwell: refusing to copy evaluator inputs"; exit 1; }
rsync -a $G:$NW/r10/comp/PRIVATE_bench_comp_3d.jsonl $T/
D=$(python3 -c "import json,os; print(sorted({os.path.dirname(json.loads(l)['path']) for l in open('$T/PRIVATE_bench_comp_3d.jsonl')}))")
echo "root dirs: $D"
mkdir -p $T/roots $T/r8c
python3 -c "import json; [print(json.loads(l)['path']) for l in open('$T/PRIVATE_bench_comp_3d.jsonl')]" > $T/paths.txt
rsync -a --files-from=$T/paths.txt --no-relative $G:/ $T/roots/
rsync -a $G:$NW/fig3/final/r8c/{jobs_r8b.json,phys_r8b.jsonl,R6_r8b.json,plans_r8b.jsonl} $T/r8c/
ssh $G "sha256sum $NW/r10/comp/PRIVATE_bench_comp_3d.jsonl $(tr '\n' ' ' < $T/paths.txt) $NW/fig3/final/r8c/{jobs_r8b.json,phys_r8b.jsonl,R6_r8b.json,plans_r8b.jsonl}" > $T/SRC_SHA256.txt
rsync -a $T/ $B:mcts_poc/eval_inputs/
ssh $B "cd ~/mcts_poc/eval_inputs && sha256sum PRIVATE_bench_comp_3d.jsonl roots/* r8c/*" > $T/DST_SHA256.txt
python3 - $T <<'PY'
import sys, os
T = sys.argv[1]
src = {os.path.basename(l.split()[1]): l.split()[0] for l in open(f"{T}/SRC_SHA256.txt")}
dst = {os.path.basename(l.split()[1]): l.split()[0] for l in open(f"{T}/DST_SHA256.txt")}
bad = [k for k in src if dst.get(k) != src[k]]
print("copied", len(src), "mismatch", bad); assert not bad
PY
scp -q $T/SRC_SHA256.txt $B:mcts_poc/eval_inputs/SRC_SHA256_gvlab2.txt; scp -q $T/DST_SHA256.txt $B:mcts_poc/eval_inputs/DST_SHA256_blackwell.txt
echo "set R10_PATH_MAP=<gvlab2 root dir>=\$HOME/mcts_poc/eval_inputs/roots if the root dir differs from fig3/final/r8b/der/roots (dirs above)"
