#!/usr/bin/env python3
"""Evaluator-side job builder for the R11 evaluator-extension validation (no planner involvement).
    $PY3D ext_jobs.py PILOT_DIR PRIVATE_PILOT.json BENCH_PUBLIC.jsonl BENCH_ROOTS_DIR OUT.json
(1) PARITY: 48 already-verified pilot checkpoint jobs (<= 6 relocations), 8 per length 1..6 by sha order -> rerun under R11_EXT_12; the
    X / Y / replay outcomes must equal the original contract's sealed records.
(2) GT6: every distinct pilot checkpoint plan with 7 relocations that the old contract could not verify.
(3) SYNTH_LONG: correctness of long sequences on the scenes with the most movers (BENCH_COMP public rows; evaluator-only construction):
    every eligible mover in index order to a distinct initially-vacant legal non-goal cell (ascending cell id, skipping cells whose
    destination is the original cell of a not-yet-moved object), lengths 7..min(12, movers), chunks of 3 (q_ref at each boundary), endpoint Y
    for t0; plus a drop_inner_connectors negative-control fixture on every synthetic job that executes.  These test plumbing / labelling
    (phase of failure, continuity, replay) for long sequences, NOT planner capability."""
import hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent), str(HERE.parent.parent / "r24"), str(HERE.parent.parent / "r3")]


def main(pd, private, bench, broots, out):
    import r6  # noqa: F401
    import jobs24 as J24
    pd = Path(pd); PV = json.loads(Path(private).read_text())
    jobs = json.loads((pd / "jobs.json").read_text())
    sel = json.loads((pd / "selection.json").read_text())
    by = {}
    for j in jobs:
        by.setdefault(len(j["order"]), []).append(j)
    out_j = []
    for L in range(1, 7):
        for j in sorted(by.get(L, []), key=lambda j: hashlib.sha256(("R11EXT|" + j["key"]).encode()).hexdigest())[:8]:
            out_j.append({**j, "key": "EXTPAR|" + j["key"], "orig_key": j["key"], "ext_kind": "PARITY"})
    pub = {json.loads(l)["root_id"]: json.loads(l) for l in open(pd / "PUBLIC.jsonl")}
    seen = set()
    for s in sel:
        if s["status"] == "UNVERIFIABLE_CONTRACT_GT6":
            k = (s["root_id"], json.dumps(s["seq"]), json.dumps(s["partition"]))
            if k in seen:
                continue
            seen.add(k)
            ids = pub[s["root_id"]]["inputs"]["ids"]; b = []; t = 0
            for g in s["partition"]:
                t += g; b.append(t)
            out_j.append({"key": f"EXTGT6|{s['root_id']}|{json.dumps(s['seq'])}|{json.dumps(b)}", "root_id": s["root_id"], "path": PV[s["root_id"]]["path"], "kind": "X_CHUNKED",
                          "order": J24.names("3d", ids, s["seq"]), "bounds": b, "y": {"target": "t0", "goal": PV[s["root_id"]]["goal"]}, "ext_kind": "GT6", "m": len(s["seq"])})
    rows = [json.loads(l) for l in open(bench)]
    def movers(r):
        inp = r["inputs"]; return [i for i in range(len(inp["ids"])) if i != int(inp["tid"])]
    rows = sorted(rows, key=lambda r: (-len(movers(r)), r["root_id"]))[:4]
    for r in rows:
        inp = r["inputs"]; mv = movers(r)
        occ = {int(c) for c in inp["cells0"]} | {int(inp["goal_cell"])}
        vac = sorted(int(c) for c in inp["legal_cells"] if int(c) not in occ)
        seq = [[o, d] for o, d in zip(mv, vac)]
        rec_path = str(Path(broots) / f"{r['root_id']}.json")
        goal = json.loads(Path(rec_path).read_text())["goal"]
        for L in range(7, min(12, len(seq)) + 1):
            s = seq[:L]; b = list(range(3, L, 3)) + [L]
            out_j.append({"key": f"EXTSYN|{r['root_id']}|{L}", "root_id": r["root_id"], "path": rec_path, "kind": "X_CHUNKED", "order": J24.names("3d", inp["ids"], s),
                          "bounds": b, "y": {"target": "t0", "goal": goal}, "ext_kind": "SYNTH_LONG", "m": L, "fixture": "drop_inner_connectors"})
    Path(out).write_text(json.dumps(out_j, indent=1))
    import collections
    print(len(out_j), collections.Counter(j["ext_kind"] for j in out_j), [(r["root_id"], len(movers(r))) for r in rows])


if __name__ == "__main__":
    main(*sys.argv[1:6])
