#!/bin/bash
# start (or no-op if alive) the gvlab2 queue runner under a crash-restart loop (exit 0 = STOP drained). Usage: bash start.sh
Q=${GQ:-/home/projects/long-horizon/naren_workspace/r12/gq}; export GQ=$Q; mkdir -p $Q/ctl $Q/state
if [ -f $Q/state/runner.pid ] && tr '\0' ' ' < /proc/$(cat $Q/state/runner.pid)/cmdline 2>/dev/null | grep -q runner.py; then echo "runner alive pid $(cat $Q/state/runner.pid)"; exit 0; fi
cd $Q && setsid nohup bash -c "until /usr/bin/python3 $Q/runner.py; do echo \"\$(date -u +%FT%TZ) runner crashed rc=\$?, restart in 10s\" >> $Q/runner.log; sleep 10; done" >> $Q/runner.out 2>&1 < /dev/null & disown; sleep 1; echo "started pid $(cat $Q/state/runner.pid)"
