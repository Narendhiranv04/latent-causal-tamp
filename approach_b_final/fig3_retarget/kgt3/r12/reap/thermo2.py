#!/usr/bin/env python3
"""R12 thermal-adaptive parallelism controller for concurrent REAP runs on gvlab2 (user decision 2026-11-30; CCD0/CCD1 only).
A global number G of ACTIVE collection workers (each pinned to its own physical core, never SMT siblings) is adjusted to keep Tctl
(k10temp; the 85 C guard sensor) below 85 C.  Slots j = 0..G-1 alternate CCD0/CCD1 (CPUs 0,6,1,7,2,8,3,9,4,10) and are dealt
round-robin to the runs; inactive workers wait before their next episode (<ctrl>/off_<rank>).  Trainers: run k main process pinned
to CPU 5 (k=0) / 11 (k=1).
  own = max(Tccd1, Tccd2) (REAP's CCD0/CCD1; main-session decision ~14:40Z): own >= 83 -> G-1 (>= 30 s since last change);
  own < 78 (and Tctl < 83) for 60 s -> G+1;  Tctl >= 85 -> FREEZE (SIGSTOP every run's process group,
  bump each <ctrl>/freeze_epoch so in-flight episodes are discarded); thaw when Tctl < 78 for 30 s, with G halved.
  Every 15 min each run rotates its active ranks so all samplers progress.  JSON log line every 3 min / on events.
  thermo2.py LOGDIR CTRL1:PGID1:LOG1:N1 [CTRL2:PGID2:LOG2:N2]      stop: touch LOGDIR/STOP_THERMO"""
import json, os, re, signal, sys, time
from pathlib import Path
LD = Path(sys.argv[1]); LD.mkdir(parents=True, exist_ok=True)
RUNS = []
for a in sys.argv[2:]:
    c, pg, lg, n = a.split(":"); fef = Path(c) / "freeze_epoch"
    RUNS.append(dict(ctrl=Path(c), pgid=int(pg), log=Path(lg), n=int(n), rot=0, fe=int(fef.read_text().strip() or 0) if fef.exists() else 0))
