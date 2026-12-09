# E2 - method comparison (40 themes, G1, E = theme onsets on weak beats)

## λ = 0

Optimality gap, % of |J_dp| (mean ± std over themes; 0 = optimal)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| ILP (SCIP) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Greedy | 10.67 ± 4.74 | 47.68 ± 4.28 | 17.51 ± 2.29 | 4.04 ± 1.74 |
| Uniform random, best of 100 | 232.57 ± 30.52 | 147.41 ± 18.15 | 74.21 ± 11.88 | 42.36 ± 10.36 |
| Uniform random, mean of 100 | 374.76 ± 17.41 | 200.64 ± 14.80 | 95.24 ± 12.54 | 53.56 ± 11.43 |
| Locally normalised sampling (approx.), best of 100 | 39.08 ± 6.20 | 51.39 ± 4.49 | 22.36 ± 2.21 | 10.59 ± 1.55 |
| Locally normalised sampling (approx.), mean of 100 | 85.97 ± 5.16 | 67.88 ± 3.06 | 29.71 ± 2.18 | 15.33 ± 1.72 |
| Exact sampling τ = 1, best of 100 | 12.18 ± 2.91 | 18.73 ± 3.05 | 11.82 ± 1.59 | 8.29 ± 1.21 |
| Exact sampling τ = 1, mean of 100 | 28.89 ± 2.88 | 32.59 ± 2.16 | 17.87 ± 1.64 | 12.07 ± 1.30 |

Absolute gap, (J_dp − J_method) per measure, log-probability units (mean ± std)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| ILP (SCIP) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Greedy | 0.86 ± 0.40 | 8.12 ± 0.71 | 6.26 ± 0.79 | 2.31 ± 0.98 |
| Uniform random, best of 100 | 18.77 ± 2.71 | 25.16 ± 3.41 | 26.57 ± 4.45 | 24.31 ± 6.08 |
| Uniform random, mean of 100 | 30.16 ± 1.08 | 34.21 ± 2.88 | 34.10 ± 4.72 | 30.74 ± 6.74 |
| Locally normalised sampling (approx.), best of 100 | 3.16 ± 0.56 | 8.76 ± 0.84 | 8.00 ± 0.82 | 6.07 ± 0.91 |
| Locally normalised sampling (approx.), mean of 100 | 6.92 ± 0.45 | 11.57 ± 0.58 | 10.63 ± 0.83 | 8.79 ± 1.01 |
| Exact sampling τ = 1, best of 100 | 0.98 ± 0.23 | 3.19 ± 0.53 | 4.23 ± 0.56 | 4.75 ± 0.68 |
| Exact sampling τ = 1, mean of 100 | 2.33 ± 0.22 | 5.55 ± 0.34 | 6.39 ± 0.58 | 6.92 ± 0.73 |

Variety and Melody(variation, theme) at K = 8 (mean over themes; ILP = DP up to ties). durations = distinct note durations; rhythms / measure = distinct onset patterns / measures; leaps > 4 = share of intervals > 4 semitones; repeats = share of repeated pitches

| Method | Melody | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats |
|---|---|---|---|---|---|---|
| Counter DP | 0.12 | 1.00 | 0.14 | 0.01 | 1.47 | 0.26 |
| Greedy | 0.07 | 3.00 | 0.21 | 0.07 | 1.04 | 0.63 |
| Uniform random, best of 100 | 0.02 | 6.90 | 0.93 | 0.33 | 3.35 | 0.14 |
| Uniform random, mean of 100 | 0.01 | 6.97 | 0.96 | 0.40 | 3.75 | 0.12 |
| Locally normalised sampling (approx.), best of 100 | 0.06 | 4.83 | 0.72 | 0.10 | 2.05 | 0.24 |
| Locally normalised sampling (approx.), mean of 100 | 0.05 | 5.19 | 0.69 | 0.14 | 2.29 | 0.22 |
| Exact sampling τ = 1, best of 100 | 0.07 | 3.75 | 0.59 | 0.04 | 1.72 | 0.25 |
| Exact sampling τ = 1, mean of 100 | 0.07 | 3.99 | 0.85 | 0.08 | 1.95 | 0.23 |
| **Theme** | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 |

