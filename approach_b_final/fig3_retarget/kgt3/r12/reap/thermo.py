#!/usr/bin/env python3
"""R12 thermal-adaptive parallelism controller for one REAP training run on gvlab2 (user decision 2026-11-30).
Keeps Tctl (k10temp, = hottest CCD; the guard sensor) below 85 C by changing the number of ACTIVE collection workers (0..N) instead
of killing the run.  Workers are pinned (taskset of the run) to CPUs 0-11 = physical cores 0-11 of CCD0/CCD1, never SMT siblings; CCD2/3
untouched.  Soft control at episode boundaries: <ctrl>/off_<rank> makes worker <rank> wait before its next episode.
  Tctl >= HI (83): deactivate one worker (>= HOLD_S since the last change)        Tctl < LO (78) for HOLD_S: activate one
  Tctl >= GUARD (85): FREEZE = SIGSTOP the whole run process group (trainer included) + bump <ctrl>/freeze_epoch (episodes in flight
                      are discarded by the patched worker); unfreeze (SIGCONT) when Tctl < LO, with the active count halved.
  every ROT_S: rotate one inactive worker in / the longest-active out, so all N samplers progress.
Logs one JSON line every LOG_S to <ctrl>/thermo.jsonl (Tctl, Tccd*, active, frozen, last R12STAT of the run log).
  thermo.py CTRL PGID RUNLOG N [A0]      stop: touch CTRL/STOP_THERMO (the run itself is not touched)"""
import json, os, re, signal, sys, time
from pathlib import Path
C, PGID, LOG, N = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]); A = int(sys.argv[5]) if len(sys.argv) > 5 else 2
HI, LO, GUARD, HOLD_S, ROT_S, LOG_S, DT = 83.0, 78.0, 85.0, 60, 900, 180, 5
C.mkdir(parents=True, exist_ok=True)

def temps():
    for h in Path("/sys/class/hwmon").iterdir():
        try:
            if (h / "name").read_text().strip() != "k10temp": continue
            out = {}
            for f in h.glob("temp*_input"):
                lab = (h / f.name.replace("_input", "_label")).read_text().strip()
                out[lab] = int(f.read_text()) / 1000
            return out
        except OSError:
            continue
    return {"Tctl": 99.0}

def alive():
    try: os.killpg(PGID, 0); return True
    except OSError: return False

def setact(order, a):
    for k, r in enumerate(order):
        p = C / f"off_{r}"
        if k < a: p.unlink(missing_ok=True)
        else: p.touch()

def last_stat():
    try:
        with open(LOG, "rb") as f:
            f.seek(max(0, os.path.getsize(LOG) - 200000)); txt = f.read().decode(errors="ignore")
        m = re.findall(r"R12STAT (.*)", txt); it = re.findall(r"\n(\d+) (\d+) q_loss", txt)
        return {"r12stat": m[-1] if m else None, "last_iter_chunks": it[-1] if it else None}
    except OSError:
        return {}

order = list(range(N)); setact(order, A)
fe = int((C / "freeze_epoch").read_text()) if (C / "freeze_epoch").exists() else 0
(C / "freeze_epoch").write_text(str(fe))
frozen, t_change, t_low, t_rot, t_log = False, time.time(), None, time.time(), 0.0
while alive() and not (C / "STOP_THERMO").exists():
    T = temps(); tc = T.get("Tctl", 99.0); now = time.time(); ev = None
    if tc >= GUARD and not frozen:
        fe += 1; (C / "freeze_epoch").write_text(str(fe)); os.killpg(PGID, signal.SIGSTOP); frozen = True; ev = "FREEZE"
    elif frozen:
        if tc < LO:
            A = A // 2; setact(order, A); os.killpg(PGID, signal.SIGCONT); frozen = False; t_change = now; ev = f"UNFREEZE active={A}"
    else:
        if tc >= HI and A > 0 and now - t_change >= HOLD_S:
            A -= 1; setact(order, A); t_change = now; ev = f"DOWN active={A}"
        if tc < LO:
            t_low = t_low or now
            if A < N and now - t_low >= HOLD_S and now - t_change >= HOLD_S:
                A += 1; setact(order, A); t_change = now; t_low = now; ev = f"UP active={A}"
        else:
            t_low = None
        if 0 < A < N and now - t_rot >= ROT_S:
            order = order[1:] + order[:1]          # order[0] (longest active) out, order[A] (longest inactive) in
            setact(order, A); t_rot = now; ev = (ev or "") + f" ROTATE active={sorted(order[:A])}"
    if ev or now - t_log >= LOG_S:
        t_log = now
        rec = {"utc": time.strftime("%FT%TZ", time.gmtime()), **{k: round(v, 1) for k, v in T.items()}, "active": A,
               "active_ranks": sorted(order[:A]), "frozen": frozen, "freeze_epoch": fe, "event": ev, **last_stat()}
        with open(C / "thermo.jsonl", "a") as f: f.write(json.dumps(rec) + "\n")
    time.sleep(DT)
if frozen:
    try: os.killpg(PGID, signal.SIGCONT)
    except OSError: pass
with open(C / "thermo.jsonl", "a") as f: f.write(json.dumps({"utc": time.strftime("%FT%TZ", time.gmtime()), "event": "THERMO_EXIT", "run_alive": alive()}) + "\n")
