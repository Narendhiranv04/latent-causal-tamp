#!/usr/bin/env python3
"""R12 ordered-vs-assignment implementation gates (directive section 13) evaluated on the DEV / VAL gate run (gates.sh).  EVALUATOR side:
reads the gate private map (K, witness) only to stratify and to run positive controls; the planner never saw it.
    $PYG gate_check.py GATE_DIR CONFIG  -> JSON on stdout (one entry per gate: pass + evidence)"""
import collections, json, math, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = HERE.parent.parent
sys.path[:0] = [str(HERE), str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(KG / "r11"))
import compose as CP  # noqa: E402
import views as V  # noqa: E402
import anytime as AT  # noqa: E402
import pilot as PI  # noqa: E402

G, CFG = Path(sys.argv[1]), sys.argv[2]
PV = json.loads((G / "PRIVATE_gate.json").read_text())
recs = [r for f in sorted((G / "plan").glob("trace_*.jsonl")) for r in PI.jl(f)]
rows = dict(AT.roster(G / "PUBLIC_gate.jsonl"))
out = {}


def gate(gid, name, ok, **ev):
    out[f"G{gid:02d}"] = {"gate": name, "pass": bool(ok), **ev}


def succ(r):
    return (r.get("X") or {}).get("x") == 1 and (r.get("Y") or {}).get("y") == 1 and (r.get("REPLAY") or {}).get("replay") == 1


# G1 positive controls: existing verified witness orders under both reset contracts
pc = {r["key"]: r for r in PI.jl(G / "phys_witness.jsonl") if not r.get("censored")}
pcs = collections.Counter((k.split("|")[1], succ(r)) for k, r in pc.items())
n_single = sum(1 for k in pc if "|SINGLETON|" in k)
gate(1, "known executable positive controls (existing witnesses) verify", n_single >= 12 and pcs[("SINGLETON", True)] >= 1,
     counts={f"{a}:{'OK' if b else 'FAIL'}": v for (a, b), v in sorted(pcs.items())},
     note="SINGLETON = q_ref after every relocation (Variant A contract); CHAINED = witness chained execution (m <= 3). A witness may legitimately fail under the singleton reset contract; the gate requires the pipeline to run and to verify positives.")

# G2 / G3 lengths 1..5 and no hidden K = 3 limit
by = collections.defaultdict(list)
for r in recs:
    by[r["arm"]].append(r)
lens = {a: dict(collections.Counter(len(r["plan"]["seq"] or []) for r in L)) for a, L in by.items()}
Kcov = sorted({PV[r["root_id"]]["K"] for r in recs})
gate(2, "operates on reference lengths 1-5 (both arms, 15 roots x 2 arms)", Kcov == [1, 2, 3, 4, 5] and all(len(L) == 15 for L in by.values()), K_covered=Kcov, returned_lengths=lens)
ev_sizes = {a: sorted({int(k) for r in L for k in (r["plan"].get("per_size") or {})}) for a, L in by.items()}
heff = sorted({r["H_eff"] for r in recs})
gate(3, "no hidden K = 3 restriction (sizes > 3 evaluated / returned; H_eff up to 12)", all(max(v) > 3 for v in ev_sizes.values()) and max(heff) > 5,
     evaluated_sizes=ev_sizes, H_eff=heff, max_returned={a: max(int(k) for k in v) for a, v in lens.items()})

# G4 action representation; G5 hypothetical scene updates
bad4, bad5 = [], []
for r in recs:
    row, p = rows[r["root_id"]], r["plan"]
    D4 = {int(k): v for k, v in (p.get("D4") or {}).items()}
    for o, d in p["seq"] or []:
        if o not in D4 or d not in D4[o] or o == int(row["inputs"]["tid"]):
            bad4.append([r["root_id"], r["arm"], o, d])
    seq = p["seq"] or []
    for j in range(len(seq)):
        S = V.rebase(row, sorted(seq[:j]))
        for o, d in seq[:j]:
            if S["inputs"]["cells0"][o] != d:
                bad5.append([r["root_id"], j])
        moved = {o for o, _ in seq[:j]}
        if any(S["inputs"]["cells0"][i] != c for i, c in enumerate(row["inputs"]["cells0"]) if i not in moved):
            bad5.append([r["root_id"], j, "unmoved changed"])
