#!/bin/bash
# R11 pilot driver on Blackwell (shared host).  All work under ~/r11 (bundle / teacher are read-only symlinks into ~/mcts_poc, never written);
# nice 10; planning on CPUs 12-15 (one process per CPU, one shared GPU); verification workers on CPUs 4-11; >= 12 logical CPUs left free.
# GPU stages refuse to start unless CUDA 0 has >= 12 GB free and < 30 % utilisation.  Every stage appends to out/resources.jsonl.
#   bw.sh tests | parity_rec | parity_hist | parity_mcts | prof_dp | prof_plan | plan | seal | jobs | phys | phys_local | acct
M=~/r11; C=$M/code/approach_b_final; K=$C/fig3_retarget/kgt3; P=$K/r11; O=$M/out; mkdir -p $O/pilot $O/parity $O/prof
export PYG=~/approachb_3d_learning/venv/bin/python PY3D=~/approachb_3d_learning/venv_phys/bin/python
export FIG3_BUNDLE=$M/bundle R2_NW=$M/nw R6_FLOOR=final
export R7_ROOT=$M/models R7_CVAE_3D=$M/models/r7_task/3d/q2init_all_s1/model.pt R7_Q2_SCALERS_3D=$M/models/scalers_3d.json R10_STRICT=1
export R7_SHA_X_3D=d601b07de6aba9f1ad8a27bf87d7b159f30e13840b4c2f9e549a626beb23c4a6 R7_SHA_CVAE_3D=4ea33f79fde1b7c4170e2b00004975c2fe2bc4d7008c0ef8ee58fe192da72469
export R7_SHA_BASE_3D=d9f482ef2921a8eef0851f261f76953312aa466bd5843ea52a376d9af93a5059
export FIN3D_CODE=$M/teacher/code FIN3D_SRC=$M/teacher/src/dataset_bd_classquota_without_home_position_no_overpass FIG3_STORE=$M/store
export CUDA_VISIBLE_DEVICES=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MUJOCO_GL=disable PYTHONDONTWRITEBYTECODE=1
unset R10_PRIVATE R8B_ROSTER R10_PUBLIC
CFG=$K/reports/r10/comp_configs/main.json; ROS=$M/inputs/PUBLIC_pilot.jsonl; DEVR=$M/inputs/PUBLIC_dev.jsonl   # DEVR = sha-verified copy of mcts_poc DEV public rows (a5baa4cd)
DEV="3ds66-k45d-srv3-w0080-s023-k4v2j0-k5v2j1,3ds66-srvNt-w0013-s010,3ds66-srvNt-w0009-s012,3ds66-k45d-srv3-w0075-s019-k4v2j0-k5v2j3"   # first 4 DEV ids by sha256(R11-PROF|id)
cd $P
hostlog() { echo "{\"utc\": \"$(date -u +%FT%TZ)\", \"tag\": \"$1\", \"load\": \"$(cut -d' ' -f1-3 /proc/loadavg)\", \"gpu\": \"$(nvidia-smi --query-gpu=memory.used,utilization.gpu,temperature.gpu --format=csv,noheader)\", \"procs\": \"$(nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader | tr '\n' ';')\", \"users\": \"$(ps -eo user= | sort | uniq -c | tr -s ' ' | tr '\n' ';')\"}" >> $O/hostlog.jsonl; }
acct() {  # acct LABEL GPU(0/1) CMD...   -> wall, cpu (user+sys), peak RSS (KB) of the whole command tree
  local lab=$1 g=$2; shift 2; local t0=$(date +%s.%N); hostlog start_$lab
  /usr/bin/time -f "%e %U %S %M" -o $O/.t_$lab.txt nice -n 10 "$@"; local rc=$?
  read e u s mx < <(tail -1 $O/.t_$lab.txt); case $e in ""|*[!0-9.]*) e=$(echo "$(date +%s.%N) - $t0" | bc); u=$e; s=0; mx=0;; esac; hostlog end_$lab
  echo "{\"label\": \"$lab\", \"gpu\": $g, \"wall_s\": $e, \"cpu_s\": $(printf "%.2f" $(echo "$u + $s" | bc)), \"maxrss_kb\": $mx, \"rc\": $rc, \"start\": $t0, \"host\": \"blackwell\"}" >> $O/resources.jsonl
}
gpu_ok() { read u t <<< $(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | tr -d ','); [ $u -lt 36000 ] && [ $t -lt 30 ] || { echo "GPU busy ($u MiB, $t %): refusing"; exit 3; }; }
case $1 in
tests)       acct tests 0 taskset -c 12 $PYG -m pytest -q tests/test_r11.py ../mcts_poc/tests/test_mcts_ga.py ../r10/test_public_loader.py > $O/tests.log 2>&1; tail -3 $O/tests.log ;;
parity_rec)  gpu_ok   # flag OFF vs flag ON, H = 5, REC-A1 on the 20 DEV roots (deterministic unless a deadline hits)
             acct parity_rec_off 1 taskset -c 12 $PYG pilot.py plan $DEVR $CFG $O/parity/rec_off.jsonl --arms REC-A1 --H 5 --horizon 180 --trace 0 --tag parity_off > $O/parity/rec_off.log 2>&1 &
             acct parity_rec_on 1 taskset -c 13 $PYG pilot.py plan $DEVR $CFG $O/parity/rec_on.jsonl --arms REC-A1 --H 5 --horizon 180 --trace 1 --tag parity_on --audit-open $O/parity/OPEN_AUDIT_rec_on.json > $O/parity/rec_on.log 2>&1 &
             wait; $PYG pilot.py compare $O/parity/rec_off.jsonl $O/parity/rec_on.jsonl > $O/parity/PARITY_REC_H5.json ;;
