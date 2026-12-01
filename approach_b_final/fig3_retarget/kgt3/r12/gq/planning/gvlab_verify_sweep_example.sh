#!/bin/bash
# R12 verification sweep shard 0/4 (R11_EXT_12, unchanged phys_ext.py) -- see verify_sweep.py
export VS_SHARD=0/4 VS_MIRROR=/home/nav/r12/gqp/m VS_REVERSE=0
exec python3 /home/nav/r12/gqp/q/verify_sweep.py
