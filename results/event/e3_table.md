# E3 - scaling (K = 8, λ = 0, 10 themes of ≥ 16 measures)

Medians over themes. Times: median wall of 5 runs (ILP: runs over 10 s are not repeated), ILP time limit 300 s. ext. states = counter DP state space; LP gap = (J_LP − J_ILP)/|J_ILP| of the LP relaxation; fractional = share of fractional x in the LP optimum; nodes = SCIP branch-and-bound nodes; model build = Python time to create the ILP before SCIP starts.

Event model: G3 counts rest events (a rest of any length counts once), not rest ticks, so "tight" is looser than in the grid model's table; ext. states = event-lattice boundary nodes × counters.

## Length (pad 2)

| constraints | measures | DP time s | ILP time s | of which model build s | ILP / DP | ext. states | ILP vars | nodes (max) | LP gap % (max) | themes with fractional LP | ILP time-limit hits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| G1 | 2 | 0.015 | 0.137 | 0.035 | 9.3 | 232 | 5567 | 1 | -0.000 | 0/10 | 0 |
| G1 | 4 | 0.036 | 0.429 | 0.093 | 12.0 | 284 | 13217 | 1 | -0.000 | 0/10 | 0 |
| G1 | 8 | 0.084 | 1.559 | 0.244 | 18.5 | 313 | 36288 | 1 | 0.000 | 0/10 | 0 |
| G1 | 16 | 0.190 | 7.162 | 0.698 | 37.8 | 359 | 94205 | 1 | -0.000 | 0/10 | 0 |
| G1+G2 | 2 | 0.022 | 0.142 | 0.036 | 6.5 | 697 | 5567 | 1 | -0.000 | 0/10 | 0 |
| G1+G2 | 4 | 0.052 | 0.444 | 0.089 | 8.5 | 850 | 13217 | 1 | -0.000 | 0/10 | 0 |
| G1+G2 | 8 | 0.120 | 1.701 | 0.252 | 14.2 | 940 | 36288 | 1 | 0.000 | 0/10 | 0 |
| G1+G2 | 16 | 0.272 | 8.209 | 0.748 | 30.2 | 1077 | 94205 | 1 | -0.000 | 0/10 | 0 |
| G1+G2+G3 | 2 | 0.025 | 0.167 | 0.038 | 6.8 | 2090 | 5567 | 1 | -0.000 | 0/10 | 0 |
| G1+G2+G3 | 4 | 0.056 | 0.473 | 0.093 | 8.4 | 2552 | 13217 | 1 | -0.000 | 0/10 | 0 |
| G1+G2+G3 | 8 | 0.138 | 1.739 | 0.268 | 12.6 | 2819 | 36288 | 1 | 0.000 | 0/10 | 0 |
| G1+G2+G3 | 16 | 0.305 | 8.941 | 0.778 | 29.3 | 3232 | 94205 | 1 | -0.000 | 0/10 | 0 |
| tight | 2 | 0.022 | 0.161 | 0.038 | 7.2 | 929 | 5567 | 1 | -0.000 | 0/10 | 0 |
| tight | 4 | 0.055 | 0.503 | 0.093 | 9.2 | 1134 | 13217 | 1 | 0.070 | 1/10 | 0 |
| tight | 8 | 0.127 | 1.870 | 0.270 | 14.7 | 1253 | 36288 | 1 | 0.000 | 0/10 | 0 |
| tight | 16 | 0.277 | 9.079 | 0.772 | 32.7 | 1436 | 94205 | 1 | -0.000 | 0/10 | 0 |

## Pitch range (8 measures)

| constraints | pad (\|P\|) | DP time s | ILP time s | of which model build s | ILP / DP | ext. states | ILP vars | nodes (max) | LP gap % (max) | themes with fractional LP | ILP time-limit hits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| G1 | 2 (11.6) | 0.084 | 1.559 | 0.244 | 18.5 | 313 | 36288 | 1 | 0.000 | 0/10 | 0 |
| G1 | 4 (15.6) | 0.110 | 2.215 | 0.365 | 20.1 | 421 | 50064 | 1 | 0.000 | 0/10 | 0 |
| G1 | 6 (19.6) | 0.134 | 2.889 | 0.475 | 21.5 | 529 | 62972 | 1 | 0.000 | 0/10 | 0 |
| G1+G2 | 2 (11.6) | 0.120 | 1.701 | 0.252 | 14.2 | 940 | 36288 | 1 | 0.000 | 0/10 | 0 |
| G1+G2 | 4 (15.6) | 0.163 | 2.569 | 0.380 | 15.8 | 1264 | 50064 | 1 | 0.000 | 0/10 | 0 |
| G1+G2 | 6 (19.6) | 0.202 | 3.401 | 0.497 | 16.8 | 1588 | 62972 | 1 | 0.000 | 0/10 | 0 |
| G1+G2+G3 | 2 (11.6) | 0.138 | 1.739 | 0.268 | 12.6 | 2819 | 36288 | 1 | 0.000 | 0/10 | 0 |
| G1+G2+G3 | 4 (15.6) | 0.177 | 2.962 | 0.379 | 16.7 | 3791 | 50064 | 1 | 0.000 | 0/10 | 0 |
| G1+G2+G3 | 6 (19.6) | 0.219 | 3.527 | 0.499 | 16.1 | 4763 | 62972 | 1 | 0.000 | 0/10 | 0 |
| tight | 2 (11.6) | 0.127 | 1.870 | 0.270 | 14.7 | 1253 | 36288 | 1 | 0.000 | 0/10 | 0 |
| tight | 4 (15.6) | 0.165 | 2.734 | 0.396 | 16.6 | 1685 | 50064 | 1 | 0.000 | 0/10 | 0 |
| tight | 6 (19.6) | 0.193 | 3.546 | 0.529 | 18.4 | 2117 | 62972 | 1 | 0.000 | 0/10 | 0 |

## Load check

Process: power throttling off, sleep blocked.
