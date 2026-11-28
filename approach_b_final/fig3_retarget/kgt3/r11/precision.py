#!/usr/bin/env python3
"""R11 cohort sizing: statistical precision bought by n independent families (one root per family, as in the R8B design).
    python precision.py OUT.json
- Wilson 95% CI half-width of a success rate at p in {.5, .65, .8}.
- Exact one-sided 95% Clopper-Pearson upper bound on accepted-repair failure risk with k = 0..3 observed failures among n ACCEPTED (stopped)
  roots (the stop coverage c multiplies the roots needed: n_roots = n_accepted / c).
- Paired root-level contrast (adaptive vs budget-only): two-sided exact sign (McNemar) power at alpha .05 for a discordance rate d and a true
  loss share; reported as the minimum detectable net loss (pp) at 80% power for d in {.05, .10, .20}.
No outcome data are used."""
from __future__ import annotations

import json, math, sys


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def cp_upper(k, n, a=0.05):
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if binom_cdf(k, n, mid) > a:
            lo = mid
        else:
            hi = mid
    return hi


def wilson_half(p, n, z=1.96):
    return z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)


def sign_power(n, d, loss_share, a=0.05):
    """P(reject) of the two-sided exact sign test on the discordant pairs D ~ Bin(n, d), losses ~ Bin(D, loss_share)."""
    pw = 0.0
    for D in range(n + 1):
        pD = math.comb(n, D) * d ** D * (1 - d) ** (n - D)
        if pD < 1e-12 or D == 0:
            continue
        crit = [l for l in range(D + 1) if min(1.0, 2 * min(binom_cdf(l, D, .5), 1 - binom_cdf(l - 1, D, .5))) <= a]
        pw += pD * sum(math.comb(D, l) * loss_share ** l * (1 - loss_share) ** (D - l) for l in crit)
    return pw


def mdl(n, d):
    """Minimum detectable net loss (pp of all roots) at 80% power: smallest (2 s - 1) d with power >= .8 (s = loss share among discordant)."""
    for s100 in range(50, 101):
        s = s100 / 100
        if sign_power(n, d, s) >= 0.8:
            return round(100 * (2 * s - 1) * d, 1)
    return None


def main(out):
    ns = [20, 30, 40, 60, 80, 100, 150, 200, 300]
    res = {"wilson_half_width_pp": {n: {p: round(100 * wilson_half(p, n), 1) for p in (.5, .65, .8)} for n in ns},
           "cp_upper_risk_pct": {n: {k: round(100 * cp_upper(k, n), 1) for k in range(4)} for n in ns},
           "n_accepted_for_zero_fail_bound": {r: math.ceil(math.log(0.05) / math.log(1 - r)) for r in (0.02, 0.05, 0.10)},
           "sign_test_min_detectable_net_loss_pp": {n: {d: mdl(n, d) for d in (0.05, 0.10, 0.20)} for n in (40, 60, 100, 150, 200, 300)}}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
