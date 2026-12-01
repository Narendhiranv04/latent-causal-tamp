#!/usr/bin/env python3
"""R12 gvlab2 evaluation queue runner (single owner: INVENTORY+EVAL stream). stdlib only.

Q/pending/<prio>_<stream>_<name>.sh  -> running/ -> done/ | failed/ ; stdout+stderr -> logs/<name>.log
Every job runs `bash <job>` pinned (taskset) to ONE fixed physical CPU of its lane, in its own session, with
OMP/MKL/OPENBLAS/NUMEXPR/TORCH threads = 1 and env GQ_LANE, GQ_CPU, GQ_JOB, GQ_OUT (=Q/out/<name>, created).
Thermal gate (k10temp Tctl): no launch at Tctl >= LAUNCH_MAX (80); lane target N is reduced at >= BACKOFF (85);
if Tctl >= HARD (95) for HARD_S seconds the youngest job's process group is SIGSTOPped (record gets paused_s > 0,
i.e. its timing is tainted) and SIGCONTed once Tctl < LAUNCH_MAX. N grows by one after GROW_S seconds with
Tctl max < GROW_MAX while saturated. Per job a record is appended to Q/jobs.jsonl: lane, cpu, concurrency at
start/max during, start/end UTC, wall, user+sys CPU-s (wait4 rusage of the whole job tree), rc, Tctl min/mean/max,
paused_s. Headers in the job file: `#GQ exclusive` (run alone: waits until no other job runs; nothing else launches
meanwhile -> clean timing). Control files in Q/ctl: STOP (no new launches; runner exits when idle),
max_lanes (cap, int), lanes_fixed (force N, int). Restart-safe: running/ jobs whose pgid is dead go back to pending/.
"""
import json, os, signal, subprocess, sys, time

Q = os.environ.get("GQ", "/home/projects/long-horizon/naren_workspace/r12/gq")
# lane i -> one physical core; order alternates CCDs (CCD0 0-5, CCD1 6-11, CCD2 12-17, CCD3 18-23; SMT 24-47 unused)
LANE_CPUS = [2, 14, 8, 20, 4, 16, 10, 22, 0, 12, 6, 18]
try: LANE_CPUS = [int(x) for x in open(f"{Q}/ctl/lane_cpus").read().replace(",", " ").split()]  # planning hosts: own CPU list
except OSError: pass
LAUNCH_MAX, BACKOFF, HARD = (float(os.environ.get(k, d)) for k, d in (("GQ_TLAUNCH", 80), ("GQ_TBACK", 85), ("GQ_THARD", 95)))
HARD_S = 30
GROW_MAX, GROW_S, SHRINK_COOL_S = 76.0, 600, 120
TICK = 1  # reap/launch resolution (s); tctl.log every 5 ticks


def now(): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def log(m):
    with open(f"{Q}/runner.log", "a") as f: f.write(f"{now()} {m}\n")


def tctl():
    """k10temp Tctl (AMD) or the hottest coretemp sensor (Intel planning hosts)."""
    best = None
    for h in os.listdir("/sys/class/hwmon"):
        p = f"/sys/class/hwmon/{h}"
        try:
            n = open(f"{p}/name").read().strip()
            if n == "k10temp": return int(open(f"{p}/temp1_input").read()) / 1000.0
            if n == "coretemp":
                for f in os.listdir(p):
                    if f.startswith("temp") and f.endswith("_input"): v = int(open(f"{p}/{f}").read()) / 1000.0; best = v if best is None else max(best, v)
        except OSError: pass
    return 99.0 if best is None else best  # unknown -> treat as hot


def ctl_int(name, default):
    try: return int(open(f"{Q}/ctl/{name}").read().strip())
    except (OSError, ValueError): return default


def alive(pgid):
    try: os.killpg(pgid, 0); return True
    except OSError: return False


