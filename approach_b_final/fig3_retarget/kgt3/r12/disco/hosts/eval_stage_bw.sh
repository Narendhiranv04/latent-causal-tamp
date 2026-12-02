#!/bin/bash
# eval_stage_bw.sh ARM SEED MODEL_DIR NPARTS PRIO SETS... : Blackwell-queue version of eval_stage.sh (cohort inputs relayed to
# ~/r12/dsync/eval_in, raw paths remapped; closed-loop parity PASS on Blackwell).  Submits directly. Same part split i/N as gvlab.
A=$1; S=$2; MD=$3; N=$4; P=$5; shift 5; W=/home/user1/r12/dsync/disco; E=/home/user1/r12/dsync/eval_in; Q=/home/user1/r12/gqp/q
I0=/home/user1/r12/gqp/m/home/projects/long-horizon/naren_workspace/r12/ie/pred_extra; J=/home/user1/r12/dsync/jobs/eval; mkdir -p $J
for set in "$@"; do for i in $(seq 0 $((N-1))); do n=disco_${A}s${S}_${set}_p$(printf %02d $i); f=$J/$n.sh
cat > $f <<JOB
#!/bin/bash
# DISCO R12 Arm $A seed $S on $set part $i/$N (model $MD) [Blackwell]
W=$W; source \$W/hosts/env_bw.sh; cd \$W; o=\$W/disco_out/${A}_s$S/$set; mkdir -p \$o; I=$I0/disco${A}_s$S; mkdir -p \$I
echo "start \$(date -u +%FT%TZ) cpu=\$GQ_CPU conc=\$GQ_CONC host=\$(hostname)"
\$PY r12_closed_loop.py --model-dir $MD --public $E/pub_$set.jsonl --raw-paths $E/raw_$set.json --out \$o/pred_$i.jsonl --part $i/$N --seed $S --method DISCO-R12-$A-s$S --witness \$o/wit_$i; rc=\$?
\$PY /home/user1/r12/dsync/disco/hosts/conv_inbox.py \$o/pred_$i.jsonl \$I/$set.p$i.jsonl
echo "end \$(date -u +%FT%TZ) rc=\$rc"; exit \$rc
JOB
GQ=$Q bash $Q/submit.sh $f $P disco $n > /dev/null; done; done
