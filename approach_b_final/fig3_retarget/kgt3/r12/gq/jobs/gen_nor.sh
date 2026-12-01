#!/bin/bash
# gvlab2 queue jobs: R12 NOR closed-loop (closed.py NOR_CLOSED_V1, env.sh: R11_KMAX=12, NOR_H=12, 300 CPU-s, call cap 45 s) for the
# r12final checkpoints (Blackwell training finished 00:44Z, copied hash-identical to r12/ie/nor_models/r12final).  One job = model x part.
# closed.py skips roots already predicted -> resumable.   gen_nor.sh COHORT PUBLIC RAW K PREFIX "A_s0 B_s0"
set -e
C=$1 PUB=$2 RAW=$3 K=$4 PFX=$5 MODELS=$6; Q=${GQJ:-/home/projects/long-horizon/naren_workspace/r12/gq}; I=/home/projects/long-horizon/naren_workspace/r12/ie
for M in $MODELS; do for i in $(seq 0 $((K-1))); do f=$Q/pending/.tmp_nor_$$; cat > $f <<JOB
#!/bin/bash
# NOR r12final $M on $C part $i/$K
N=/home/projects/long-horizon/naren_workspace/r12/nor; . \$N/env.sh; o=$I/nor_out/$C/$M; mkdir -p \$o
cd \$N/wt/analytical-baselines; echo "start \$(date -u +%FT%TZ) cpu=\$GQ_CPU conc=\$GQ_CONC"
\$PY3D \$N/code/closed.py run $PUB $RAW $I/nor_models/r12final/$M \$o --part $i/$K; rc=\$?; echo "end \$(date -u +%FT%TZ) rc=\$rc"; exit \$rc
JOB
chmod +x $f; mv $f $Q/pending/${PFX}_nor_${C}_${M}_p$(printf %02d $i).sh; done; done