Wall time per theme, s (median over themes of the median of 5 runs; samplers: the whole batch of 100)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.080 | 0.083 | 0.085 | 0.085 |
| ILP (SCIP) | 1.318 | 1.345 | 2.477 | 1.739 |
| Greedy | 0.075 | 0.135 | 0.204 | 0.287 |
| Uniform random, 100 samples | 0.215 | 0.420 | 0.645 | 0.886 |
| Locally normalised sampling (approx.), 100 samples | 0.255 | 0.493 | 0.743 | 1.034 |
| Exact sampling τ = 1, 100 samples | 0.262 | 0.434 | 0.609 | 0.746 |

CPU time per theme, s (median over themes of the mean of 5 runs)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.081 | 0.083 | 0.084 | 0.084 |
| ILP (SCIP) | 1.317 | 1.341 | 2.466 | 1.719 |
| Greedy | 0.072 | 0.134 | 0.203 | 0.291 |
| Uniform random, 100 samples | 0.216 | 0.416 | 0.636 | 0.880 |
| Locally normalised sampling (approx.), 100 samples | 0.256 | 0.486 | 0.750 | 1.014 |
| Exact sampling τ = 1, 100 samples | 0.261 | 0.433 | 0.603 | 0.736 |

## λ = -1

Optimality gap, % of |J_dp| (mean ± std over themes; 0 = optimal)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| ILP (SCIP) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Greedy | 14.45 ± 8.04 | 49.28 ± 4.02 | 18.25 ± 2.07 | 4.30 ± 1.49 |
| Uniform random, best of 100 | 220.82 ± 32.94 | 146.82 ± 17.78 | 74.69 ± 11.63 | 42.51 ± 10.29 |
| Uniform random, mean of 100 | 353.66 ± 21.68 | 199.55 ± 14.84 | 95.72 ± 12.37 | 53.74 ± 11.35 |
| Locally normalised sampling (approx.), best of 100 | 39.07 ± 6.52 | 49.94 ± 3.84 | 22.83 ± 2.24 | 10.71 ± 1.47 |
| Locally normalised sampling (approx.), mean of 100 | 82.86 ± 6.13 | 67.04 ± 3.09 | 30.28 ± 2.06 | 15.54 ± 1.67 |
| Exact sampling τ = 1, best of 100 | 11.70 ± 2.89 | 19.77 ± 2.85 | 12.06 ± 1.55 | 8.47 ± 1.27 |
| Exact sampling τ = 1, mean of 100 | 28.60 ± 3.15 | 33.03 ± 2.17 | 18.38 ± 1.52 | 12.31 ± 1.27 |

Absolute gap, (J_dp − J_method) per measure, log-probability units (mean ± std)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| ILP (SCIP) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Greedy | 1.25 ± 0.72 | 8.50 ± 0.67 | 6.54 ± 0.72 | 2.47 ± 0.84 |
| Uniform random, best of 100 | 18.80 ± 2.67 | 25.35 ± 3.32 | 26.80 ± 4.36 | 24.44 ± 6.05 |
| Uniform random, mean of 100 | 30.11 ± 1.11 | 34.43 ± 2.83 | 34.35 ± 4.67 | 30.90 ± 6.70 |
| Locally normalised sampling (approx.), best of 100 | 3.34 ± 0.61 | 8.61 ± 0.69 | 8.19 ± 0.84 | 6.16 ± 0.86 |
| Locally normalised sampling (approx.), mean of 100 | 7.06 ± 0.51 | 11.56 ± 0.58 | 10.86 ± 0.79 | 8.93 ± 0.98 |
| Exact sampling τ = 1, best of 100 | 1.00 ± 0.24 | 3.41 ± 0.48 | 4.32 ± 0.54 | 4.87 ± 0.72 |
| Exact sampling τ = 1, mean of 100 | 2.43 ± 0.21 | 5.69 ± 0.34 | 6.59 ± 0.53 | 7.07 ± 0.71 |

