#!/bin/bash
# Arm-B round 3 tail: wait 242 R3B trees on Blackwell -> relay to gvlab trees/R3B -> B_P3 fit on gvlab (canonical torch 2.5.1, CPU 5,
# warm start B_P2, streams R1+R2B+R3B) -> relay B_P3 to Blackwell -> submit 103 B_P3 s0 dev-VAL jobs (prio 0).
BW=user1@10.4.25.63; L=/home/naren/kgt3_runs/r12/disco/sync.log; log(){ echo "$(date -u +%FT%TZ) $*" >> $L; }
until [ "$(ssh $BW 'ls ~/r12/dsync/disco/trees/R3B/*/driver_summary.json 2>/dev/null | wc -l')" -ge 242 ]; do sleep 120; done; log "R3B 242 done on BW"
ssh $BW 'cd ~/r12/dsync/disco && tar cf - trees/R3B' | ssh gvlab 'cd /home/nav/r12/disco && tar xf -' && log "R3B relayed"
ssh gvlab 'cd /home/nav/r12/disco; source hosts/env_gvlab.sh; FIT_THREADS=1 taskset -c 5 $PY r12_fit.py $W/fits/B_P3 --streams $W/trees/R1,$W/trees/R2B,$W/trees/R3B --roots $W/armB_roots.txt --round 3 --seeds 0,1,2 --prev $W/fits/B_P2 > fits_B_P3.log 2>&1; echo "$(date -u +%FT%TZ) B_P3 exit $?" >> chain_B.log'
ssh gvlab 'test -f /home/nav/r12/disco/fits/B_P3/COMPLETE.json' || { log "B_P3 FIT FAILED"; exit 1; }
ssh gvlab 'cd /home/nav/r12/disco && tar cf - fits/B_P3' | ssh $BW 'cd ~/r12/dsync/disco && tar xf - && mkdir -p devval/B_P3_s0 && cd ~/r12/dsync/jobs && mkdir -p dvB3 && for r in $(python3 -c "import json;print(\" \".join(sorted(json.loads(l)[\"root_id\"] for l in open(\"/home/user1/r12/dsync/disco/devval/public_dev.jsonl\"))))"); do sed "s#fits/B_P2/s0#fits/B_P3/s0#; s#B_P2_s0/pred_bw_#B_P3_s0/pred_bw_#; s#DISCO-R12-B_P2-s0#DISCO-R12-B_P3-s0#; s#B_P2 s0 dev#B_P3 s0 dev#" dvB2_$r.sh > dvB3/dvB3_$r.sh; GQ=/home/user1/r12/gqp/q bash ~/r12/gqp/q/submit.sh dvB3/dvB3_$r.sh 0 disco dvB3_$r > /dev/null; done' && log "B_P3 relayed, dev-VAL submitted"
