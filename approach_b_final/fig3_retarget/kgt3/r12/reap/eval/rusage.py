#!/usr/bin/env python3
"""rusage.py OUT.json CMD...: run CMD, record wall + CPU (user+sys of CMD and all its reaped children)."""
import json, resource, subprocess, sys, time
out, cmd = sys.argv[1], sys.argv[2:]
t0, u0 = time.time(), time.strftime("%FT%T")
rc = subprocess.call(cmd)
ru = resource.getrusage(resource.RUSAGE_CHILDREN)
json.dump(dict(start=u0, end=time.strftime("%FT%T"), rc=rc, wall_s=round(time.time() - t0, 1),
               cpu_s=round(ru.ru_utime + ru.ru_stime, 1), maxrss_mb=round(ru.ru_maxrss / 1024, 1)), open(out, "w"))
sys.exit(rc)
