"""R12 DATA: assemble TRAIN/VAL from existing R11 roots + R12 derivations under R12_DATA_RULES.md (incl. amendments).
    python3 build_manifest.py STAGE   (STAGE = stage1 | final)
Inputs (laptop mirror, refreshed by sync.sh): work/EXISTING_AUDIT.json, work/existing/*, work/r12der/<dir>/{ledger_r8b.jsonl,roots/},
work/gen_v4{val,trainA,trainB}/ (parents), work/TEST_FAMILIES.json (R12 sealed TEST families/sigs, may be empty before TEST exists).
Outputs: /home/naren/kgt3_runs/r12/data/R12_DATASET_MANIFEST.json, work/roots_pub/{train,val}/<id>.json, reports in $R/data/."""
import collections, hashlib, json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import excl, sig

STAGE = sys.argv[1]
CUTOFF = '2026-11-30T20:30:00Z'   # amendment 3
D = '/home/naren/kgt3_runs/r12/data'
W = f'{D}/work'
HERE = os.path.dirname(os.path.abspath(__file__))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
ex = excl.load()
TF = json.load(open(f'{W}/TEST_FAMILIES.json')) if os.path.exists(f'{W}/TEST_FAMILIES.json') else {'fam': [], 'sig': [], 'ids': []}
test_fam, test_sig = set(TF['fam']), set(TF['sig'])
dropped = []
rows = []

MVAL = set(json.load(open(f'{W}/excl/METHOD_VAL_IDS.json')))
# ---- existing R11 roots
for o in json.load(open(f'{W}/EXISTING_AUDIT.json')):
    src_dir = {'expB_new40': 'new40', 'expB_inventory39': 'inv39'}.get(o['source'])
    if src_dir is None:
        src_dir = {'gvlab': 'der_gvlab', 'blackwell': 'der_bw', 'gvlab2': 'der_g2'}[o['host']]
    p = f'{W}/existing/{src_dir}/{o["root_id"]}.json'
    mval = bool(set(o['lineage']) & MVAL)   # amendment 5: historical method-validation roots / descendants -> VAL
    rows.append({**o, 'local': p, 'kind': 'R11_' + o['source'], 'utc': o.get('utc', '2026-11-29T00:00:00Z'), 'pfam': None,
                 'r12_split_source': 'VAL' if mval else 'TRAIN', 'method_val_lineage': mval or None})

# ---- R12 derivations
PAR = {}
for g in ('gen_v4val', 'gen_v4trainA', 'gen_v4trainB1', 'gen_v4trainB2'):
    if os.path.isdir(f'{W}/{g}'):
        for l in open(f'{W}/{g}/ledger.jsonl'):
            r = json.loads(l)['root_id']; rec = json.load(open(f'{W}/{g}/roots/{r}.json'))
            PAR[r] = {'split': 'VAL' if g == 'gen_v4val' else 'TRAIN', 'sig': sig.sig_raw(rec), 'pfam': rec['ids'].get('parent_family_id')}
DERHOST = {'der_val': ('gvlab', '/home/nav/r12/data'), 'der_trainA': ('gvlab', '/home/nav/r12/data'), 'der_trainB1': ('gvlab', '/home/nav/r12/data'),
           'der_trainB2': ('gvlab2', '/home/projects/long-horizon/naren_workspace/r12/data')}
for dname in DERHOST:
    lp = f'{W}/r12der/{dname}/ledger_r8b.jsonl'
    if not os.path.exists(lp):
        continue
    for l in open(lp):
        r = json.loads(l)
        if not r.get('accepted'):
            continue
        rid = r['root_id']; p = f'{W}/r12der/{dname}/roots/{rid}.json'
        if r['utc'] > CUTOFF:
            dropped.append({'root_id': rid, 'why': ['after_CUTOFF']}); continue
        par = PAR[r['family']]
        ok = (any(x.get('x') == 1 for x in r.get('x_tries', [])) and (r.get('witness_y') or {}).get('y') == 1
              and str(r.get('label', '')).endswith('_MIN_UNKNOWN') and os.path.exists(p))
        rec = json.load(open(p)) if os.path.exists(p) else None
        anc = [rid, r['family'], r.get('parent_id', '')]
        sigs = ([sig.sig_raw(rec)] if rec else []) + [par['sig']]
        hits = excl.check(ex, [a for a in anc if a], {sig.fam(a) for a in anc if a}, sigs, [])   # amendment 2
        rows.append({'root_id': rid, 'L': r['K_child'], 'source': f'R12_derive_{dname}', 'kind': 'R12_derive', 'family': r['family'],
                     'lineage': [a for a in anc if a], 'host': DERHOST[dname][0], 'host_path': f'{DERHOST[dname][1]}/{dname}/roots/{rid}.json',
                     'local': p, 'sha256': sha(p) if rec else None, 'label': r.get('label'), 'utc': r['utc'], 'cpu_s_derive': r.get('cpu_s'),
                     'provenance_ok': ok, 'excl_hits': hits, 'sig': sigs[0] if rec else None, 'pfam': None, 'template_id': par['pfam'],
                     'r12_split_source': par['split']})

# ---- exclusions (§3), TEST disjointness, provenance
keep = []
for r in rows:
    why = list(r['excl_hits'])
    if not r['provenance_ok']: why.append('provenance')
    fams = set(sig.fam(a) for a in r['lineage']) | {r['family'], r.get('pfam')}
    if fams & test_fam: why.append('R12_TEST_family')
    if r['sig'] in test_sig: why.append('R12_TEST_sig')
    if why:
        dropped.append({'root_id': r['root_id'], 'why': why}); continue
    keep.append(r)
