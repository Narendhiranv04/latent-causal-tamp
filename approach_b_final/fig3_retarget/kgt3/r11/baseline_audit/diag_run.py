#!/usr/bin/env python3
"""Baseline-audit diagnostic runner (dev only): baselines.analytical.run with depth instrumentation added to PhysBase.step
(max prefix length tried / executed, attempts per depth).  No planner logic changes.  Usage: same args as `python -m baselines.analytical.run`."""
import os
import sys
sys.path.insert(0, os.getcwd())
import baselines.analytical.phys as PH

_orig = PH.PhysBase.step


def step(self, state, o, d):
    L = len(self.prefix(state)) + 1
    self.n["max_depth_tried"] = max(self.n["max_depth_tried"], L)
    self.n[f"tried_d{L}"] += 1
    r = _orig(self, state, o, d)
    if r is not None:
        self.n["max_depth_exec"] = max(self.n["max_depth_exec"], L)
        self.n[f"exec_d{L}"] += 1
    return r


PH.PhysBase.step = step
if __name__ == "__main__":
    import runpy
    sys.argv = ["baselines.analytical.run"] + sys.argv[1:]
    runpy.run_module("baselines.analytical.run", run_name="__main__")
