#!/bin/bash
# B_P2 dev-VAL, gvlab half (sorted dev roots, even index; the odd half runs on Blackwell as per-root queue jobs). Needs R2B + B_P2 fit.
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh
until [ -f fits/B_P2/COMPLETE.json ] && ! ps -eo args | grep -q "[r]12_trees.py .*R2B"; do sleep 60; done
python3 -c "import json;R=sorted(json.loads(l)['root_id'] for l in open('devval/public_dev.jsonl'));open('devval/gv_half.txt','w').write('\n'.join(R[0::2])+'\n');open('devval/bw_half.txt','w').write('\n'.join(R[1::2])+'\n')"
O=devval/B_P2_s0; mkdir -p $O
for i in $(seq 0 19); do taskset -c $i nice -n 10 $PY r12_closed_loop.py --model-dir fits/B_P2/s0 --public devval/public_dev.jsonl --raw-paths devval/raw_dev.json \
  --roots devval/gv_half.txt --out $O/pred_gv$i.jsonl --part $i/20 --seed 0 --method DISCO-R12-B_P2-s0 --witness $O/wit_gv$i > $O/log_gv$i.txt 2>&1 & done; wait
echo "$(date -u +%FT%TZ) B_P2 gv half done" >> devval/lanes.log
