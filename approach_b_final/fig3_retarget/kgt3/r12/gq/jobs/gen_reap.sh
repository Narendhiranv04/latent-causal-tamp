#!/bin/bash
# gvlab2 queue jobs: REAP ORIGINAL 12h checkpoint (learned_reap/models/reap_shelf66_scratch_v4_s1_12h, sha 8c4f1776.. = r12/reap/models/orig_12h)
# with the unchanged R10/R11 harness (r12/reap/run_eval_r12.sh, O=learned_reap as R10: tl 300 s, budget 16,384, FILTER_TIMEOUT_S 180,
# yadu checker, CPU GNN), one job = one 12-root chunk, 1 worker pinned to the lane CPU.  Resumable (finished chunk CSV is skipped).
#   gen_reap.sh COHORT PREFIX   (inputs r12/ie/reap/data/COHORT/chunk_XX from reap_prep_r12.py)
set -e
C=$1 PFX=$2; Q=${GQJ:-/home/projects/long-horizon/naren_workspace/r12/gq}; I=/home/projects/long-horizon/naren_workspace/r12/ie
for c in $(ls -d $I/reap/data/$C/chunk_* | xargs -n1 basename); do f=$Q/pending/.tmp_reap_$$; cat > $f <<JOB
#!/bin/bash
# REAP original 12h on $C $c
echo "start \$(date -u +%FT%TZ) cpu=\$GQ_CPU"
bash /home/projects/long-horizon/naren_workspace/r12/reap/run_eval_r12.sh /home/projects/long-horizon/learned_reap $I/reap/data/$C $c /home/projects/long-horizon/learned_reap/models/reap_shelf66_scratch_v4_s1_12h reap12h \$GQ_CPU 1 $I/reap/out_orig12h/$C
n=\$(ls $I/reap/out_orig12h/$C/$c/${c}__$c.csv 2>/dev/null | wc -l); echo "end \$(date -u +%FT%TZ) csv=\$n"; [ \$n = 1 ]
JOB
chmod +x $f; mv $f $Q/pending/${PFX}_reapA_${C}_$c.sh; done
