"""R12 DATA: exclusion sets (§3 of R12_DATA_RULES.md) and a per-root disjointness check."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sig

W = os.environ.get('R12_DATA_WORK', '/home/naren/kgt3_runs/r12/data/work')
PUB = ['public_comp.jsonl', 'PUBLIC_fresh.jsonl', 'public_r10t_3d.jsonl', 'public_r10u_3d.jsonl']


def load():
    ex = {'ids': {}, 'fam': {}, 'sig': {}, 'pfam': {}}
    for f in PUB:
        for l in open(f'{W}/excl/{f}'):
            r = json.loads(l)
            ex['ids'][r['root_id']] = f; ex['fam'][sig.fam(r['root_id'])] = f; ex['sig'][sig.sig_public(r)] = f
    S = json.load(open(f'{W}/split_v4.json'))
    for k, v in S['test'].items():
        for r in v:
            ex['ids'].setdefault(r, 'v4_test'); ex['fam'].setdefault(sig.fam(r), 'v4_test')
            p = f'{W}/v4raw/{r}.json'
            if os.path.exists(p):
                d = json.load(open(p)); ex['sig'].setdefault(sig.sig_raw(d), 'v4_test')
                ex['pfam'][d['ids'].get('parent_family_id')] = 'v4_test'
    # V4 TEST raw records of all public TEST_SHORT roots also give parent_family_id
    for f in PUB:
        for l in open(f'{W}/excl/{f}'):
            r = json.loads(l)['root_id']; p = f'{W}/v4raw/{r}.json'
            if os.path.exists(p):
                ex['pfam'].setdefault(json.load(open(p))['ids'].get('parent_family_id'), f)
    return ex


def check(ex, ids, fams, sigs, pfams, extra=None):
    """ids/fams/sigs/pfams: iterables for the root and its ancestors. Returns list of hits."""
    hits = []
    for i in ids:
        if i in ex['ids']: hits.append(f'id:{i}@{ex["ids"][i]}')
    for f in fams:
        if f in ex['fam']: hits.append(f'fam:{f}@{ex["fam"][f]}')
    for s in sigs:
        if s in ex['sig']: hits.append(f'sig:{s}@{ex["sig"][s]}')
    for p in pfams:
        if p and p in ex['pfam']: hits.append(f'pfam:{p}@{ex["pfam"][p]}')
    for name, st in (extra or {}).items():
        for f in list(fams) + list(pfams):
            if f in st: hits.append(f'{name}:{f}')
    return hits
