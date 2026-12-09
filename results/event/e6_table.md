# E6 - temperature sweep of the exact sampler (K = 8, λ = 0, 40 themes)

p_τ(x) ∝ exp(J(x)/τ) over the valid melodies, sampled exactly on the counter DP lattice. gap = J_dp − J (per measure, log-probability units) and % of |J_dp|; Melody = Melody(variation, theme); durations = distinct note durations; rhythms / measure = distinct onset patterns / measures; leaps > 4 = share of intervals > 4 semitones; repeats = share of repeated pitches; rests = share of REST ticks (diagnostic). distinct melodies = different melodies among the 100 samples.

## Mean over the 100 samples (what the sampler typically produces), mean over themes

| Method | gap / measure | gap % | musicality | Melody | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats | rests | distinct melodies |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Counter DP (τ → 0) | 0.00 | 0.00 | -1.31 | 0.12 | 1.00 | 0.14 | 0.01 | 1.47 | 0.26 | 0.00 | 1.0 |
| Exact sampling τ = 0.1 | 0.11 | 0.65 | -1.32 | 0.12 | 1.00 | 0.14 | 0.01 | 1.48 | 0.26 | 0.00 | 97.7 |
| Exact sampling τ = 0.25 | 0.57 | 3.35 | -1.38 | 0.12 | 1.21 | 0.15 | 0.02 | 1.51 | 0.26 | 0.00 | 100.0 |
| Exact sampling τ = 0.5 | 1.89 | 11.12 | -1.49 | 0.10 | 3.16 | 0.36 | 0.03 | 1.63 | 0.25 | 0.00 | 100.0 |
| Exact sampling τ = 1 | 5.55 | 32.59 | -1.70 | 0.07 | 3.99 | 0.85 | 0.08 | 1.95 | 0.23 | 0.00 | 100.0 |
| Exact sampling τ = 2 | 11.91 | 69.89 | -2.04 | 0.04 | 4.36 | 0.98 | 0.17 | 2.45 | 0.20 | 0.03 | 100.0 |
| Locally normalised sampling (approx.) | 11.57 | 67.88 | -1.87 | 0.05 | 5.19 | 0.69 | 0.14 | 2.29 | 0.22 | 0.01 | 100.0 |
| **Theme** | – | – | -1.78 | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 | 0.06 | – |

## Best of the 100 samples (highest J), mean over themes

| Method | gap / measure | gap % | musicality | Melody | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats | rests | distinct melodies |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Counter DP (τ → 0) | 0.00 | 0.00 | -1.31 | 0.12 | 1.00 | 0.14 | 0.01 | 1.47 | 0.26 | 0.00 | 1.0 |
| Exact sampling τ = 0.1 | 0.01 | 0.07 | -1.31 | 0.13 | 1.00 | 0.14 | 0.01 | 1.46 | 0.27 | 0.00 | 97.7 |
| Exact sampling τ = 0.25 | 0.23 | 1.33 | -1.34 | 0.12 | 1.00 | 0.14 | 0.01 | 1.50 | 0.25 | 0.00 | 100.0 |
| Exact sampling τ = 0.5 | 0.89 | 5.25 | -1.41 | 0.12 | 1.68 | 0.18 | 0.02 | 1.54 | 0.25 | 0.00 | 100.0 |
| Exact sampling τ = 1 | 3.19 | 18.73 | -1.56 | 0.07 | 3.75 | 0.59 | 0.04 | 1.72 | 0.25 | 0.00 | 100.0 |
| Exact sampling τ = 2 | 7.98 | 46.84 | -1.85 | 0.06 | 4.10 | 0.94 | 0.11 | 2.19 | 0.21 | 0.01 | 100.0 |
| Locally normalised sampling (approx.) | 8.76 | 51.39 | -1.73 | 0.06 | 4.83 | 0.72 | 0.11 | 2.05 | 0.24 | 0.00 | 100.0 |
| **Theme** | – | – | -1.78 | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 | 0.06 | – |
