#!/bin/bash
# gvlab chain for Arm B: (1) when DATA releases CPUs 8-15, a second long-R1 driver joins the shared long queue (claims);
# (2) after all long R1 trees exist and no R1 driver runs: Arm-B P1/Q1 fits s0-2 (CPU 8); (3) Arm-B R2 (short + long, Arm-B P1/Q1 s0
# prior) on CPUs 8-18; (4) Arm-B P2/Q2 fits (round 2, warm start from P1/Q1 of the same seed).  Arm-A round-2 fit runs after R2A.
W=/home/nav/r12/disco; cd $W; source hosts/env_gvlab.sh; L() { echo "$(date -u +%FT%TZ) $*" >> chain_B.log; }
P0='/scratch/nav/disco_grid/runs/p0/3d/s{seed}/model.pt'
until [ -f /home/nav/r12/data/CPUS_8_15_RELEASED_TO_DISCO ]; do sleep 60; done; L "8-15 released"
# long queue = published R12 manifest TRAIN roots with L >= 4 (DATA SPLIT_FROZEN, cutoff 20:30Z), files from DATA's host copy
until ls /home/nav/r12/data/SPLIT_FROZEN* >/dev/null 2>&1 && [ -f /home/nav/r12/data/R12_DATASET_MANIFEST.json ]; do sleep 60; done
python3 - <<'P' > r1_long_all.txt
import json, os
m = json.load(open("/home/nav/r12/data/R12_DATASET_MANIFEST.json"))
for r in m["roots"]:
    if r["split"] == "TRAIN" and r["L"] >= 4:
        for d in ("/home/nav/r12/data/roots/train", "/home/nav/r12/disco/long_roots"):
            f = f"{d}/{r['root_id']}.json"
            if os.path.exists(f): print(f); break
        else: print("MISSING", r["root_id"], file=__import__("sys").stderr)
P
NL=$(wc -l < r1_long_all.txt); L "manifest long TRAIN roots: $NL"
if true; then
  bash hosts/run_trees_gvlab.sh $W/r1_long_all.txt $W/trees/R1 R1long_gv2 96 32 8 8,9,10,11,12,13,14,15 --p0 /scratch/nav/disco_grid/runs/p0/3d/s0/model.pt; L "R1long_gv2 driver exit"
fi
until python3 -c "import sys,os;sys.exit(0 if all(os.path.exists('trees/R1/'+os.path.basename(l.strip())[:-5]+'/driver_summary.json') for l in open('r1_long_all.txt') if l.strip()) else 1)" && ! ps -eo args | grep -q "[r]12_trees.py .*/trees/R1 "; do sleep 60; done; L "R1 complete"
cat r1_short_roots.txt r1_long_all.txt > armB_roots.txt
taskset -c 8 nice -n 10 $PY r12_fit.py $W/fits/B_P1 --streams $W/trees/R1 --roots $W/armB_roots.txt --round 1 --seeds 0,1,2 --p0-tmpl "$P0" > fits_B_P1.log 2>&1; L "B_P1 exit $?"
[ -f fits/B_P1/COMPLETE.json ] || exit 1
# Arm-A R2 (1 lane on 19 since short R1) gets 2 more lanes (17,18) on its shared queue; Arm-B R2 runs on 8-16 (9 lanes)
[ -f fits/A_P1/COMPLETE.json ] && (setsid nohup bash hosts/run_trees_gvlab.sh $W/r1_short_roots.txt $W/trees/R2A R2A_x 24 32 2 17,18 --model $W/fits/A_P1/s0 > /dev/null 2>&1 < /dev/null &)
bash hosts/run_trees_gvlab.sh $W/armB_roots.txt $W/trees/R2B R2B 96 32 9 8,9,10,11,12,13,14,15,16 --model $W/fits/B_P1/s0; L "R2B driver exit"
until [ $(ls trees/R2B/*/driver_summary.json 2>/dev/null | wc -l) -ge $(wc -l < armB_roots.txt) ] && ! ps -eo args | grep -q "[r]12_trees.py .*R2B"; do sleep 60; done
taskset -c 8 nice -n 10 $PY r12_fit.py $W/fits/B_P2 --streams $W/trees/R1,$W/trees/R2B --roots $W/armB_roots.txt --round 2 --seeds 0,1,2 --prev $W/fits/B_P1 > fits_B_P2.log 2>&1; L "B_P2 exit $?"