Variety and Melody(variation, theme) at K = 8 (mean over themes; ILP = DP up to ties). durations = distinct note durations; rhythms / measure = distinct onset patterns / measures; leaps > 4 = share of intervals > 4 semitones; repeats = share of repeated pitches

| Method | Melody | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats |
|---|---|---|---|---|---|---|
| Counter DP | 0.12 | 1.00 | 0.14 | 0.01 | 1.52 | 0.23 |
| Greedy | 0.05 | 3.00 | 0.23 | 0.09 | 1.31 | 0.55 |
| Uniform random, best of 100 | 0.02 | 6.83 | 0.94 | 0.33 | 3.35 | 0.15 |
| Uniform random, mean of 100 | 0.01 | 6.97 | 0.96 | 0.40 | 3.75 | 0.12 |
| Locally normalised sampling (approx.), best of 100 | 0.06 | 4.65 | 0.79 | 0.10 | 2.09 | 0.22 |
| Locally normalised sampling (approx.), mean of 100 | 0.05 | 5.05 | 0.70 | 0.15 | 2.32 | 0.21 |
| Exact sampling τ = 1, best of 100 | 0.07 | 3.73 | 0.62 | 0.05 | 1.78 | 0.24 |
| Exact sampling τ = 1, mean of 100 | 0.06 | 3.98 | 0.85 | 0.09 | 1.98 | 0.23 |
| **Theme** | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 |

Wall time per theme, s (median over themes of the median of 5 runs; samplers: the whole batch of 100)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.080 | 0.083 | 0.086 | 0.085 |
| ILP (SCIP) | 1.338 | 1.399 | 2.314 | 1.787 |
| Greedy | 0.075 | 0.134 | 0.202 | 0.290 |
| Uniform random, 100 samples | 0.216 | 0.425 | 0.666 | 0.889 |
| Locally normalised sampling (approx.), 100 samples | 0.257 | 0.473 | 0.756 | 1.030 |
| Exact sampling τ = 1, 100 samples | 0.258 | 0.438 | 0.608 | 0.766 |

CPU time per theme, s (median over themes of the mean of 5 runs)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.078 | 0.081 | 0.086 | 0.084 |
| ILP (SCIP) | 1.305 | 1.375 | 2.334 | 1.764 |
| Greedy | 0.075 | 0.133 | 0.198 | 0.281 |
| Uniform random, 100 samples | 0.216 | 0.422 | 0.667 | 0.869 |
| Locally normalised sampling (approx.), 100 samples | 0.248 | 0.470 | 0.752 | 1.014 |
| Exact sampling τ = 1, 100 samples | 0.255 | 0.433 | 0.602 | 0.750 |

## Problem size (mean over themes; the same for both λ)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Event model: note starts \|P\| + boundaries \|P\| | 24 | 24 | 24 | 24 |
| Event DP extended states (boundary nodes × counters) | 176 | 317 | 458 | 599 |
| ILP variables | 33556 | 33556 | 33556 | 33556 |

## Load check

Process: power throttling off, sleep blocked.

