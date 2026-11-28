#!/usr/bin/env python3
"""R10.5 feasibility metrics (labels joined only after predictions are sealed).
    python3 feas_metrics.py seal SCORES_DIR                       -> SCORES_DIR/SEAL_scores.json
    python3 feas_metrics.py metrics SCORES_DIR ANNEX_DIR OUT.json  (threshold 0.5; seed s0 primary for baselines; ours = final stage-B Y p_noop)"""
import collections, hashlib, json, math, sys, time
from pathlib import Path

import numpy as np

METHODS = ["piginet", "grn", "scnet"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jl(p):
    return [json.loads(l) for l in open(p)]


def scores(sd):
    sd = Path(sd)
    B = {r["root_id"]: r for r in jl(sd / "baselines_feas3d.jsonl")}
    O = {r["root_id"]: r["p_noop"] for r in jl(sd / "ours/FINAL/feasall_3d.jsonl")}
    return B, O


def seal(sd):
    sd = Path(sd)
    files = [sd / "baselines_feas3d.jsonl", sd / "ours/FINAL/feasall_3d.jsonl"]
    S = {"sealed_utc": time.strftime("%FT%TZ", time.gmtime()), "files": {str(f): sha(f) for f in files}, "statement": "sealed before labels were joined"}
    (sd / "SEAL_scores.json").write_text(json.dumps(S, indent=1)); print(json.dumps(S, indent=1))


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def auroc(y, p):
    y, p = np.asarray(y), np.asarray(p, float)
    pos, neg = p[y == 1], p[y == 0]
    if not len(pos) or not len(neg):
        return None
    r = np.argsort(np.argsort(np.concatenate([pos, neg]))) + 1.0
    allp = np.concatenate([pos, neg])
    for v in np.unique(allp):                                       # average ranks for ties
        m = allp == v; r[m] = r[m].mean()
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def auprc(y, p):
    y, p = np.asarray(y), np.asarray(p, float)
    o = np.argsort(-p, kind="stable"); y = y[o]
    tp = np.cumsum(y); prec = tp / np.arange(1, len(y) + 1)
    return float((prec * y).sum() / max(1, y.sum()))


def ece(y, p, bins=10):
    y, p = np.asarray(y), np.asarray(p, float)
    e = 0.0
    for i in range(bins):
        m = (p >= i / bins) & (p < (i + 1) / bins) if i < bins - 1 else (p >= i / bins)
        if m.any():
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


def boot(fams, fn, n=2000, seed=0):
    g = np.random.default_rng(seed); keys = sorted(fams); vals = []
    for _ in range(n):
        idx = [fams[keys[i]] for i in g.integers(0, len(keys), len(keys))]
        v = fn([x for b in idx for x in b])
        if v is not None:
            vals.append(v)
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)]


def metrics(sd, ad, out):
    B, O = scores(sd)
    P = {r["root_id"]: r for r in jl(Path(ad) / "private_feas3d.jsonl")}
    res = {"threshold": 0.5, "seal": json.loads((Path(sd) / "SEAL_scores.json").read_text()), "annex_seal": json.loads((Path(ad) / "SEAL_feas3d.json").read_text())}
    for subset, ids in (("primary_certified", [k for k in P if P[k]["y"] is not None]), ("unknown_only", [k for k in P if P[k]["y"] is None])):
        if subset == "unknown_only":
            res[subset] = {"n": len(ids), "predicted_feasible_rate": {m: float(np.mean([B[k][f"{m}_s0"] >= .5 for k in ids])) for m in METHODS} |
                           {"ours": float(np.mean([O[k] >= .5 for k in ids]))}}
            continue
        y = [P[k]["y"] for k in ids]
        fam = collections.defaultdict(list)
        for i, k in enumerate(ids):
            fam[P[k]["family"]].append(i)
        out_m = {}
        get = {**{m: (lambda k, m=m: B[k][f"{m}_s0"]) for m in METHODS}, "ours": lambda k: O[k]}
        for m, f in get.items():
            p = [f(k) for k in ids]
            yp = [int(x >= .5) for x in p]
            tp = sum(a and b for a, b in zip(y, yp)); fp = sum((not a) and b for a, b in zip(y, yp)); tn = sum((not a) and (not b) for a, b in zip(y, yp)); fn = sum(a and (not b) for a, b in zip(y, yp))
            ix = lambda s, p=p: ([y[i] for i in s], [p[i] for i in s])  # noqa: E731
            out_m[m] = {"TP": tp, "FP": fp, "TN": tn, "FN": fn, "TPR": round(tp / max(1, tp + fn), 3), "TPR_ci": wilson(tp, tp + fn), "TNR": round(tn / max(1, tn + fp), 3),
                        "TNR_ci": wilson(tn, tn + fp), "AUROC": round(auroc(y, p), 3), "AUROC_ci": boot(fam, lambda s: auroc(*ix(s))), "AUPRC": round(auprc(y, p), 3),
                        "AUPRC_ci": boot(fam, lambda s: auprc(*ix(s))), "ECE10": round(ece(y, p), 3), "accuracy": round((tp + tn) / len(y), 3)}
            if m != "ours":
                po = [O[k] for k in ids]
                out_m[m]["AUROC_minus_ours"] = round(auroc(y, p) - auroc(y, po), 3)
                out_m[m]["AUROC_minus_ours_ci"] = boot(fam, lambda s: (lambda a, b: None if a is None or b is None else a - b)(auroc(*ix(s)), auroc([y[i] for i in s], [po[i] for i in s])))
                out_m[m]["seed_AUROC"] = {s: round(auroc(y, [B[k][f"{m}_s{s}"] for k in ids]), 3) for s in (0, 1, 2)}
        res[subset] = {"n": len(ids), "pos": sum(y), "neg": len(y) - sum(y), "prevalence": round(sum(y) / len(y), 3), "families": len(fam), "methods": out_m}
    Path(out).write_text(json.dumps(res, indent=1))
    print(json.dumps({m: {k: v for k, v in d.items() if k in ("TP", "FP", "TN", "FN", "TPR", "TNR", "AUROC", "AUROC_ci", "AUPRC", "ECE10")} for m, d in res["primary_certified"]["methods"].items()}, indent=1))


if __name__ == "__main__":
    {"seal": lambda: seal(sys.argv[2]), "metrics": lambda: metrics(*sys.argv[2:5])}[sys.argv[1]]()
