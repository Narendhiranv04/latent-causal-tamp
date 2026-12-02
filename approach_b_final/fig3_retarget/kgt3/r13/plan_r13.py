#!/usr/bin/env python3
"""R13 planning wrapper: the UNCHANGED R11 pilot.py harness (same traces, seal, checkpoints, R11P job keys as the DEV Stage-1 traces) with the
opt-in cross-scene batched X scoring (bscore) when R13_BSCORE=1.  Everything else (models, sha assertions, config, H, hcap, pwfix, floor,
deadline, trace schema) is pilot.py's own.
    R13_KG=<kgt3 dir of the R11 code tree> [R13_BSCORE=1] $PYG plan_r13.py plan ROSTER CONFIG OUT.jsonl --arms GA-MCTS --H 12 --horizon 300 ..."""
import os, runpy, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KG = Path(os.environ["R13_KG"])
sys.path[:0] = [str(HERE), str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
if os.environ.get("R13_DEV") == "cpu":                              # CPU lane (laptop): device shim, frozen code untouched
    import cpushim
    cpushim.install()
import bscore as BS  # noqa: E402

on = os.environ.get("R13_BSCORE") == "1"
print(f"R13 plan_r13: dev={os.environ.get('R13_DEV', 'cuda')} bscore={'ON' if on else 'OFF'} MAXQ={BS.MAXQ}", flush=True)
sys.argv = [str(KG / "r11" / "pilot.py")] + sys.argv[1:]
with BS.install(on):
    runpy.run_path(str(KG / "r11" / "pilot.py"), run_name="__main__")