def main():
    for d in ("pending", "running", "done", "failed", "logs", "out", "ctl", "state"): os.makedirs(f"{Q}/{d}", exist_ok=True)
    lockf = f"{Q}/state/runner.pid"
    try:
        old = int(open(lockf).read())
        if old != os.getpid() and os.path.exists(f"/proc/{old}") and b"runner.py" in open(f"/proc/{old}/cmdline", "rb").read():
            print(f"runner already running pid {old}"); sys.exit(1)
    except (OSError, ValueError): pass
    open(lockf, "w").write(str(os.getpid()))
    # recover orphans from a previous runner instance
    jobs = {}  # name -> dict(p, lane, cpu, t0, temps, cmax, conc0, paused_s, pause_t, excl); p=None = adopted from a previous runner
    for n in sorted(os.listdir(f"{Q}/running")):
        st = f"{Q}/state/{n}.json"
        try: S = json.load(open(st)); pg = S["pgid"]
        except (OSError, ValueError, KeyError): S, pg = {}, None
        if pg and alive(pg):  # still running (own session): adopt it, no kill (runner restarts never lose work)
            jobs[n] = dict(p=None, pgid=pg, lane=S.get("lane", 0), cpu=S.get("cpu"), t0=time.time(), start=S.get("start"), temps=[tctl()], cmax=1,
                           conc0=0, paused_s=0.0, pause_t=None, excl=False); log(f"ADOPT {n} pgid={pg}"); continue
        os.replace(f"{Q}/running/{n}", f"{Q}/pending/{n}"); log(f"RECOVER {n} -> pending (previous runner died)")
    N = max(1, ctl_int("lanes_init", 2)); last_shrink = last_grow = time.time(); hot_since = None
    log(f"START pid={os.getpid()} N={N} lane_cpus={LANE_CPUS}")
    hist = []  # (t, tctl)
    tick = 0
    while True:
        tick += 1
        T = tctl(); t = time.time(); hist.append((t, T)); hist = [h for h in hist if t - h[0] <= GROW_S]
        # reap finished jobs
        for n, j in list(jobs.items()):
            j["temps"].append(T); j["cmax"] = max(j["cmax"], len(jobs))
            if j["p"] is None:  # adopted: no rusage / rc available
                if alive(j["pgid"]): continue
                os.replace(f"{Q}/running/{n}", f"{Q}/done/{n}"); del jobs[n]; log(f"END(adopted) {n} rc=unknown"); continue
            pid, status, ru = os.wait4(j["p"].pid, os.WNOHANG)
            if pid == 0: continue
            rc = os.waitstatus_to_exitcode(status)
            ts = j["temps"]; dst = "done" if rc == 0 else "failed"
            rec = dict(host=os.uname().nodename, job=n, lane=j["lane"], cpu=j["cpu"], conc_start=j["conc0"], conc_max=j["cmax"], exclusive=j["excl"],
                       start_utc=j["start"], end_utc=now(), wall_s=round(t - j["t0"], 2), cpu_s=round(ru.ru_utime + ru.ru_stime, 2),
                       maxrss_mb=round(ru.ru_maxrss / 1024, 1), rc=rc, tctl_min=min(ts), tctl_mean=round(sum(ts) / len(ts), 1),
                       tctl_max=max(ts), paused_s=round(j["paused_s"], 1), status=dst)
            with open(f"{Q}/jobs.jsonl", "a") as f: f.write(json.dumps(rec) + "\n")
            os.replace(f"{Q}/running/{n}", f"{Q}/{dst}/{n}"); del jobs[n]
            log(f"END {n} rc={rc} wall={rec['wall_s']} cpu={rec['cpu_s']} Tmax={rec['tctl_max']}")
        # thermal adaptation
        if T >= BACKOFF and N > 1 and t - last_shrink > SHRINK_COOL_S:
            N -= 1; last_shrink = t; log(f"SHRINK N={N} T={T}")
        if (len(jobs) >= N and N < len(LANE_CPUS) and t - last_grow > GROW_S and t - last_shrink > GROW_S
                and max(h[1] for h in hist) < GROW_MAX and os.listdir(f"{Q}/pending")):
            N += 1; last_grow = t; log(f"GROW N={N} (Tmax{GROW_S}s<{GROW_MAX})")
        try: LANE_CPUS[:] = [int(x) for x in open(f"{Q}/ctl/lane_cpus").read().replace(",", " ").split()]  # live-editable (hosts grow)
        except (OSError, ValueError): pass
        N = min(N, ctl_int("max_lanes", len(LANE_CPUS)), len(LANE_CPUS)); fixed = ctl_int("lanes_fixed", 0)
        if fixed: N = fixed
        # hard pause / resume
        hot_since = (hot_since or t) if T >= HARD else None
        running_unpaused = [n for n, j in jobs.items() if not j["pause_t"]]
        if hot_since and t - hot_since >= HARD_S and len(running_unpaused) > 1:
            y = max(running_unpaused, key=lambda n: jobs[n]["t0"]); j = jobs[y]
            try: os.killpg(j["pgid"], signal.SIGSTOP); j["pause_t"] = t; log(f"HARDPAUSE {y} T={T}")
            except OSError: pass
            hot_since = t
        if T < LAUNCH_MAX:
            for n, j in jobs.items():
                if j["pause_t"]:
                    try: os.killpg(j["pgid"], signal.SIGCONT)
                    except OSError: pass
                    j["paused_s"] += t - j["pause_t"]; j["pause_t"] = None; log(f"RESUME {n} T={T}")
        # launch
        stop = os.path.exists(f"{Q}/ctl/STOP")
        if stop and not jobs: log("STOP file present and idle -> exit"); os.remove(lockf); return
        excl_running = any(j["excl"] for j in jobs.values())
        pend = []
        for p in sorted(os.listdir(f"{Q}/pending")):
            if not p.endswith(".sh"): continue
            try:  # "#GQ after=EPOCH": not before that time (idle verification sweeps re-submit themselves this way)
                hd = open(f"{Q}/pending/{p}").read(4096); a = hd.split("#GQ after=")[1].split()[0] if "#GQ after=" in hd else "0"
                if float(a) > time.time(): continue
            except (OSError, ValueError, IndexError): pass
            pend.append(p)
        mem_ok = True
        try: mem_ok = int([l for l in open("/proc/meminfo") if l.startswith("MemAvailable")][0].split()[1]) / 1048576 >= float(os.environ.get("GQ_MEMMIN", 8))
        except (OSError, IndexError, ValueError): pass
        if not stop and pend and mem_ok and T < LAUNCH_MAX and len(jobs) < N and not excl_running:
            n = pend[0]
            try: excl = "#GQ exclusive" in open(f"{Q}/pending/{n}").read()
            except OSError: excl = False
            if not (excl and jobs):
                used = {j["lane"] for j in jobs.values()}
                free = [i for i in range(len(LANE_CPUS)) if i not in used]
                if not free: time.sleep(TICK); continue
                lane = free[0]; cpu = LANE_CPUS[lane]
                os.replace(f"{Q}/pending/{n}", f"{Q}/running/{n}")
                name = n[:-3]; out = f"{Q}/out/{name}"; os.makedirs(out, exist_ok=True)
                env = dict(os.environ, GQ_LANE=str(lane), GQ_CPU=str(cpu), GQ_JOB=name, GQ_OUT=out, GQ_CONC=str(len(jobs) + 1))
                for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "TORCH_NUM_THREADS"): env[k] = "1"
                lf = open(f"{Q}/logs/{name}.log", "a"); lf.write(f"=== GQ start {now()} lane={lane} cpu={cpu} conc={len(jobs)+1} T={T}\n"); lf.flush()
                p = subprocess.Popen(["taskset", "-c", str(cpu), "bash", f"{Q}/running/{n}"], stdout=lf, stderr=subprocess.STDOUT,
                                     cwd=out, env=env, start_new_session=True)
                jobs[n] = dict(p=p, pgid=p.pid, lane=lane, cpu=cpu, t0=time.time(), start=now(), temps=[T], cmax=len(jobs) + 1,
                               conc0=len(jobs) + 1, paused_s=0.0, pause_t=None, excl=excl)
                json.dump(dict(pgid=p.pid, lane=lane, cpu=cpu, start=now()), open(f"{Q}/state/{n}.json", "w"))
                log(f"LAUNCH {n} lane={lane} cpu={cpu} conc={len(jobs)} N={N} T={T} excl={excl}")
        json.dump(dict(t=now(), tctl=T, N=N, running={n: dict(lane=j["lane"], cpu=j["cpu"], start=j["start"], paused=bool(j["pause_t"]))
                                                       for n, j in jobs.items()}, pending=len(pend), stop=stop),
                  open(f"{Q}/state/status.json.tmp", "w"))
        os.replace(f"{Q}/state/status.json.tmp", f"{Q}/state/status.json")
        if tick % 5 == 0:
            with open(f"{Q}/state/tctl.log", "a") as f: f.write(f"{int(t)} {T} {len(jobs)} {N}\n")
        time.sleep(TICK)


if __name__ == "__main__":
    main()
