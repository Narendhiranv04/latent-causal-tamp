# R12 Table I(g): physical execution time, A (ordered singleton) vs B (assignment, chunked)

Scheme: {"robot": "xArm7 (verifier robot)", "v_max_rad_s": 3.14, "a_max_rad_s2": 10.0, "profile": "rest-to-rest per witness path, slowest-joint speed-limited cruise + trapezoidal/triangular ramps", "waypoints": "verifier witnesses (unchanged)"}

| scope | K | A exec s (med/mean, n) | B exec s (med/mean, n) | A resets med | B resets med | A joint path rad med | B joint path rad med | paired A-B exec s mean [95% CI] (n) |
|---|---|---|---|---|---|---|---|---|
| success_only | ALL | 13.01/13.2 (777) | 10.93/11.58 (762) | 3 | 1.0 | 50.22 | 43.86 | 1.71 [1.56, 1.85] (695) |
| success_only | K1 | 8.16/8.21 (108) | 7.15/7.18 (105) | 2.0 | 1 | 31.63 | 28.04 | 1.01 [0.81, 1.22] (102) |
| success_only | K2 | 10.88/11.24 (225) | 8.71/9.78 (222) | 3 | 1.0 | 43.97 | 34.41 | 1.49 [1.2, 1.77] (210) |
| success_only | K3 | 13.38/13.75 (243) | 10.79/11.62 (243) | 3 | 1 | 52.65 | 43.71 | 2.36 [2.07, 2.64] (219) |
| success_only | L4 | 16.41/16.41 (147) | 15.14/15.32 (149) | 4 | 3 | 63.7 | 59.72 | 1.37 [1.05, 1.65] (127) |
| success_only | L5 | 20.44/20.11 (54) | 18.25/18.43 (43) | 5.0 | 4 | 79.25 | 71.34 | 2.22 [1.79, 2.73] (37) |
| all_attempted_x_ok | ALL | 13.03/13.2 (807) | 11.04/11.55 (803) | 3 | 1 | 50.32 | 44.01 | 1.78 [1.63, 1.93] (734) |
| all_attempted_x_ok | K1 | 8.16/8.21 (108) | 7.15/7.18 (105) | 2.0 | 1 | 31.63 | 28.04 | 1.01 [0.81, 1.22] (102) |
| all_attempted_x_ok | K2 | 10.88/11.18 (228) | 8.67/9.62 (228) | 3.0 | 1.0 | 43.76 | 34.29 | 1.58 [1.28, 1.87] (216) |
| all_attempted_x_ok | K3 | 13.4/13.77 (246) | 10.79/11.6 (251) | 3.0 | 1 | 52.69 | 43.71 | 2.44 [2.16, 2.72] (225) |
| all_attempted_x_ok | L4 | 15.98/16.09 (159) | 15.02/15.15 (161) | 4 | 3 | 63.47 | 58.2 | 1.24 [0.91, 1.53] (139) |
| all_attempted_x_ok | L5 | 19.99/19.31 (66) | 18.11/16.89 (58) | 5.0 | 4.0 | 78.21 | 69.8 | 2.76 [2.21, 3.34] (52) |

Re-verification vs registry (same plan, same contract): {'match': 1926}
