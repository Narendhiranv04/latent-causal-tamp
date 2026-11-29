# emits "<n_total> <utc_of_40th or none> gvlab:<n> bw:<n> g2:<n>"
f() { python3 -c "
import json,sys
n=[json.loads(l) for l in sys.stdin if l.strip()]
a=[r for r in n if r.get('accepted') and r.get('step') in ('K4','K5')]
print(len(a), ' '.join(sorted(r['utc'] for r in a)))"; }
A=$(ssh -o BatchMode=yes gvlab "cat ~/r11x/der/ledger_r8b.jsonl 2>/dev/null" | f)
B=$(ssh -o BatchMode=yes user1@10.4.25.63 "cat ~/r11x/der/ledger_r8b.jsonl 2>/dev/null" | f)
C=$(ssh -o BatchMode=yes gvlab2.iiit.ac.in "cat /home/projects/long-horizon/naren_workspace/r11/bl_audit/expB_gen/der/ledger_r8b.jsonl 2>/dev/null" | f)
python3 - "$A" "$B" "$C" <<'P'
import sys
L=[x.split() for x in sys.argv[1:]]
u=sorted(t for l in L for t in l[1:])
print(len(u), u[39] if len(u)>=40 else 'none', 'gvlab:'+L[0][0], 'bw:'+L[1][0], 'g2:'+L[2][0])
P
