# E7 - rest model ablation (K = 8, λ = 0, 40 themes)

HOLD scores log(1 − q) and REST log q on top of R, q = P(rest | no onset) from the corpus. Samplers: mean over 100 exact samples at τ = 1; mean over themes. rests = share of REST ticks; beat 3 = positions 8–11; phrase end = measures 3 mod 4; rest length = mean run of REST ticks; gap = J_dp − J per measure under the row's own model; Melody = Melody(variation, theme).

| Method | rests | rests, beat 3 | rests, phrase end | rests, elsewhere | rest length (ticks) | gap / measure | durations | rhythms / measure | Melody | musicality |
|---|---|---|---|---|---|---|---|---|---|---|
| No rest model (paper), counter DP | 0.000 | 0.000 | 0.000 | 0.000 | – | 0.00 | 1.00 | 0.14 | 0.12 | -1.31 |
| No rest model (paper), exact sampling τ = 1 | 0.251 | 0.264 | 0.248 | 0.246 | 1.13 | 4.84 | 3.41 | 0.71 | 0.07 | -1.70 |
| q(position), counter DP | 0.000 | 0.000 | 0.000 | 0.000 | – | 0.00 | 1.00 | 0.14 | 0.12 | -1.31 |
| q(position), exact sampling τ = 1 | 0.025 | 0.068 | 0.025 | 0.011 | 1.03 | 6.17 | 3.99 | 0.80 | 0.07 | -1.70 |
| q(position, measure in phrase), counter DP | 0.000 | 0.000 | 0.000 | 0.000 | – | 0.00 | 1.00 | 0.14 | 0.12 | -1.31 |
| q(position, measure in phrase), exact sampling τ = 1 | 0.025 | 0.069 | 0.062 | 0.007 | 1.07 | 5.95 | 3.98 | 0.80 | 0.07 | -1.70 |
| **Theme** | 0.055 | 0.142 | 0.150 | 0.013 | 4.62 | – | 3.75 | 0.60 | 1.00 | -1.78 |
