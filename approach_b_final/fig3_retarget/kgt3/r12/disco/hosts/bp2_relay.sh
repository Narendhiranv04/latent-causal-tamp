#!/bin/bash
# One-off: canonical B_P2 (gvlab, torch 2.5.1) -> Blackwell; Blackwell-trained B_P2 (torch 2.11) and its dev-VAL kept as diagnostic *_bw211.
BW=user1@10.4.25.63; L=/home/naren/kgt3_runs/r12/disco/sync.log
until ssh gvlab 'test -f /home/nav/r12/disco/fits/B_P2/COMPLETE.json'; do sleep 60; done
until [ "$(ssh $BW 'ls ~/r12/gqp/q/running ~/r12/gqp/q/pending | grep -c dvB2')" = 0 ]; do sleep 60; done
ssh $BW 'cd ~/r12/dsync/disco && mv fits/B_P2 fits/B_P2_bw211 && mv devval/B_P2_s0 devval/B_P2_bw211_s0 && cd ~/r12/dsync/jobs && mkdir -p bw211 && mv dvB2_*.sh bw211/'
ssh gvlab 'cd /home/nav/r12/disco && tar cf - fits/B_P2' | ssh $BW 'cd ~/r12/dsync/disco && tar xf - && (setsid nohup bash ~/r12/dsync/jobs/after_fitB2.sh > /dev/null 2>&1 < /dev/null &)'
echo "$(date -u +%FT%TZ) canonical gvlab B_P2 relayed to BW; dev-VAL jobs resubmitted" >> $L