jobs = json.loads((G / "plan/jobs.json").read_text()) if (G / "plan/jobs.json").exists() else []
sel = {s_["job"]: s_ for s_ in json.loads((G / "plan/selection.json").read_text()) if s_.get("status") == "QUEUED"} if (G / "plan/selection.json").exists() else {}
bad4j = []
for j in jobs:
    ids = rows[j["root_id"]]["inputs"]["ids"]; sj = sel[j["key"]]
    want = [[ids[o], [d // 6, d % 6]] for o, d in sj["seq"]]
    if [[a, list(b)] for a, b in j["order"]] != want:
        bad4j.append(j["key"])
gate(4, "action representation: (object index, cell) in the frozen D4 pool, target never moved, evaluator names / (row, col) match", not bad4 and not bad4j and bool(jobs),
     bad=bad4[:5], bad_jobs=bad4j[:5], n_jobs=len(jobs))
gate(5, "hypothetical scene updates (views.rebase: moved objects at their cells, others unchanged)", not bad5, bad=bad5[:5])

# G6 / G7 energies recomputed from scratch with a FRESH model instance (no planner cache)
cfg_json, fz, _, _ = AT.load_models(CFG)
fz.prop_mode = cfg_json["prop_GA"]
bad6, n6 = [], 0
for r in recs:
    p, row = r["plan"], rows[r["root_id"]]
    if p["decision"] != "REPAIR":
        continue
    fz.reset(); fz.caps = {}
    seq = [tuple(a) for a in p["seq"]]
    y = fz.y_global(row, [sorted(map(list, seq))])[0]
    if r["arm"] == "A-ORDERED":
        F = sum(-math.log(max(CP.EPS, fz.score(V.rebase(row, sorted(map(list, seq[:j]))), [[list(seq[j])]])[0]["px"])) for j in range(len(seq)))
        E = F - math.log(max(CP.EPS, y))
        okp = p["partition"] == [1] * len(seq)
    elif len(seq) <= 3:
        E = -math.log(max(CP.EPS, fz.score(row, [list(map(list, seq))])[0]["p11"])); okp = p["partition"] == [len(seq)]
    else:
        F, i = 0.0, 0
        for g in p["partition"]:
            F += -math.log(max(CP.EPS, fz.score(V.rebase(row, sorted(map(list, seq[:i]))), [list(map(list, seq[i:i + g]))])[0]["px"])); i += g
        E = F - math.log(max(CP.EPS, y)); okp = max(p["partition"]) <= 3 and max(p["partition"]) >= 2
    n6 += 1
    if abs(E - p["E"]) > 1e-5 or not okp:
        bad6.append({"root": r["root_id"], "arm": r["arm"], "E_plan": p["E"], "E_recomputed": E, "partition": p["partition"]})
gate(6, "sequence / partition energies equal an independent recomputation (A: sum singleton -log pX + -log Y; B: p11 or chunk DP energy)", not bad6 and n6 > 0, n=n6, bad=bad6[:5])
xy = all((r["plan"]["counters"] or {}).get("y_unique", 0) > 0 and (r["plan"]["counters"] or {}).get("x_unique", 0) > 0 for r in recs)
gate(7, "X and Y both queried and both enter the energy (A: endpoint Y every node, never a prune)", xy and not bad6,
     note="E includes -log Y_global(endpoint); intermediate low Y is a reward, not a prune (unit test test_returns_designed_length_k)")

# G8 / G9 reset boundaries and physical verification / continuous replay
ph = {r["key"]: r for r in PI.jl(G / "plan/phys.jsonl") if not r.get("censored")}
bad8, n8 = [], 0
for j in jobs:
    sj = sel[j["key"]]
    want = list(range(1, len(sj["seq"]) + 1)) if j["arm"] == "A-ORDERED" else [sum(sj["partition"][:i + 1]) for i in range(len(sj["partition"]))]
    if j["bounds"] != want or (j["arm"] == "A-ORDERED" and sj["partition"] != [1] * len(sj["seq"])):
        bad8.append(j["key"])
    r = ph.get(j["key"])
    if r and (r.get("X") or {}).get("x") == 1:
        nconn = sum(1 for t in r["X"].get("trace") or [] if t.get("kind") == "connector")
        if nconn != len(j["bounds"]):
            bad8.append(["connectors", j["key"], nconn, j["bounds"]])
        n8 += 1
gate(8, "robot reference-configuration (q_ref) boundaries: A after every relocation; B at chunk ends; connectors in the physical trace match", not bad8 and n8 > 0, n_checked=n8, bad=bad8[:5])
stat = collections.Counter((j["arm"], "OK" if succ(ph[j["key"]]) else ("XFAIL" if (ph[j["key"]].get("X") or {}).get("x") != 1 else "YFAIL_OR_REPLAY"))
                           for j in jobs if j["key"] in ph)
gate(9, "physical verification + continuous replay run on both arms' plans (R11_EXT_12 contract)", len(ph) == len(jobs) and len(jobs) > 0,
     verified=len(ph), jobs=len(jobs), outcomes={f"{a}:{b}": v for (a, b), v in sorted(stat.items())})

# G10 no ground-truth access
opened = set()
for f in (G / "plan").glob("OPEN_AUDIT_*.json"):
    opened |= set(json.loads(f.read_text()))
leak = sorted(p for p in opened if any(t in p for t in ("eval_inputs", "PRIVATE", "teacher", "phys", "witness")))
tok = sorted({b for r in recs for b in PI.TR.scan_tokens({k: v for k, v in r.items() if k != "events"})})
gate(10, "no ground-truth repair information opened or present in planner records", not leak and not tok and bool(opened), opened_bad=leak, tokens=tok, n_opened=len(opened))

# G11 checkpoint loading (R10_STRICT manifest-hash assertion at load)
gate(11, "frozen checkpoints loaded under R10_STRICT sha256 assertion", os.environ.get("R10_STRICT") == "1",
     shas={k: os.environ.get(k) for k in ("R7_SHA_X_3D", "R7_SHA_CVAE_3D", "R7_SHA_BASE_3D")}, spec=cfg_json["spec"])

# G12 cache keys / no stale reuse: root R2 planned after R1 in one process == R2 alone in a fresh process (deterministic readout cap)
two = {(r["root_id"], r["arm"]): r for r in PI.jl(G / "cap/two.jsonl")}
one = {(r["root_id"], r["arm"]): r for r in PI.jl(G / "cap/one.jsonl")}
cmp = []
for k in one:
    a, b = one[k]["plan"], two.get(k, {}).get("plan")
    same = b is not None and a["decision"] == b["decision"] and a["seq"] == b["seq"] and a["partition"] == b["partition"] and abs((a["E"] or 0) - (b["E"] or 0)) < 1e-9 \
        and one[k]["search"]["n_evals"] == two[k]["search"]["n_evals"]
    cmp.append({"key": list(k), "identical": same, "stop": a["stop"]})
gate(12, "cache keys: no stale cross-root reuse (R2 after R1 in-process == R2 fresh; readout-capped, deterministic)", cmp and all(c["identical"] for c in cmp), rows=cmp)

# G13 timeout / abstention / failure accounting
dec = collections.Counter((r["arm"], r["plan"]["decision"], bool(r["plan"]["budget_stop"])) for r in recs)
over = max(r["plan"]["deadline_overrun_s"] for r in recs)
recon = all(r["recon_final_ok"] for r in recs)
gate(13, "timeout / abstention accounting (decision x budget_stop; deadline overrun bounded; final pick == offline reconstruction)", over <= 2.0 and recon,
     decisions={f"{a}|{d}|stop={s}": v for (a, d, s), v in sorted(dec.items())}, max_overrun_s=over, recon_final_ok=recon)

# G14 resume
st = (G / "resume/state.txt").read_text() if (G / "resume/state.txt").exists() else ""
rr = PI.jl(G / "resume/r.jsonl")
keys = [(r["root_id"], r["arm"]) for r in rr]
gate(14, "resume: killed run restarts, skips finished (root, arm), no duplicates", len(keys) == 4 and len(set(keys)) == 4 and "killed" in st, state=st.strip(), n=len(keys))

# G15 split separation
bench = set()
for f in os.environ.get("OVA_BENCH_ROSTERS", "").split(","):
    if f and Path(f).exists():
        bench |= {json.loads(l)["root_id"] for l in open(f)}
tracks = collections.Counter(v.get("track") for v in PV.values())
gate(15, "gate roots are DEV / VAL only and disjoint from every benchmark roster", bench and not (set(PV) & bench) and set(tracks) <= {"VAL_STOP_DEV", "DEV_EXPOSED"},
     tracks=dict(tracks), n_bench_ids=len(bench), overlap=sorted(set(PV) & bench))
out["ALL_PASS"] = all(v["pass"] for k, v in out.items() if k.startswith("G"))
print(json.dumps(out, indent=1, default=str))
