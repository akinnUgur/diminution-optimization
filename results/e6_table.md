# E6 - temperature sweep of the exact sampler (K = 8, λ = 0, 40 themes)

p_τ(x) ∝ exp(J(x)/τ) over the valid melodies, sampled exactly on the counter DP lattice. gap = J_dp − J (per measure, log-probability units) and % of |J_dp|; Melody = Melody(variation, theme); durations = distinct note durations; rhythms / measure = distinct onset patterns / measures; leaps > 4 = share of intervals > 4 semitones; repeats = share of repeated pitches; rests = share of REST ticks (diagnostic). distinct melodies = different melodies among the 100 samples.

## Mean over the 100 samples (what the sampler typically produces), mean over themes

| Method | gap / measure | gap % | musicality | Melody | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats | rests | distinct melodies |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Counter DP (τ → 0) | 0.00 | 0.00 | -1.31 | 0.12 | 1.00 | 0.14 | 0.01 | 1.47 | 0.26 | 0.00 | 1.0 |
| Exact sampling τ = 0.1 | 0.11 | 0.64 | -1.32 | 0.12 | 2.00 | 0.14 | 0.01 | 1.48 | 0.26 | 0.25 | 100.0 |
| Exact sampling τ = 0.25 | 0.56 | 3.22 | -1.38 | 0.12 | 2.03 | 0.14 | 0.02 | 1.50 | 0.26 | 0.25 | 100.0 |
| Exact sampling τ = 0.5 | 1.71 | 9.80 | -1.49 | 0.10 | 2.53 | 0.30 | 0.03 | 1.63 | 0.26 | 0.25 | 100.0 |
| Exact sampling τ = 1 | 4.84 | 27.72 | -1.70 | 0.07 | 3.41 | 0.71 | 0.08 | 1.94 | 0.23 | 0.25 | 100.0 |
| Exact sampling τ = 2 | 10.69 | 61.22 | -2.04 | 0.04 | 3.83 | 0.96 | 0.17 | 2.44 | 0.20 | 0.25 | 100.0 |
| Locally normalised sampling (approx.) | 13.01 | 74.52 | -1.88 | 0.05 | 3.86 | 0.62 | 0.14 | 2.29 | 0.22 | 0.36 | 100.0 |
| **Theme** | – | – | -1.78 | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 | 0.06 | – |

## Best of the 100 samples (highest J), mean over themes

| Method | gap / measure | gap % | musicality | Melody | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats | rests | distinct melodies |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Counter DP (τ → 0) | 0.00 | 0.00 | -1.31 | 0.12 | 1.00 | 0.14 | 0.01 | 1.47 | 0.26 | 0.00 | 1.0 |
| Exact sampling τ = 0.1 | 0.01 | 0.07 | -1.31 | 0.13 | 2.00 | 0.14 | 0.01 | 1.46 | 0.27 | 0.25 | 100.0 |
| Exact sampling τ = 0.25 | 0.22 | 1.26 | -1.33 | 0.12 | 2.00 | 0.14 | 0.01 | 1.49 | 0.26 | 0.25 | 100.0 |
| Exact sampling τ = 0.5 | 0.83 | 4.78 | -1.41 | 0.12 | 2.08 | 0.16 | 0.02 | 1.54 | 0.25 | 0.25 | 100.0 |
| Exact sampling τ = 1 | 2.81 | 16.07 | -1.57 | 0.09 | 2.98 | 0.46 | 0.05 | 1.80 | 0.23 | 0.24 | 100.0 |
| Exact sampling τ = 2 | 6.97 | 39.89 | -1.83 | 0.05 | 3.67 | 0.86 | 0.11 | 2.10 | 0.22 | 0.25 | 100.0 |
| Locally normalised sampling (approx.) | 10.01 | 57.31 | -1.69 | 0.06 | 3.83 | 0.67 | 0.09 | 1.99 | 0.23 | 0.32 | 100.0 |
| **Theme** | – | – | -1.78 | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 | 0.06 | – |
