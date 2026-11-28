#!/usr/bin/env python3
"""R11 Amendment 1 item 2: corrected GA-MCTS rerun of the 99-scene GA vs GA-MCTS comparison (R9 checkpoints, H = 5, original domain,
budgets 5/10/20/30/60/180 s, unchanged anytime harness).  Identical to mcts_poc/anytime.py `run` except that the PW dead-selection fix
(pwfix.install(True)) is active for the whole process.  Usage: same arguments as anytime.py run."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "mcts_poc"), str(HERE.parent), str(HERE.parent.parent), str(HERE.parent.parent.parent)]
sys.path.append(str(HERE))
import pwfix  # noqa: E402
import anytime as AT  # noqa: E402

if __name__ == "__main__":
    with pwfix.install(True):
        sys.argv = [str(HERE.parent / "mcts_poc" / "anytime.py")] + sys.argv[1:]
        import runpy
        runpy.run_path(sys.argv[0], run_name="__main__")
