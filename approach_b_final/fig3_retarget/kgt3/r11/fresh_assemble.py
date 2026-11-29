#!/usr/bin/env python3
"""R11 A3 fresh-cohort assembly per R11_A3_SCHEDULE.md (frozen rule; no planner outcome is read).
    python3 fresh_assemble.py OUTDIR CUTOFF_UTC DER_LEDGER GEN_S_STATUS GEN_N_STATUS ROOTS_DIR
Long: one roster root per fresh parent family (pool A -> K4 child, pool B -> K5 child; R8B rule), accepted with utc <= CUTOFF, first 30 by utc.
Short: generator-accepted roots filling a slot (observed == slot class), utc <= CUTOFF, first 20 per class (K0, K1, K2, K3, NONE) by slot order.
Split: long sha256('R11-A2|'+parent) % 5 in {0,1} -> AUDIT else TEST; short sha256('R11-A2S|'+root_id) % 5 in {0,1} -> AUDIT else TEST.
ROOTS_DIR holds copies of every root file (<root_id>.json).  Writes PUBLIC_fresh.jsonl (root_id, domain, inputs = contracts.view3d) and
PRIVATE_fresh.json (evaluator only: path, goal, track, stratum, split, L_ref / class), plus SEAL.json."""
import collections, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import contracts as CT  # noqa: E402


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pool(p):
    return "A" if h("R8B-pool|" + p) % 2 == 0 else "B"


def jl(p):
    return [json.loads(l) for l in open(p) if l.strip()] if Path(p).exists() else []


def main(od, cutoff, der, gens, genn, roots):
    od = Path(od); od.mkdir(parents=True, exist_ok=True); roots = Path(roots)
    sel = []
    fam = {}
    for d in sorted(jl(der), key=lambda d: d["utc"]):
        want = (d["step"] == "K4" and pool(d["family"]) == "A") or d["step"] == "K5"
        if d.get("accepted") and want and d["utc"] <= cutoff and d["family"] not in fam:
            fam[d["family"]] = d
    for f, d in list(fam.items())[:30]:
        rid = d["root_id"]; rec = json.loads((roots / f"{rid}.json").read_text())
        L = len(rec["k45"]["witness"]["order"])
        sel.append({"root_id": rid, "track": "FRESH_LONG", "stratum": f"L{L}", "L_ref": L, "split": "AUDIT" if h("R11-A2|" + f) % 5 in (0, 1) else "TEST",
                    "family": f, "utc": d["utc"], "rec": rec})
    for stf in (gens, genn):                                                    # generator STATUS.json snapshot taken AT the cutoff (= accepted by then)
        fm = json.loads(Path(stf).read_text()).get("filled_map", {}) if Path(stf).exists() else {}
        per = collections.defaultdict(list)
        for slot, rid in fm.items():
            c = slot.split("-")[1]                                              # r11s-<K>-xxxx / r11n-xxxx
            per["NONE" if slot.startswith("r11n") else "K" + c].append((slot, rid))
        for S, L in per.items():
            for slot, rid in sorted(L)[:20]:
                p = roots / f"{rid}.json"
                if not p.exists():
                    continue
                sel.append({"root_id": rid, "track": "FRESH_SHORT", "stratum": S, "split": "AUDIT" if h("R11-A2S|" + rid) % 5 in (0, 1) else "TEST",
                            "slot": slot, "rec": json.loads(p.read_text())})
    pub, priv = od / "PUBLIC_fresh.jsonl", od / "PRIVATE_fresh.json"
    P = {}
    with open(pub, "w") as f:
        for s in sorted(sel, key=lambda s: hashlib.sha256(("R11-FRESH|" + s["root_id"]).encode()).hexdigest()):
            f.write(json.dumps({"root_id": s["root_id"], "domain": "3d", "inputs": CT.view3d(s["rec"])}) + "\n")
            P[s["root_id"]] = {k: v for k, v in s.items() if k != "rec"} | {"goal": s["rec"]["goal"], "path_basename": f"{s['root_id']}.json"}
    priv.write_text(json.dumps(P, indent=1))
    c = collections.Counter((v["track"], v["stratum"], v["split"]) for v in P.values())
    (od / "SEAL.json").write_text(json.dumps({"public": hashlib.sha256(pub.read_bytes()).hexdigest(), "private": hashlib.sha256(priv.read_bytes()).hexdigest(),
                                              "cutoff_utc": cutoff, "counts": {"|".join(k): n for k, n in sorted(c.items())}}, indent=1))
    print(json.dumps({"|".join(k): n for k, n in sorted(c.items())}, indent=0))


if __name__ == "__main__":
    main(*sys.argv[1:7])
