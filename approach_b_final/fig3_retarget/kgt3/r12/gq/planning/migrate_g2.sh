#!/bin/bash
# gvlab2: pull pending PLANNING jobs out of the gvlab2 queue (verification-only from now on) into hold_migrated/; stage new cap-12 analytical jobs
set -e
Q=/home/projects/long-horizon/naren_workspace/r12/gq; I=/home/projects/long-horizon/naren_workspace/r12/ie
mkdir -p $Q/hold_migrated $Q/stage/pending
cd $Q/pending; for f in 1_ie_* 2_ie_1* 2_ie_2* 2_ie_3* 2_mcts_*; do [ -e "$f" ] && mv "$f" $Q/hold_migrated/; done
export GQJ=$Q/stage; A=/home/projects/long-horizon/naren_workspace/r10/baselines/analytical/input_sanitized; F=/home/projects/long-horizon/naren_workspace/r11/fresh
bash $Q/gen_analytical.sh ts370 /home/projects/long-horizon/naren_workspace/r10/baselines/input/public_3d_test.jsonl $A/raw_paths_3d_test_sanitized.json 37 2 >/dev/null
bash $Q/gen_analytical.sh fr100 $I/public_fresh100.jsonl $F/raw_paths_fresh_sanitized.json 10 2 >/dev/null
cd $Q/stage/pending; for f in 2_ie_an_ts370_*; do mv $f 2_ie_1ts_an_${f#2_ie_an_ts370_}; done; for f in 2_ie_an_fr100_*; do mv $f 2_ie_3fr_an_${f#2_ie_an_fr100_}; done
cd $Q/hold_migrated; cp 1_ie_* 2_ie_*_an_* 2_ie_*_nor_* $Q/stage/pending/
ls $Q/pending; ls $Q/hold_migrated | cut -d_ -f1-4 | sort | uniq -c; ls $Q/stage/pending | wc -l
