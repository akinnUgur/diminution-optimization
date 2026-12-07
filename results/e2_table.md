# E2 - method comparison (40 themes, G1, E = theme onsets on weak beats)

## λ = 0

Optimality gap, % of |J_dp| (mean ± std over themes; 0 = optimal)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| ILP (SCIP) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Greedy | 60.95 ± 9.02 | 68.26 ± 4.27 | 38.25 ± 2.29 | 3.62 ± 1.56 |
| Uniform random, best of 100 | 154.66 ± 19.45 | 140.97 ± 15.02 | 77.09 ± 12.43 | 38.01 ± 9.32 |
| Uniform random, mean of 100 | 193.76 ± 21.59 | 169.65 ± 16.16 | 95.29 ± 13.47 | 48.06 ± 10.29 |
| Locally normalised sampling (approx.), best of 100 | 31.52 ± 5.38 | 57.31 ± 4.70 | 31.89 ± 2.37 | 9.50 ± 1.39 |
| Locally normalised sampling (approx.), mean of 100 | 60.68 ± 4.80 | 74.52 ± 3.08 | 42.16 ± 2.03 | 13.76 ± 1.55 |
| Exact sampling τ = 1, best of 100 | 9.63 ± 2.75 | 16.07 ± 2.71 | 12.98 ± 1.80 | 7.58 ± 1.03 |
| Exact sampling τ = 1, mean of 100 | 27.92 ± 2.92 | 27.72 ± 1.97 | 19.75 ± 1.51 | 10.79 ± 1.18 |

Absolute gap, (J_dp − J_method) per measure, log-probability units (mean ± std)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| ILP (SCIP) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Greedy | 4.78 ± 0.68 | 11.91 ± 0.66 | 13.86 ± 0.77 | 2.31 ± 0.98 |
| Uniform random, best of 100 | 12.15 ± 1.64 | 24.63 ± 2.85 | 27.97 ± 4.73 | 24.31 ± 6.08 |
| Uniform random, mean of 100 | 15.22 ± 1.81 | 29.64 ± 3.17 | 34.57 ± 5.15 | 30.74 ± 6.74 |
| Locally normalised sampling (approx.), best of 100 | 2.48 ± 0.45 | 10.01 ± 0.87 | 11.56 ± 0.96 | 6.07 ± 0.91 |
| Locally normalised sampling (approx.), mean of 100 | 4.77 ± 0.43 | 13.01 ± 0.60 | 15.28 ± 0.81 | 8.79 ± 1.01 |
| Exact sampling τ = 1, best of 100 | 0.76 ± 0.21 | 2.81 ± 0.47 | 4.70 ± 0.65 | 4.85 ± 0.65 |
| Exact sampling τ = 1, mean of 100 | 2.19 ± 0.22 | 4.84 ± 0.33 | 7.16 ± 0.54 | 6.89 ± 0.73 |

Variety and Melody(variation, theme) at K = 8 (mean over themes; ILP = DP up to ties). durations = distinct note durations; rhythms / measure = distinct onset patterns / measures; leaps > 4 = share of intervals > 4 semitones; repeats = share of repeated pitches

| Method | Melody | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats |
|---|---|---|---|---|---|---|
| Counter DP | 0.12 | 1.00 | 0.14 | 0.01 | 1.47 | 0.26 |
| Greedy | 0.06 | 3.23 | 0.16 | 0.06 | 0.93 | 0.69 |
| Uniform random, best of 100 | 0.02 | 3.73 | 0.75 | 0.30 | 3.21 | 0.17 |
| Uniform random, mean of 100 | 0.01 | 3.62 | 0.81 | 0.39 | 3.72 | 0.12 |
| Locally normalised sampling (approx.), best of 100 | 0.06 | 3.83 | 0.67 | 0.09 | 1.99 | 0.23 |
| Locally normalised sampling (approx.), mean of 100 | 0.05 | 3.86 | 0.62 | 0.14 | 2.29 | 0.22 |
| Exact sampling τ = 1, best of 100 | 0.09 | 2.98 | 0.46 | 0.05 | 1.80 | 0.23 |
| Exact sampling τ = 1, mean of 100 | 0.07 | 3.41 | 0.71 | 0.08 | 1.94 | 0.23 |
| **Theme** | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 |

Wall time per theme, s (median over themes of the median of 5 runs; samplers: the whole batch of 100)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.093 | 0.093 | 0.094 | 0.095 |
| ILP (SCIP) | 1.203 | 1.148 | 1.164 | 1.304 |
| Greedy | 0.039 | 0.039 | 0.039 | 0.040 |
| Uniform random, 100 samples | 0.157 | 0.167 | 0.186 | 0.189 |
| Locally normalised sampling (approx.), 100 samples | 0.298 | 0.303 | 0.310 | 0.311 |
| Exact sampling τ = 1, 100 samples | 0.197 | 0.201 | 0.215 | 0.223 |

CPU time per theme, s (median over themes of the mean of 5 runs)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.094 | 0.092 | 0.094 | 0.097 |
| ILP (SCIP) | 1.191 | 1.128 | 1.164 | 1.316 |
| Greedy | 0.039 | 0.041 | 0.041 | 0.041 |
| Uniform random, 100 samples | 0.156 | 0.167 | 0.189 | 0.188 |
| Locally normalised sampling (approx.), 100 samples | 0.300 | 0.302 | 0.309 | 0.311 |
| Exact sampling τ = 1, 100 samples | 0.197 | 0.200 | 0.219 | 0.225 |

## λ = -1

