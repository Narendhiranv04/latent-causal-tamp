#!/usr/bin/env python3
"""R13 wrapper: the UNCHANGED R12 ova.py driver (frozen code) with the CPU lane shim when R13_DEV=cpu.  Used for E3 DEV (depth 5 vs 12 pair,
both arms on the same host / lane type).    R13_OVA=<ova dir> [R13_DEV=cpu] python ova_r13.py plan ROSTER CONFIG OUT --arms B-ASSIGN --H 5 ..."""
import os, runpy, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OVA = Path(os.environ["R13_OVA"]); KG = OVA.parent.parent
sys.path[:0] = [str(OVA), str(KG / "mcts_poc"), str(KG), str(KG.parent), str(KG.parent.parent)]
sys.path.append(str(KG / "r11"))
if os.environ.get("R13_DEV") == "cpu":
    sys.path.insert(0, str(HERE))
    import cpushim
    cpushim.install()
print(f"R13 ova_r13: dev={os.environ.get('R13_DEV', 'cuda')}", flush=True)
sys.argv = [str(OVA / "ova.py")] + sys.argv[1:]
runpy.run_path(str(OVA / "ova.py"), run_name="__main__")