# ---- layout de-duplication (amendment 1): earliest utc, then id
keep.sort(key=lambda r: (r['utc'], r['root_id']))
seen, k2 = {}, []
for r in keep:
    if r['sig'] in seen:
        dropped.append({'root_id': r['root_id'], 'why': [f'layout_duplicate_of:{seen[r["sig"]]}']}); continue
    seen[r['sig']] = r['root_id']; k2.append(r)
keep = k2
# ---- split (§4)
val, train = [], []
vcount = collections.Counter()
for r in keep:
    if r['r12_split_source'] == 'VAL':
        key = (r['family'], 'K5' if r['L'] >= 5 else 'K4')
        if vcount[key] >= 1:
            dropped.append({'root_id': r['root_id'], 'why': ['VAL_family_cap']}); continue
        vcount[key] += 1; val.append(r)
    else:
        train.append(r)
fcount = collections.Counter()
t2 = []
for r in train:
    if r['kind'] == 'R12_derive':
        if fcount[r['family']] >= 3:
            dropped.append({'root_id': r['root_id'], 'why': ['TRAIN_family_cap3']}); continue
        fcount[r['family']] += 1
    t2.append(r)
train = t2
# VAL K5 top-up (only once VAL parents are exhausted: flag file written by sync.sh when der_val finished)
nmoved = 0
if (os.path.exists(f'{W}/VAL_PARENTS_EXHAUSTED') or STAGE == 'final') and sum(1 for r in val if r['L'] >= 5) < 20:   # amendment 3
    fams = sorted({r['family'] for r in train if r['L'] >= 5 and r['kind'] == 'R12_derive'},
                  key=lambda f: hashlib.sha256(f'R12-val|{f}'.encode()).hexdigest())
    for f in fams:
        if sum(1 for r in val if r['L'] >= 5) >= 20 or nmoved >= 10:
            break
        mv = [r for r in train if r['family'] == f]
        if nmoved + sum(1 for r in mv if r['L'] >= 5) > 10:
            continue
        nmoved += sum(1 for r in mv if r['L'] >= 5)
        train = [r for r in train if r['family'] != f]
        for r in mv: r['moved_to_val'] = True
        val += mv
for r in train: r['split'] = 'TRAIN'
for r in val: r['split'] = 'VAL'
# ---- family disjointness TRAIN vs VAL
lin = lambda rs: {r['family'] for r in rs} | {sig.fam(a) for r in rs for a in r['lineage']} | {r['sig'] for r in rs}
ftr, fva = lin(train), lin(val)
tmpl_overlap = len({r.get('template_id') for r in train if r.get('template_id')} & {r.get('template_id') for r in val if r.get('template_id')})
overlap = sorted(x for x in ftr & fva if x)
if overlap and STAGE != "dry": raise AssertionError(overlap)

# ---- publish
pub = f'{W}/roots_pub'
for s in ('train', 'val'):
    shutil.rmtree(f'{pub}/{s}', ignore_errors=True); os.makedirs(f'{pub}/{s}')
for r in train + val:
    shutil.copy(r['local'], f'{pub}/{r["split"].lower()}/{r["root_id"]}.json')
    assert sha(f'{pub}/{r["split"].lower()}/{r["root_id"]}.json') == r['sha256']
KEYS = ['root_id', 'L', 'split', 'family', 'template_id', 'lineage', 'kind', 'source', 'host', 'host_path', 'sha256', 'label', 'utc',
        'cpu_s_derive', 'provenance', 'moved_to_val', 'method_val_lineage']
def kc(rs): return dict(sorted(collections.Counter(f'L{r["L"]}' for r in rs).items()))
man = {'version': 'R12_DATASET_MANIFEST_' + STAGE, 'built_utc': __import__('time').strftime('%FT%TZ', __import__('time').gmtime()),
       'rules': 'approach_b_final/fig3_retarget/kgt3/r12/data/R12_DATA_RULES.md', 'rules_sha256': sha(f'{HERE}/R12_DATA_RULES.md'),
       'label_semantics': 'L = verified reference witness length; WITNESS_LEN_L_MIN_UNKNOWN; never a certified minimum',
       'counts': {'TRAIN': kc(train), 'VAL': kc(val), 'TRAIN_families': len({r['family'] for r in train}),
                  'VAL_families': len({r['family'] for r in val}), 'dropped': len(dropped)},
       'host_copies': {'gvlab2': '~/naren_workspace/r12/data/roots/{train,val}/', 'blackwell': '~/r12/data/roots/{train,val}/',
                       'gvlab': '/home/nav/r12/data/roots/{train,val}/', 'laptop': '/home/naren/kgt3_runs/r12/data/roots/{train,val}/'},
       'train_val_family_overlap': overlap, 'train_val_template_id_overlap_reported_only': tmpl_overlap,
       'roots': [{k: r.get(k) for k in KEYS if r.get(k) is not None} for r in sorted(train + val, key=lambda r: (r['split'], r['root_id']))],
       'dropped': dropped}
OUT = f'{W}/MANIFEST_DRY.json' if STAGE == 'dry' else f'{D}/R12_DATASET_MANIFEST.json'
json.dump(man, open(OUT, 'w'), indent=1)
if STAGE != 'dry':
    shutil.copy(OUT, f'{HERE}/R12_DATASET_MANIFEST.json')
print(json.dumps(man['counts'])); print('sha256', sha(OUT))
print(collections.Counter(w for d in dropped for w in [d['why'][0].split(':')[0]]))
