"""R12 DATA: family + layout-signature helpers (raw 3D roots and public rows)."""
import hashlib, json, re

FAM_RE = re.compile(r'^(3ds66-[^-]+-w\d+-s\d+)')


def fam(root_id):
    """Lineage family of a root id (R11 audit convention): 3ds66-<ns>-wNNNN-sNNN prefix, else the id itself."""
    m = FAM_RE.match(root_id)
    return m.group(1) if m else root_id


def _h(items):
    return hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()[:16]


def sig_raw(rec):
    """Order-free layout signature of a raw root: (cell, size, height) of every object, target cell, goal cell."""
    cells = rec['initial_cells']
    objs = sorted((cells[o['id']][0] * 6 + cells[o['id']][1], round(o['size'], 4), round(o['height'], 4)) for o in rec['objects'])
    t = cells['t0']
    return _h([objs, t[0] * 6 + t[1], rec['goal'][0] * 6 + rec['goal'][1]])


def sig_public(row):
    i = row['inputs']
    objs = sorted((int(c), round(a[2], 4), round(a[3], 4)) for c, a in zip(i['cells0'], i['attrs']))
    return _h([objs, int(i['cells0'][int(i['tid'])]), int(i['goal_cell'])])


def sig_occ(cells_rc):
    """Occupancy-only signature (cells of all objects incl. target) - coarse near-duplicate check."""
    return _h(sorted(r * 6 + c for r, c in cells_rc))


def csig_raw(rec):
    """Cell-level signature (amendment 4): occupied cells + target cell + goal cell, ignoring object sizes."""
    c = rec['initial_cells']; t = c['t0']
    return _h(['C', sorted(r * 6 + q for r, q in c.values()), t[0] * 6 + t[1], rec['goal'][0] * 6 + rec['goal'][1]])


def csig_public(row):
    i = row['inputs']
    return _h(['C', sorted(int(x) for x in i['cells0']), int(i['cells0'][int(i['tid'])]), int(i['goal_cell'])])
