#!/usr/bin/env python3
"""R10.5 TEST_FEAS_3D annex: every labelled scene of the dispatched feasgen jobs (POSITIVE / NEGATIVE_CERTIFIED primary; UNKNOWN separate);
exact-geometry collisions with any registered release scene excluded + ledgered.  Public rows (public view only) and the private label index
are separate files; the annex is sealed before any predictor is run.     $PYG feasannex.py FEAS_RUN RELEASE OUT"""
import collections, hashlib, json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent.parent), str(HERE)]
import contracts as CT  # noqa: E402
from inventory import geom_fp  # noqa: E402


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(run, rel, out):
    run, rel, out = Path(run), Path(rel), Path(out); out.mkdir(parents=True, exist_ok=True)
    reg = {json.loads(l)["geom_fp"] for l in open(rel / "registry.jsonl") if json.loads(l)["domain"] == "3d"}
    led = [json.loads(l) for l in open(run / "ledger.jsonl")]
    pub, prv, unk, c = [], [], [], collections.Counter()
    seen = set()
    for e in sorted(led, key=lambda e: e["job"]):
        c[e["status"]] += 1
        if e["status"] == "REJECTED":
            continue
        rec = json.loads((run / "roots" / f"{e['root_id']}.json").read_text())
        v = CT.view3d(rec); g = geom_fp(v)
        if g in reg or g in seen:
            c["excluded_geometry_collision"] += 1; continue
        seen.add(g)
        row = {"root_id": e["root_id"], "domain": "3d", "inputs": v}
        p = {"root_id": e["root_id"], "status": e["status"], "y": 1 if e["status"] == "POSITIVE" else 0 if e["status"] == "NEGATIVE_CERTIFIED" else None,
             "negative_kind": e.get("negative_kind"), "family": e["family"], "template_K": e["template_K"], "n_obj": len(v["ids"]),
             "path": str(run / "roots" / f"{e['root_id']}.json"), "geom_fp": g}
        (pub if p["y"] is not None else unk).append(row); prv.append(p)
    for name, rows in (("public_feas3d.jsonl", pub), ("public_feas3d_unknown.jsonl", unk), ("private_feas3d.jsonl", prv)):
        (out / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
    S = {"track": "TEST_FEAS_3D", "sealed_utc": time.strftime("%FT%TZ", time.gmtime()), "protocol_sha256": sha(HERE / "FEAS_PROTOCOL.json"),
         "ledger_sha256": sha(run / "ledger.jsonl"), "ledger_counts": dict(c), "n_primary": len(pub), "n_unknown": len(unk),
         "n_pos": sum(p["y"] == 1 for p in prv), "n_neg_certified": sum(p["y"] == 0 for p in prv), "families": len({p["family"] for p in prv}),
         "files": {n: sha(out / n) for n in ("public_feas3d.jsonl", "public_feas3d_unknown.jsonl", "private_feas3d.jsonl")},
         "statement": "sealed before any feasibility predictor was run on these scenes"}
    (out / "SEAL_feas3d.json").write_text(json.dumps(S, indent=1))
    print(json.dumps(S, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
