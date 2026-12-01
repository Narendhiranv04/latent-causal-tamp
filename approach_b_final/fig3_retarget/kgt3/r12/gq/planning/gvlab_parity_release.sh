#!/bin/bash
# waits for the other parity jobs, compares with the gvlab2 references, and on PASS releases the held planning jobs (hold/ -> pending/)
Q=/home/nav/r12/gqp/q; L=/home/nav/r12/gqp/m/home/projects/long-horizon/naren_workspace
while ls $Q/pending $Q/running | grep -v zz_release | grep -q "^0_par_"; do sleep 30; done
A=$L/r11/bl_audit; N=$L/r12/nor/runs
python3 $Q/parity_compare.py $Q/PARITY_gvlab.json \
  "em4m:$A/diag_ref/fixed/part_*/em4m_*/predictions_3d.jsonl:$A/diag/fixed/part_*/em4m_*/predictions_3d.jsonl" \
  "mosegman:$A/diag_ref/fixed/part_*/mosegman_*/predictions_3d.jsonl:$A/diag/fixed/part_*/mosegman_*/predictions_3d.jsonl" \
  "msmcts:$A/diag_ref/fixed/part_*/msmcts_*/predictions_3d.jsonl:$A/diag/fixed/part_*/msmcts_*/predictions_3d.jsonl" \
  "nor:$N/gate_model/predictions.jsonl:$N/gate_model_par/predictions*.jsonl"
rc=$?; echo "parity rc=$rc"
if [ $rc = 0 ]; then for f in $Q/hold/*.sh; do [ -e "$f" ] && mv "$f" $Q/pending/; done; echo released; else touch $Q/PARITY_FAILED; fi
