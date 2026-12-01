#!/bin/bash
# eval_stage.sh ARM SEED MODEL_DIR NPARTS PRIO -> writes gvlab-queue job files (staged in /home/nav/r12/disco/eval_jobs/; submit = mv into
# /home/nav/r12/gqp/q/pending).  Native DISCO closed loop (R12 primary inference; B 32, H 12, 300 CPU-s), cohorts test370, comp99, bs395, fresh100.
# Each job: r12_closed_loop part i/N (resumable) -> disco_out/<arm>_s<seed>/<set>/pred_<i>.jsonl, then converts to the INVENTORY inbox
# format pred_extra/disco<ARM>_s<SEED>/<set>.p<i>.jsonl (root_id, decision, moves, bounds [L] (one chunk; closed loop executes with carried
# state), method, seed, wall_s, cpu_s, physical_calls = transition+terminal calls (DISCO inference is NOT purely neural), planner_calls).
A=$1; S=$2; MD=$3; N=$4; P=${5:-1}; W=/home/nav/r12/disco; M=/home/nav/r12/gqp/m/home/projects/long-horizon/naren_workspace; J=$W/eval_jobs; mkdir -p $J
declare -A PUB=([test370]=$M/r10/baselines/input/public_3d_test.jsonl [comp99]=$M/r11/bl_audit/rerun/public_rerun.jsonl [bs395]=$M/r12/ie/analytical/public_bs395.jsonl [fresh100]=$M/r12/ie/public_fresh100.jsonl)
declare -A RAW=([test370]=$M/r10/baselines/analytical/input_sanitized/raw_paths_3d_test_sanitized.json [comp99]=$M/r11/bl_audit/rerun/raw_paths_rerun.json [bs395]=$M/r12/ie/analytical/raw_paths_bs395_sanitized.json [fresh100]=$M/r11/fresh/raw_paths_fresh_sanitized.json)
for set in test370 comp99 bs395 fresh100; do for i in $(seq 0 $((N-1))); do
f=$J/${P}_disco_${A}s${S}_${set}_p$(printf %02d $i).sh
cat > $f <<JOB
#!/bin/bash
# DISCO R12 Arm $A seed $S on $set part $i/$N (model $MD)
W=$W; source \$W/hosts/env_gvlab.sh; cd \$W; o=\$W/disco_out/${A}_s$S/$set; mkdir -p \$o; I=$M/r12/ie/pred_extra/disco${A}_s$S; mkdir -p \$I
echo "start \$(date -u +%FT%TZ) cpu=\$GQ_CPU conc=\$GQ_CONC host=\$(hostname)"
\$PY r12_closed_loop.py --model-dir $MD --public ${PUB[$set]} --raw-paths ${RAW[$set]} --out \$o/pred_$i.jsonl --part $i/$N --seed $S --method DISCO-R12-$A-s$S --witness \$o/wit_$i; rc=\$?
python3 - \$o/pred_$i.jsonl \$I/$set.p$i.jsonl <<'PY'
import json,sys
with open(sys.argv[2]+".tmp","w") as g:
    for l in open(sys.argv[1]):
        r=json.loads(l); c=r["physical_calls"]
        g.write(json.dumps({"root_id":r["root_id"],"domain":"3d","decision":r["decision"],"moves":r["moves"],"bounds":[len(r["moves"])] if r["moves"] else [],
          "method":r["method"],"seed":r["seed"],"wall_s":r["wall_s"],"cpu_s":r["cpu_s"],"cpu_s_basis":"process CPU, 1 thread","physical_calls":c["transition"]+c["terminal"],
          "planner_calls":c["planner"],"policy_calls":r["policy_calls"],"value_calls":r["value_calls"],"termination":r["termination"],"model_hash":r["model_hash"],
          "host":r["host"],"anytime_success_goal_test":r["anytime_success"]})+"\n")
import os; os.replace(sys.argv[2]+".tmp",sys.argv[2])
PY
echo "end \$(date -u +%FT%TZ) rc=\$rc"; exit \$rc
JOB
chmod +x $f; done; done; ls $J | grep -c "disco_${A}s${S}_"