parity_mcts) gpu_ok   # flag OFF vs ON, H = 5 and H = 12, GA-MCTS with a deterministic readout cap (x_unique) instead of the clock
             for H in 5 12; do
             acct parity_mcts_off_$H 1 taskset -c 12 $PYG pilot.py plan $DEVR $CFG $O/parity/mcts_off_H$H.jsonl --arms GA-MCTS --H $H --horizon 900 --xcap 60000 --trace 0 --roots $DEV --tag parity_off > $O/parity/mcts_off_H$H.log 2>&1 &
             acct parity_mcts_on_$H 1 taskset -c 13 $PYG pilot.py plan $DEVR $CFG $O/parity/mcts_on_H$H.jsonl --arms GA-MCTS --H $H --horizon 900 --xcap 60000 --trace 1 --roots $DEV --tag parity_on > $O/parity/mcts_on_H$H.log 2>&1 &
             wait; $PYG pilot.py compare $O/parity/mcts_off_H$H.jsonl $O/parity/mcts_on_H$H.jsonl > $O/parity/PARITY_MCTS_H$H.json; done ;;
parity_hist) gpu_ok   # historical H = 5 parity: R9 checkpoints + R8C config, REC-A1 flag ON vs the sealed R8C DEV REC-ORDERED plans
             R7_ROOT=~/mcts_poc/models R7_CVAE_3D=~/mcts_poc/models/r7_task/3d/q2init_all_s1/model.pt R10_STRICT=0 R7_SHA_X_3D= R7_SHA_CVAE_3D= R7_SHA_BASE_3D= R7_Q2_SCALERS_3D= \
             acct parity_hist 1 taskset -c 14 $PYG pilot.py plan $DEVR $K/reports/final/r8c_config.json $O/parity/hist_r9_rec.jsonl --arms REC-A1 --H 5 --horizon 180 --trace 1 --tag parity_hist > $O/parity/hist.log 2>&1
             $PYG -c "