Cases where greedy took more than 2x its median wall time: 38 — essen/altdeu20/0121 K=16 λ=0 (2.4x), essen/altdeu20/0134 K=16 λ=0 (2.5x), essen/boehme10/0194 K=16 λ=0 (2.7x), essen/boehme10/0275 K=16 λ=0 (2.3x), essen/boehme10/0327 K=16 λ=0 (2.2x), essen/boehme10/0389 K=16 λ=0 (2.2x), essen/boehme20/0042 K=16 λ=0 (2.6x), essen/boehme20/0248 K=16 λ=0 (2.3x), essen/erk20/0069 K=16 λ=0 (2.1x), essen/erk20/0101 K=16 λ=0 (2.5x), essen/erk20/0266 K=16 λ=0 (2.3x), essen/erk30/0283 K=16 λ=0 (2.5x), essen/fink0/0229 K=16 λ=0 (2.2x), essen/fink0/0232 K=16 λ=0 (2.2x), essen/fink0/0266 K=16 λ=0 (2.5x), essen/fink0/0540 K=16 λ=0 (2.5x), essen/han1/0509 K=16 λ=0 (2.2x), essen/lot/0462 K=16 λ=0 (2.2x), essen/zuccal0/0452 K=16 λ=0 (2.0x), essen/fink0/0540 K=12 λ=-1 (2.1x), essen/altdeu20/0121 K=16 λ=-1 (2.4x), essen/boehme10/0194 K=16 λ=-1 (2.7x), essen/boehme10/0275 K=16 λ=-1 (2.4x), essen/boehme10/0327 K=16 λ=-1 (2.2x), essen/boehme10/0389 K=16 λ=-1 (2.2x), essen/boehme20/0042 K=16 λ=-1 (2.6x), essen/boehme20/0248 K=16 λ=-1 (2.3x), essen/erk20/0069 K=16 λ=-1 (2.1x), essen/erk20/0101 K=16 λ=-1 (2.4x), essen/erk20/0266 K=16 λ=-1 (2.2x), essen/erk30/0283 K=16 λ=-1 (2.4x), essen/fink0/0229 K=16 λ=-1 (2.1x), essen/fink0/0232 K=16 λ=-1 (2.2x), essen/fink0/0266 K=16 λ=-1 (2.5x), essen/fink0/0540 K=16 λ=-1 (2.4x), essen/han1/0509 K=16 λ=-1 (2.2x), essen/lot/0462 K=16 λ=-1 (2.2x), essen/zuccal0/0452 K=16 λ=-1 (2.0x)

Timed again at the end of the run (these times are in the tables): 36 still above 2x — essen/altdeu20/0121 K=16 λ=0 (2.4x), essen/boehme10/0194 K=16 λ=0 (2.7x), essen/boehme10/0275 K=16 λ=0 (2.4x), essen/boehme10/0327 K=16 λ=0 (2.2x), essen/boehme10/0389 K=16 λ=0 (2.2x), essen/boehme20/0042 K=16 λ=0 (2.5x), essen/boehme20/0248 K=16 λ=0 (2.3x), essen/erk20/0069 K=16 λ=0 (2.1x), essen/erk20/0101 K=16 λ=0 (2.5x), essen/erk20/0266 K=16 λ=0 (2.2x), essen/erk30/0283 K=16 λ=0 (2.5x), essen/fink0/0229 K=16 λ=0 (2.1x), essen/fink0/0232 K=16 λ=0 (2.2x), essen/fink0/0266 K=16 λ=0 (2.5x), essen/fink0/0540 K=16 λ=0 (2.4x), essen/han1/0509 K=16 λ=0 (2.2x), essen/lot/0462 K=16 λ=0 (2.2x), essen/zuccal0/0452 K=16 λ=0 (2.0x), essen/altdeu20/0121 K=16 λ=-1 (2.4x), essen/boehme10/0194 K=16 λ=-1 (2.7x), essen/boehme10/0275 K=16 λ=-1 (2.4x), essen/boehme10/0327 K=16 λ=-1 (2.2x), essen/boehme10/0389 K=16 λ=-1 (2.2x), essen/boehme20/0042 K=16 λ=-1 (2.6x), essen/boehme20/0248 K=16 λ=-1 (2.3x), essen/erk20/0069 K=16 λ=-1 (2.1x), essen/erk20/0101 K=16 λ=-1 (2.5x), essen/erk20/0266 K=16 λ=-1 (2.3x), essen/erk30/0283 K=16 λ=-1 (2.4x), essen/fink0/0229 K=16 λ=-1 (2.1x), essen/fink0/0232 K=16 λ=-1 (2.2x), essen/fink0/0266 K=16 λ=-1 (2.5x), essen/fink0/0540 K=16 λ=-1 (2.5x), essen/han1/0509 K=16 λ=-1 (2.1x), essen/lot/0462 K=16 λ=-1 (2.2x), essen/zuccal0/0452 K=16 λ=-1 (2.0x)
