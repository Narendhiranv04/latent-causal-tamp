"""R12 DATA step 1: provenance + disjointness audit of the 120 existing R11 long roots (79 Exp B + 41 post-cutoff)."""
import collections, glob, hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import excl, sig

W = '/home/naren/kgt3_runs/r12/data/work/existing'
R11 = '/home/naren/Desktop/boltzmann_lfd/.claude/worktrees/r12/approach_b_final/fig3_retarget/kgt3/r11/baseline_audit'
E = json.load(open(f'{R11}/expB/EXPB_TRAINING_SET.json'))
CUT = E['cutoff_utc']
INVTXT = open(f'{R11}/expB_inventory.txt').read()
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
ex = excl.load()
out = []
# derivation children (r11x gvlab, r11y Blackwell, r11z gvlab2)
HOST = {'der_gvlab': ('gvlab', '/home/nav/r11x/der/roots', 'par_gvlab'), 'der_bw': ('blackwell', '/home/user1/r11x/der/roots', 'par_bw'),
        'der_g2': ('gvlab2', '/home/projects/long-horizon/naren_workspace/r11/bl_audit/expB_gen/der/roots', 'par_g2')}
new40 = {os.path.basename(p)[:-5] for p in glob.glob(f'{W}/new40/*.json')}
for d, (host, hp, pd) in HOST.items():
    for l in open(f'{W}/{d}/ledger_r8b.jsonl'):
        r = json.loads(l)
        if not r.get('accepted'):
            continue
        rid = r['root_id']; p = f'{W}/{d}/{rid}.json'
        prov_ok = (any(x.get('x') == 1 for x in r.get('x_tries', [])) and (r.get('witness_y') or {}).get('y') == 1
                   and str(r.get('label', '')).startswith('WITNESS_LEN_') and r.get('label', '').endswith('_MIN_UNKNOWN') and os.path.exists(p))
        rec = json.load(open(p)) if os.path.exists(p) else None
        par = f'{W}/{pd}/{r["family"]}.json'
        anc_ids = [rid, r['family'], r.get('parent_id', '')]
        sigs = [sig.sig_raw(rec)] if rec else []
        if os.path.exists(par): sigs.append(sig.sig_raw(json.load(open(par))))
        hits = excl.check(ex, anc_ids, {sig.fam(i) for i in anc_ids if i}, sigs, [])
        grp = 'expB_new40' if rid in new40 else ('post_cutoff41' if r['utc'] > CUT else 'UNEXPECTED_pre_cutoff_not_in_set')
        out.append({'root_id': rid, 'L': r['K_child'], 'source': grp, 'family': r['family'], 'lineage': anc_ids, 'host': host,
                    'host_path': f'{hp}/{rid}.json', 'sha256': sha(p) if rec else None, 'label': r.get('label'), 'utc': r['utc'],
                    'cpu_s_derive': r.get('cpu_s'), 'provenance_ok': prov_ok, 'excl_hits': hits, 'sig': sigs[0] if sigs else None})
# inventory 39
kmap = {}
for m in re.finditer(r'^(\S+)\|(K[\d/?]+) (\S+) (\S+) clean', INVTXT, re.M):
    kmap[m.group(3)] = m.group(1)
for rid in E['inventory_39']:
    p = f'{W}/inv39/{rid}.json'; rec = json.load(open(p))
    k45 = rec.get('k45')
    if k45:
        L = int(k45['label'].split('_')[2]); lab = k45['label']; prov = 'k45 A4 ledger witness (X=Y=1, shorter probe) recorded in root'
        ok = bool(k45.get('witness')) and lab.endswith('_MIN_UNKNOWN')
    else:
        L = int(rec.get('verified_K')) if str(rec.get('verified_K')).isdigit() else None
        m = re.search(rf'{re.escape(rid)}', INVTXT)
        src = kmap.get(rid, 'reap_raw_k4_ordered' if L == 4 and rid not in kmap else '?')
        if src == 'stage1_dev':
            L = int(re.search(rf'stage1_dev\|K(\d) {re.escape(rid)}', INVTXT).group(1))
        lab = f'WITNESS_LEN_{L}_MIN_UNKNOWN'; prov = f'{src}: R11-audited verified witness (R11_EXT_12 stage-1) / teacher label verified_K'
        ok = L is not None
    anc = [rid, rec['ids'].get('parent_root_id') or '', (k45 or {}).get('parent_root_id') or '']
    hits = excl.check(ex, [a for a in anc if a], {sig.fam(a) for a in anc if a}, [sig.sig_raw(rec)], [])   # amendment 2: template id not a family
    out.append({'root_id': rid, 'L': L, 'source': 'expB_inventory39', 'family': sig.fam([a for a in anc if a][-1]), 'template_id': rec['ids'].get('parent_family_id'),
                'lineage': [a for a in anc if a], 'host': 'gvlab2', 'host_path': f'/home/projects/long-horizon/naren_workspace/r11/bl_audit/expB/train_roots/{rid}.json',
                'sha256': sha(p), 'label': lab, 'provenance': prov, 'provenance_ok': ok, 'excl_hits': hits, 'sig': sig.sig_raw(rec)})
json.dump(out, open('/home/naren/kgt3_runs/r12/data/work/EXISTING_AUDIT.json', 'w'), indent=1)
c = collections.Counter((o['source'], o['L'], o['provenance_ok'], bool(o['excl_hits'])) for o in out)
for k, v in sorted(c.items(), key=str): print(v, k)
print('total', len(out))
for o in out:
    if o['excl_hits'] or not o['provenance_ok']: print('FLAG', o['root_id'], o['excl_hits'], o['provenance_ok'])
sigc = collections.Counter(o['sig'] for o in out); print('dup sigs', [s for s, n in sigc.items() if n > 1])
