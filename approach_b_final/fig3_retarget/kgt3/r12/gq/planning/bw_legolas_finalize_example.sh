#!/bin/bash
# LEGOLAS BS395 budget: after all planning shards finished -> unchanged R11 pilot.py seal + jobs (plan's own chunk partition bounds, R11P keys)
# -> jobs.json into the verification inbox (pred_extra/legolas_bs395_budget); the Blackwell sweeps verify it with R11_EXT_12.  Self re-queues while shards remain.
Q=$HOME/r12/gqp/q; me=$Q/running/$GQ_JOB.sh
if ls $Q/hold $Q/pending $Q/running 2>/dev/null | grep -q "_lg_bs395_budget_p"; then
  { echo '#!/bin/bash'; echo "#GQ after=$(($(date +%s)+900))"; grep -v '^#GQ after=' $me | tail -n +2; } > $Q/pending/.tmp_lgz_budget && chmod +x $Q/pending/.tmp_lgz_budget && mv $Q/pending/.tmp_lgz_budget $Q/pending/2_ie_2bs_lgz_finalize_budget_n$(date +%s).sh; echo requeued; exit 0; fi
M=~/r11; P=$M/code/approach_b_final/fig3_retarget/kgt3/r11; O=$M/out/r12_bs395_budget
source <(sed -n "/^export PYG/,/^unset/p" $P/bw.sh); export FIG3_STORE=$M/store_mixed R11_EXT=1 FIN3D_CODE=$M/teacher/code FIN3D_SRC=$M/teacher/src/dataset_bd_classquota_without_home_position_no_overpass
cd $P && cp $HOME/r12/ova/inputs/PUBLIC_bench395.jsonl $O/PUBLIC.jsonl && $PYG pilot.py seal $O && $PY3D pilot.py jobs $O $HOME/r12/gqp/w/PRIVATE_bs395_g2paths.json || exit 1
X=/home/user1/r12/gqp/m/home/projects/long-horizon/naren_workspace/r12/ie/pred_extra/legolas_bs395_budget; mkdir -p $X && cp $O/jobs.json $X/jobs_budget.json && cp $O/selection.json $X/selection_budget.json.txt && echo inbox $X