CPUS = [0, 6, 1, 7, 2, 8, 3, 9, 4, 10]; TCPU = [5, 11]
CCD = [[int(x) for x in g.split(",")] for g in os.environ.get("CCDS", "0,1,2,3,4;6,7,8,9,10").split(";")]
TCPU = [int(x) for x in os.environ.get("TCPU", "5,11").split(",")]; HOP_S = float(os.environ.get("HOP_S", "10")); PHASE = 0
# CCD hopping (added ~14:50Z): every HOP_S seconds each active worker's affinity moves to the other CCD (slot j -> CCD (j+PHASE)%2),
# so with one active worker each CCD works ~50 % of the time; a pure affinity change (no SIGSTOP, no lost wall time in the episode).
def cpu_of(j): return CCD[(j + PHASE) % 2][j // 2]
HI, LO, GUARD, HOLD_UP, HOLD_DN, HOLD_THAW, ROT_S, LOG_S, DT = float(os.environ.get("HI", "83")), float(os.environ.get("LO", "78")), 85.0, 60, 30, 30, 900, 180, 5
G = int(os.environ.get("G0", "2"))

def temps():
    for h in Path("/sys/class/hwmon").iterdir():
        try:
            if (h / "name").read_text().strip() != "k10temp": continue
            return {(h / f.name.replace("_input", "_label")).read_text().strip(): int(f.read_text()) / 1000 for f in h.glob("temp*_input")}
        except OSError: continue
    return {"Tctl": 99.0}

def alive(r):
    try: os.killpg(r["pgid"], 0); return True
    except OSError: return False

def procs(r):
    main, kids = None, []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit(): continue
        try:
            if os.getpgid(int(p.name)) != r["pgid"]: continue
            cmd = (p / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="ignore")
            st = (p / "stat").read_text(); ppid = int(st.rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError): continue
        if "scripts/train.py" in cmd: main = int(p.name)
        elif "spawn_main" in cmd: kids.append((int(p.name), ppid))
    ws = sorted(pid for pid, pp in kids if pp == main) if main else []
    return main, ws

def pin(pid, cpus):
    try:
        for t in Path(f"/proc/{pid}/task").iterdir(): os.sched_setaffinity(int(t.name), cpus)
    except OSError: pass

def last_stat(r):
    try:
        with open(r["log"], "rb") as f:
            f.seek(max(0, os.path.getsize(r["log"]) - 300000)); txt = f.read().decode(errors="ignore")
        m = re.findall(r"R12STAT (.*)", txt); it = re.findall(r"\n(\d+) (\d+) q_loss", txt)
        return {"r12stat": m[-1] if m else None, "iter_chunks": it[-1] if it else None, "discarded": txt.count("episode discarded")}
    except OSError: return {}

def apply():
    live = [r for r in RUNS if alive(r)]
    alloc = {id(r): [] for r in live}
    for j in range(min(G, len(CPUS))):
        if live: alloc[id(live[j % len(live)])].append(j)
    for k, r in enumerate(live):
        a = alloc[id(r)]; act = [(r["rot"] + i) % r["n"] for i in range(len(a))]
        for rk in range(r["n"]):
            p = r["ctrl"] / f"off_{rk}"
            if rk in act: p.unlink(missing_ok=True)
            else: p.touch()
        main, ws = procs(r)
        if main: pin(main, {TCPU[k % 2]})
        for rk, pid in enumerate(ws):
            pin(pid, {cpu_of(a[act.index(rk)])} if rk in act else {c for g in CCD for c in g})   # inactive (finishing an in-flight episode) stay on the worker CCD(s)
        r["act"] = act; r["cpus"] = a
    return live

frozen, t_change, t_low, t_rot, t_log, t_cool, t_hop = False, 0.0, None, time.time(), 0.0, None, time.time()
live = apply()
while any(alive(r) for r in RUNS) and not (LD / "STOP_THERMO").exists():
    T = temps(); tc = T.get("Tctl", 99.0); now = time.time(); ev = None
    own = max(T.get("Tccd1", 99.0), T.get("Tccd2", 99.0))     # REAP's own CCD0/CCD1 (main-session decision 2026-11-30 ~14:40Z)
    if tc >= GUARD and not frozen:
        for r in RUNS:
            r["fe"] += 1; (r["ctrl"] / "freeze_epoch").write_text(str(r["fe"]))
            try: os.killpg(r["pgid"], signal.SIGSTOP)
            except OSError: pass
        frozen, t_cool, ev = True, None, "FREEZE"
    elif frozen:
        if tc < LO:
            t_cool = t_cool or now
            if now - t_cool >= HOLD_THAW:
                G = G // 2; live = apply()
                for r in RUNS:
                    try: os.killpg(r["pgid"], signal.SIGCONT)
                    except OSError: pass
                frozen, t_change, ev = False, now, f"THAW G={G}"
        else: t_cool = None
    else:
        if own >= HI and G > 0 and now - t_change >= HOLD_DN:
            G -= 1; live = apply(); t_change = now; ev = f"DOWN G={G}"
        if own < LO and tc < GUARD - 2:
            t_low = t_low or now
            if G < len(CPUS) and now - t_low >= HOLD_UP and now - t_change >= HOLD_UP:
                G += 1; live = apply(); t_change = now; t_low = now; ev = f"UP G={G}"
        else: t_low = None
        if now - t_rot >= ROT_S:
            for r in RUNS: r["rot"] = (r["rot"] + 1) % r["n"]
            live = apply(); t_rot = now; ev = (ev or "") + " ROTATE"
        if now - t_hop >= HOP_S:
            PHASE ^= 1; live = apply(); t_hop = now
        elif now - t_log >= 60: live = apply()        # re-pin newly spawned / restarted workers
    if ev or now - t_log >= LOG_S:
        t_log = now
        rec = {"utc": time.strftime("%FT%TZ", time.gmtime()), **{k: round(v, 1) for k, v in T.items()}, "G": G, "frozen": frozen, "event": ev,
               "runs": [{"ctrl": r["ctrl"].name, "alive": alive(r), "active": r.get("act"), "slots": r.get("cpus"), "phase": PHASE, **last_stat(r)} for r in RUNS]}
        with open(LD / "thermo.jsonl", "a") as f: f.write(json.dumps(rec) + "\n")
    time.sleep(DT)
for r in RUNS:
    try: os.killpg(r["pgid"], signal.SIGCONT)
    except OSError: pass
with open(LD / "thermo.jsonl", "a") as f: f.write(json.dumps({"utc": time.strftime("%FT%TZ", time.gmtime()), "event": "THERMO_EXIT"}) + "\n")
