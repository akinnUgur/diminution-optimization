# E4 - style test: Essen tables on 10 Bach chorale sopranos (counter DP, K = 8)

Each cell: Bach / Essen (Essen = E1 main set, 40 themes). Mean over themes.

| | Melody | musicality | match | durations | rhythms / measure | leaps > 4 | mean abs. interval | repeats |
|---|---|---|---|---|---|---|---|---|
| DP, λ = -1 | 0.19 / 0.12 | -1.30 / -1.33 | 0.01 / 0.00 | 1.10 / 1.12 | 0.12 / 0.14 | 0.01 / 0.02 | 1.60 / 1.52 | 0.19 / 0.23 |
| DP, λ = 0 | 0.19 / 0.12 | -1.29 / -1.31 | 0.19 / 0.32 | 1.00 / 1.00 | 0.12 / 0.14 | 0.01 / 0.01 | 1.58 / 1.47 | 0.20 / 0.26 |
| DP, λ = 1 | 0.12 / 0.14 | -1.36 / -1.36 | 0.81 / 0.82 | 1.20 / 1.15 | 0.14 / 0.15 | 0.01 / 0.01 | 1.44 / 1.47 | 0.28 / 0.27 |
| DP, λ = 3 | 0.13 / 0.19 | -1.42 / -1.44 | 1.00 / 0.97 | 1.60 / 1.43 | 0.17 / 0.18 | 0.01 / 0.03 | 1.44 / 1.56 | 0.27 / 0.26 |
| Exact sampling τ = 1, λ = 0 (mean of 100) | 0.08 / – | -1.69 / – | 0.21 / – | 3.46 / – | 0.71 / – | 0.08 / – | 1.92 / – | 0.22 / – |
| **Themes** | – / – | -1.65 / -1.78 | – / – | 3.90 / 3.75 | 0.57 / 0.60 | 0.05 / 0.10 | 1.69 / 2.05 | 0.16 / 0.23 |

Essen has no exact-sampler row in E1; its values are in results/e6_table.md (τ = 1).
