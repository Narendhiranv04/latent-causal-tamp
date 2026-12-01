#!/bin/bash
# verifier label parity (20 existing gvlab2-verified plans) -> releases hold/0_vs_*
export VS_MIRROR=/home/nav/r12/gqp/m
exec python3 /home/nav/r12/gqp/q/vparity.py