import json; R={json.loads(l)['root_id']: json.loads(l)['arms']['REC-ORDERED'] for l in open('$HOME/mcts_poc/inputs/r8c_dev_plans_3d.jsonl')}
A={r['root_id']: r['plan'] for r in map(json.loads, open('$O/parity/hist_r9_rec.jsonl'))}
rows=[{'root_id': k, 'identical': R[k]['seq']==A[k]['seq'] and R[k]['partition']==A[k]['partition'] and R[k]['decision']==A[k]['decision'], 'budget_stop_ref': R[k].get('budget_stop'), 'ref': [R[k]['decision'], R[k]['seq']], 'new': [A[k]['decision'], A[k]['seq']]} for k in sorted(A) if k in R]
print(json.dumps({'n': len(rows), 'identical': sum(r['identical'] for r in rows), 'rows': rows}, indent=1))" > $O/parity/PARITY_HIST_REC_R9.json ;;
prof_dp)     gpu_ok; acct prof_dp 1 taskset -c 12 $PYG profile_h.py dp $DEVR $CFG $O/prof/dp.jsonl --roots $DEV --exact-max 8 --reps 2 > $O/prof/dp.log 2>&1 ;;
prof_plan)   gpu_ok   # GA-MCTS + REC-A1 at H = 5, 8, 12 on 4 DEV roots (45 s horizon; profiling only)
             i=0; for H in 5 8 12; do c=$((12+i)); i=$((i+1))
             acct prof_plan_H$H 1 taskset -c $c $PYG pilot.py plan $DEVR $CFG $O/prof/plan_H$H.jsonl --arms GA-MCTS,REC-A1 --H $H --horizon 45 --roots $DEV --tag prof_H$H > $O/prof/plan_H$H.log 2>&1 & done; wait ;;
plan)        gpu_ok   # MAIN PILOT: 36 public roots x {REC-A1, REC-PERM, GA-MCTS}, H_max 12, 300 s, full traces, 4 shards
             for i in 0 1 2 3; do acct plan_$i 1 taskset -c $((12+i)) $PYG pilot.py plan $ROS $CFG $O/pilot/trace_$i.jsonl --H 12 --horizon 300 --mexact ${MEXACT:-8} --shard $i/4 --audit-open $O/pilot/OPEN_AUDIT_$i.json > $O/pilot/plan_$i.log 2>&1 & done; wait ;;
beamval)     gpu_ok; acct beamval 1 taskset -c ${2:-14} $PYG beamval.py run $ROS $CFG $O/prof/beamval.jsonl $O/prof/beamcmp_m6.jsonl --per-root 40 --mmax 8 > $O/prof/beamval.log 2>&1 ;;
beamcmp)     gpu_ok   # ONLINE beam-vs-exact: GA-MCTS H = 8, m_exact 8 (exact everywhere) vs 6 (beam for m = 7, 8), 6 DEV roots, 120 s, same lane type
             D8=$($PYG -c "import json,hashlib; ids=[json.loads(l)['root_id'] for l in open('$DEVR')]; print(','.join(sorted(ids, key=lambda r: hashlib.sha256(('R11-BCMP|'+r).encode()).hexdigest())[:6]))")
             acct beamcmp_m8 1 taskset -c 12 $PYG pilot.py plan $DEVR $CFG $O/prof/beamcmp_m8.jsonl --arms GA-MCTS --H 8 --horizon 120 --mexact 8 --roots $D8 --tag beamcmp_m8 > $O/prof/beamcmp_m8.log 2>&1 &
             acct beamcmp_m6 1 taskset -c 13 $PYG pilot.py plan $DEVR $CFG $O/prof/beamcmp_m6.jsonl --arms GA-MCTS --H 8 --horizon 120 --mexact 6 --roots $D8 --tag beamcmp_m6 > $O/prof/beamcmp_m6.log 2>&1 &
             wait ;;
seal)        cp $ROS $O/pilot/PUBLIC.jsonl; $PYG pilot.py seal $O/pilot ;;
jobs)        $PY3D pilot.py jobs $O/pilot $M/eval_inputs/PRIVATE_pilot.json ${2:-5000} ;;
phys)        cd $C/fig3_retarget; acct phys 0 $PY3D physical3d.py work $O/pilot/jobs.json $O/pilot/phys.jsonl ${2:-8} 4 5000 ${3:-12.0} > $O/pilot/phys.log 2>&1 ;;
phys_local)  cd $C/fig3_retarget; acct phys_local 0 $PY3D physical3d.py work $O/pilot/jobs_local.json $O/pilot/phys_local.jsonl ${2:-8} 4 5000 ${3:-6.0} > $O/pilot/phys_local.log 2>&1 ;;
acct)        python3 -c "
import json; R=[json.loads(l) for l in open('$O/resources.jsonl')]
print(json.dumps({'cpu_h': round(sum(r['cpu_s'] for r in R)/3600, 3), 'gpu_process_h': round(sum(r['wall_s'] for r in R if r['gpu'])/3600, 3), 'n': len(R)}))" ;;
esac
