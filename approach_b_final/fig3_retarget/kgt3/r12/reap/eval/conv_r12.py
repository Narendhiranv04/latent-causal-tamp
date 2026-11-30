#!/usr/bin/env python3
"""REAP eval CSVs -> one prediction line per roster root (Approach B benchmark format).

    python3 conv_r12.py OUTROOT ROSTER.jsonl PRED.jsonl METHOD [--allow-missing]
R12: roster is an argument; result CSVs are found recursively (OUTROOT/**/*.csv) and must be uniquely named
<set>__<chunk>.csv by run_eval_r12.sh (D3 fix: the R11 copy step overwrote fresh chunk_00.csv with fresh2 chunk_00.csv);
a root appearing in two CSVs is an error; the method label is an argument.

decision: solved with no non-target relocation -> NOOP; solved with relocations -> REPAIR (all of them, executed order,
never truncated); not solved (timeout / budget / exhausted) or no result row -> ABSTAIN (abstain_reason).
moves = put(o, d) of every non-target o in plan order; the target's pick/put are excluded (target puts are kept in
target_puts; target_intermediate=True if the target is put anywhere but its goal before the end).
cpu_s = search wall_time of the root (single-threaded, pinned worker; REAP logs no per-root CPU time); measured
CPU of each chunk process tree is in OUTDIR/*.rusage.*.json.
"""
import csv, glob, json, re, sys
from pathlib import Path

W = Path("/home/projects/long-horizon/naren_workspace/r10/reap")
ACT = re.compile(r"\((pick|put) cyl_(\S+) shelf_interior__(\d+)_(\d+)\)")


def main():
    out, PUB, pred, METHOD = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    allow = "--allow-missing" in sys.argv
    if pred.exists():
        sys.exit(f"REFUSED: {pred} exists")
    pub = [json.loads(l) for l in open(PUB)]
    rows = {}
    files = sorted(glob.glob(str(out / "**" / "*.csv"), recursive=True))
    assert len({Path(f).name for f in files}) == len(files), "two result CSVs share a file name (D3 pattern)"
    for f in files:
        for r in csv.DictReader(open(f)):
            rid = r["problem"][:-5] if r["problem"].endswith(".pddl") else r["problem"]
            assert rid not in rows, f"duplicate result {rid}"
            r["_chunk"] = Path(f).stem
            rows[rid] = r
    miss = [p["root_id"] for p in pub if p["root_id"] not in rows]
    extra = set(rows) - {p["root_id"] for p in pub}
    assert not extra, f"results for roots outside the roster: {sorted(extra)[:5]}"
    if miss and not allow:
        sys.exit(f"{len(miss)} roster roots have no REAP result (rerun, or --allow-missing to ABSTAIN them)")
    lines, bad = [], []
    for p in pub:
        rid, inp = p["root_id"], p["inputs"]
        ids, tid, legal = inp["ids"], inp["tid"], set(int(c) for c in inp["legal_cells"])
        r = rows.get(rid)
        if r is None:
            lines.append(dict(root_id=rid, domain="3d", decision="ABSTAIN", moves=[], abstain_reason="no_result_eval_failed",
                              reap_status="missing", wall_s=None, cpu_s=None, method=METHOD))
            continue
        acts = [(a, o, int(rr), int(cc)) for a, o, cc, rr in ACT.findall(r["plan"])]   # shelf_interior__<col>_<row>
        n_tok = len([x for x in r["plan"].split(";") if x.strip()])
        if n_tok != len(acts):
            bad.append((rid, "unparsed plan actions"))
        moves, tputs, held = [], [], None
        for a, o, row, col in acts:
            if a == "pick":
                held = o
                continue
            if o != held:
                bad.append((rid, f"put of {o} while holding {held}"))
            held = None
            cell = row * 6 + col
            if o == ids[tid]:
                tputs.append(cell)
                continue
            if o not in ids:
                bad.append((rid, f"unknown object {o}"))
            if cell not in legal:
                bad.append((rid, f"destination {cell} not legal"))
            moves.append(dict(object_id=o, object_index=ids.index(o) if o in ids else None, destination_cell=cell))
        solved = int(r["solved"]) == 1
        goal = int(inp["goal_cell"])
        if solved and (not tputs or tputs[-1] != goal):
            bad.append((rid, "solved plan does not end with the target at its goal"))
        dec = ("REPAIR" if moves else "NOOP") if solved else "ABSTAIN"
        line = dict(root_id=rid, domain="3d", decision=dec, moves=moves if solved else [],
                    wall_s=float(r["wall_time"]), cpu_s=float(r["wall_time"]), cpu_s_basis="search wall_time, 1-thread worker",
                    reap_status=r["termination_reason"], solved=int(r["solved"]), n_expansions=int(r["expanded"]),
                    plan_steps=int(r["steps"]), n_relocations=len(moves), mp_calls=int(r["mp_calls"]),
                    total_filter_calls=int(r["total_filter_calls"]), infeasible_steps=int(r["infeasible_steps"]),
                    v0=float(r["v0"]) if r.get("v0") not in (None, "", "nan") else None,
                    target_puts=tputs, target_intermediate=len(tputs) > 1, plan_raw=r["plan"],
                    chunk=r["_chunk"], method=METHOD, checker=r.get("checker"), code_commit=r.get("code_commit"))
        if not solved:
            line["abstain_reason"] = r["termination_reason"]
            line["unsolved_partial_plan_moves"] = moves
        lines.append(line)
    assert len(lines) == len(pub) == len({l["root_id"] for l in lines})
    with open(pred, "w") as f:
        for l in lines:
            f.write(json.dumps(l) + "\n")
    from collections import Counter
    summ = dict(n=len(lines), decisions=dict(Counter(l["decision"] for l in lines)),
                status=dict(Counter(l["reap_status"] for l in lines)),
                repair_lengths=dict(Counter(l["n_relocations"] for l in lines if l["decision"] == "REPAIR")),
                target_intermediate=sum(bool(l.get("target_intermediate")) for l in lines), missing=len(miss),
                parse_issues=bad[:20], n_parse_issues=len(bad))
    print(json.dumps(summ))
    (pred.parent / (pred.stem + ".convert_summary.json")).write_text(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
