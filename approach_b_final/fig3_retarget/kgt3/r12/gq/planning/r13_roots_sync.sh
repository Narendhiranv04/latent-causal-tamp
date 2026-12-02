#!/bin/bash
# Sync scene files referenced by any pred_extra/r13_*/jobs*.json (Blackwell-native paths) to every host's mirror under
# r12/ie/r13_roots/ (Blackwell path kept), with SHA256SUMS checked on each host, plus PRIVATE_extra.json (root_id -> canonical path).
ssh user1@10.4.25.63 'bash -s' <<'EOF'
X=~/r12/gqp/m/home/projects/long-horizon/naren_workspace/r12/ie/pred_extra
python3 - <<PY
import json,glob,os
paths={}
for f in glob.glob("$X/r13_*/jobs*.json"):
    try:
        for j in json.load(open(f)): paths[j["root_id"]]=j["path"]
    except ValueError: pass
open("/home/user1/r12/gqp/w/r13_roots.txt","w").write("\n".join(sorted(p for p in set(paths.values()) if os.path.exists(p)))+"\n")
json.dump(paths, open("/home/user1/r12/gqp/w/r13_paths_bw.json","w"))
PY
rm -rf /home/user1/r12/gqp/w/r13_stage; S=/home/user1/r12/gqp/w/r13_stage/home/projects/long-horizon/naren_workspace/r12/ie/r13_roots; mkdir -p $S
cd /home/user1 && sed "s#^/home/user1/##" /home/user1/r12/gqp/w/r13_roots.txt > /home/user1/r12/gqp/w/r13_rel.txt && tar cf - -T /home/user1/r12/gqp/w/r13_rel.txt r11/eval_inputs/val_extra_r13 | (cd $S && tar xf -)
(cd $S && find . -name "*.json" -type f | sort | xargs sha256sum > SHA256SUMS)
python3 -c "
import json
P=json.load(open('/home/user1/r12/gqp/w/r13_paths_bw.json')); C='/home/projects/long-horizon/naren_workspace/r12/ie/r13_roots/'
json.dump({r:C+p[len('/home/user1/'):] for r,p in P.items()}, open('$S/PRIVATE_extra.json','w'))"
EOF
R=home/projects/long-horizon/naren_workspace/r12/ie/r13_roots
for dest in "user1@10.4.25.63:/home/user1/r12/gqp/m" "gvlab:/home/nav/r12/gqp/m" "gvlab2.iiit.ac.in:/"; do h=${dest%%:*}; d=${dest#*:}; o=""; [ $h = gvlab ] && o="-o HostName=10.4.25.26 -o ConnectTimeout=30"
  ssh user1@10.4.25.63 "cd /home/user1/r12/gqp/w/r13_stage && tar cf - $R" | ssh $o $h "cd $d && tar xf - && cd $d/$R && sha256sum -c --quiet SHA256SUMS && echo $h OK"; done
ssh user1@10.4.25.63 "cd /home/user1/r12/gqp/w/r13_stage && tar cf - $R" | (cd /home/naren/kgt3_runs/r12/lm && tar xf - && cd $R && sha256sum -c --quiet SHA256SUMS && echo laptop OK)