Optimality gap, % of |J_dp| (mean ± std over themes; 0 = optimal)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| ILP (SCIP) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Greedy | 60.11 ± 8.98 | 67.32 ± 3.73 | 38.38 ± 2.07 | 3.86 ± 1.33 |
| Uniform random, best of 100 | 148.70 ± 19.42 | 139.19 ± 15.54 | 77.05 ± 12.55 | 38.15 ± 9.26 |
| Uniform random, mean of 100 | 186.48 ± 21.82 | 167.52 ± 16.33 | 95.21 ± 13.40 | 48.23 ± 10.21 |
| Locally normalised sampling (approx.), best of 100 | 31.46 ± 4.78 | 58.58 ± 4.21 | 32.32 ± 2.35 | 9.62 ± 1.32 |
| Locally normalised sampling (approx.), mean of 100 | 59.66 ± 4.91 | 74.45 ± 3.15 | 42.65 ± 1.95 | 13.94 ± 1.50 |
| Exact sampling τ = 1, best of 100 | 10.90 ± 3.29 | 16.73 ± 2.12 | 13.31 ± 1.50 | 7.71 ± 1.20 |
| Exact sampling τ = 1, mean of 100 | 29.16 ± 3.31 | 28.32 ± 1.98 | 20.12 ± 1.45 | 11.01 ± 1.15 |

Absolute gap, (J_dp − J_method) per measure, log-probability units (mean ± std)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| ILP (SCIP) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Greedy | 4.85 ± 0.69 | 11.88 ± 0.55 | 13.96 ± 0.69 | 2.47 ± 0.84 |
| Uniform random, best of 100 | 12.02 ± 1.64 | 24.58 ± 2.90 | 28.05 ± 4.77 | 24.44 ± 6.05 |
| Uniform random, mean of 100 | 15.07 ± 1.81 | 29.59 ± 3.16 | 34.66 ± 5.12 | 30.90 ± 6.70 |
| Locally normalised sampling (approx.), best of 100 | 2.54 ± 0.39 | 10.34 ± 0.75 | 11.76 ± 0.95 | 6.16 ± 0.86 |
| Locally normalised sampling (approx.), mean of 100 | 4.82 ± 0.43 | 13.14 ± 0.57 | 15.52 ± 0.78 | 8.93 ± 0.98 |
| Exact sampling τ = 1, best of 100 | 0.88 ± 0.25 | 2.95 ± 0.36 | 4.84 ± 0.53 | 4.93 ± 0.76 |
| Exact sampling τ = 1, mean of 100 | 2.35 ± 0.23 | 5.00 ± 0.32 | 7.32 ± 0.51 | 7.05 ± 0.71 |

Variety and Melody(variation, theme) at K = 8 (mean over themes; ILP = DP up to ties). durations = distinct note durations; rhythms / measure = distinct onset patterns / measures; leaps > 4 = share of intervals > 4 semitones; repeats = share of repeated pitches

| Method | Melody | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats |
|---|---|---|---|---|---|---|
| Counter DP | 0.12 | 1.12 | 0.14 | 0.01 | 1.52 | 0.23 |
| Greedy | 0.06 | 4.10 | 0.16 | 0.07 | 1.12 | 0.62 |
| Uniform random, best of 100 | 0.02 | 3.73 | 0.77 | 0.30 | 3.21 | 0.16 |
| Uniform random, mean of 100 | 0.01 | 3.62 | 0.81 | 0.39 | 3.72 | 0.12 |
| Locally normalised sampling (approx.), best of 100 | 0.06 | 3.77 | 0.68 | 0.11 | 2.04 | 0.24 |
| Locally normalised sampling (approx.), mean of 100 | 0.05 | 3.81 | 0.62 | 0.15 | 2.31 | 0.21 |
| Exact sampling τ = 1, best of 100 | 0.07 | 3.08 | 0.48 | 0.06 | 1.81 | 0.24 |
| Exact sampling τ = 1, mean of 100 | 0.06 | 3.40 | 0.72 | 0.09 | 1.97 | 0.23 |
| **Theme** | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 |

Wall time per theme, s (median over themes of the median of 5 runs; samplers: the whole batch of 100)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.092 | 0.095 | 0.093 | 0.095 |
| ILP (SCIP) | 1.124 | 1.142 | 1.187 | 1.304 |
| Greedy | 0.039 | 0.039 | 0.039 | 0.039 |
| Uniform random, 100 samples | 0.156 | 0.171 | 0.183 | 0.185 |
| Locally normalised sampling (approx.), 100 samples | 0.297 | 0.306 | 0.300 | 0.302 |
| Exact sampling τ = 1, 100 samples | 0.197 | 0.206 | 0.210 | 0.219 |

CPU time per theme, s (median over themes of the mean of 5 runs)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| Counter DP | 0.094 | 0.095 | 0.094 | 0.094 |
| ILP (SCIP) | 1.114 | 1.139 | 1.180 | 1.294 |
| Greedy | 0.041 | 0.039 | 0.039 | 0.037 |
| Uniform random, 100 samples | 0.158 | 0.172 | 0.183 | 0.186 |
| Locally normalised sampling (approx.), 100 samples | 0.298 | 0.302 | 0.305 | 0.302 |
| Exact sampling τ = 1, 100 samples | 0.198 | 0.206 | 0.211 | 0.219 |

## Problem size (mean over themes; the same for both λ)

| Method | K = 4 | K = 8 | K = 12 | K = 16 |
|---|---|---|---|---|
| States \|S\| = 3·\|P\| | 35 | 35 | 35 | 35 |
| Counter DP extended states \|S\|·(K+1) | 176 | 317 | 458 | 599 |
| ILP variables | 37607 | 37607 | 37607 | 37607 |

## Load check

Process: power throttling off, sleep blocked.

Cases where greedy took more than 2x its median wall time: 0
