# Label analysis

/tmp/claude-0/-home-user-options-pricing/f81a052f-c998-5cd2-b891-be830e87f9df/scratchpad/labels100k/sample1000_exact.csv

## Data

- 1000 options from 1 file(s); 23 where exercising now is optimal (label exact)
- inputs: moneyness 0.8006-1.1996, sigma 0.0112-0.5959, T 0.168-1.994, r 0-0.05, d 0-0.05
- inside the validated range: 221 of 1000
- chosen spreads: alpha_S 0.0-25.0 % of S0, alpha_sigma 0.00-0.46 x sigma

## Sanity checks (labels)

| check                                 |   labels | ids                        |
|:--------------------------------------|---------:|:---------------------------|
| missing or infinite value             |        0 |                            |
| Delta outside [-1, 0]                 |        0 |                            |
| price below the exercise value K - S0 |        0 |                            |
| price above K                         |        0 |                            |
| negative Gamma                        |        4 | 17967, 79808, 48911, 97151 |
| negative Vega                         |        2 | 17967, 97151               |

## Exercise now?

- label and reference agree on 999 of 1000 options
- label exercises, reference does not: 1
- reference exercises, label does not: 0

## Accuracy of one label (errors in %)

| greek   |   n |   typical_error |   bias |   bias_se | significant   |   median_error |   heavy_tail |   worst |   worst_id |
|:--------|----:|----------------:|-------:|----------:|:--------------|---------------:|-------------:|--------:|-----------:|
| price   | 851 |            0.03 |   0.02 |      0    | yes           |           0    |        21.74 |    0.39 |      57826 |
| delta   | 937 |            0.19 |  -0.07 |      0.02 | yes           |          -0    |        22.73 |   -2.78 |      76052 |
| gamma   | 512 |            1.08 |   0.25 |      0.37 |               |           0    |        32.62 |  -92.05 |      11979 |
| theta   | 860 |            0.08 |  -0.02 |      0.01 |               |          -0    |        22.33 |    4    |      91860 |
| vega    | 930 |            0.47 |   0.1  |      0.14 |               |           0    |        24.19 |  -39.82 |      55816 |
| volga   | 189 |            4.71 |   3.13 |      3.58 |               |           0.01 |        37.04 |  308.06 |      75744 |
| vanna   | 355 |            3.65 |  -1.58 |      1.76 |               |           0    |        30.7  | -424.03 |      75744 |
| rho     | 853 |            0.53 |   0.53 |      0.09 | yes           |           0.04 |        22.27 |   52.64 |      85752 |
| phi     | 872 |            0.44 |  -0.44 |      0.08 | yes           |          -0.02 |        22.02 |  -52.86 |      85752 |
| delta_r | 261 |            0.37 |  -1.44 |      0.66 |               |           0    |        45.59 |   69.47 |      11260 |
| delta_d | 195 |            0.5  |   1.91 |      0.81 |               |          -0    |        43.59 |  -70.13 |      11260 |

## Where the bias is significant (mean error in %, 99 % level)

| greek   | input           | region           |   n |   bias |   bias_se |
|:--------|:----------------|:-----------------|----:|-------:|----------:|
| price   | validated range | outside          | 641 |   0.03 |      0    |
| price   | moneyness       | (0.8, 0.93]      | 311 |   0.02 |      0    |
| price   | moneyness       | (0.93, 1.061]    | 309 |   0.02 |      0.01 |
| price   | moneyness       | (1.061, 1.2]     | 231 |   0.03 |      0.01 |
| price   | sigma           | (0.222, 0.408]   | 319 |   0.02 |      0.01 |
| price   | sigma           | (0.408, 0.596]   | 331 |   0.03 |      0    |
| price   | T               | (0.167, 0.797]   | 256 |   0.03 |      0.01 |
| price   | T               | (0.797, 1.376]   | 297 |   0.02 |      0    |
| price   | r               | (-0.001, 0.015]  | 307 |   0.01 |      0    |
| price   | r               | (0.015, 0.0325]  | 283 |   0.02 |      0.01 |
| price   | r               | (0.0325, 0.05]   | 261 |   0.03 |      0.01 |
| price   | d               | (-0.001, 0.0175] | 279 |   0.04 |      0.01 |
| price   | d               | (0.0175, 0.035]  | 309 |   0.02 |      0.01 |
| price   | d               | (0.035, 0.05]    | 263 |   0.01 |      0    |
| delta   | validated range | outside          | 716 |  -0.07 |      0.02 |
| delta   | moneyness       | (1.061, 1.2]     | 295 |  -0.09 |      0.03 |
| delta   | T               | (0.797, 1.376]   | 315 |  -0.09 |      0.03 |
| delta   | r               | (0.015, 0.0325]  | 315 |  -0.09 |      0.03 |
| delta   | d               | (-0.001, 0.0175] | 323 |  -0.11 |      0.04 |
| theta   | validated range | inside           | 208 |  -0.04 |      0.01 |
| theta   | moneyness       | (0.8, 0.93]      | 282 |   0.08 |      0.03 |
| theta   | moneyness       | (0.93, 1.061]    | 307 |  -0.04 |      0.01 |
| theta   | moneyness       | (1.061, 1.2]     | 271 |  -0.09 |      0.01 |
| theta   | sigma           | (0.408, 0.596]   | 332 |  -0.05 |      0.01 |
| theta   | T               | (1.376, 1.994]   | 276 |  -0.07 |      0.01 |
| theta   | d               | (0.0175, 0.035]  | 307 |  -0.04 |      0.01 |
| rho     | validated range | outside          | 634 |   0.65 |      0.11 |
| rho     | moneyness       | (0.8, 0.93]      | 307 |   0.89 |      0.22 |
| rho     | moneyness       | (0.93, 1.061]    | 310 |   0.35 |      0.09 |
| rho     | moneyness       | (1.061, 1.2]     | 236 |   0.31 |      0.07 |
| rho     | sigma           | (0.222, 0.408]   | 303 |   0.34 |      0.08 |
| rho     | sigma           | (0.408, 0.596]   | 314 |   0.74 |      0.08 |
| rho     | T               | (0.797, 1.376]   | 310 |   0.68 |      0.2  |
| rho     | T               | (1.376, 1.994]   | 316 |   0.64 |      0.09 |
| rho     | r               | (-0.001, 0.015]  | 308 |   0.25 |      0.08 |
| rho     | r               | (0.015, 0.0325]  | 283 |   0.75 |      0.12 |
| rho     | r               | (0.0325, 0.05]   | 262 |   0.63 |      0.23 |
| rho     | d               | (0.0175, 0.035]  | 308 |   0.6  |      0.11 |
| rho     | d               | (0.035, 0.05]    | 265 |   0.75 |      0.22 |
| phi     | validated range | outside          | 652 |  -0.54 |      0.11 |
| phi     | moneyness       | (0.8, 0.93]      | 308 |  -0.79 |      0.21 |
| phi     | moneyness       | (0.93, 1.061]    | 316 |  -0.29 |      0.08 |
| phi     | moneyness       | (1.061, 1.2]     | 248 |  -0.21 |      0.05 |
| phi     | sigma           | (0.222, 0.408]   | 309 |  -0.3  |      0.07 |
| phi     | sigma           | (0.408, 0.596]   | 319 |  -0.54 |      0.07 |
| phi     | T               | (0.797, 1.376]   | 310 |  -0.59 |      0.19 |
| phi     | T               | (1.376, 1.994]   | 318 |  -0.52 |      0.08 |
| phi     | r               | (-0.001, 0.015]  | 313 |  -0.18 |      0.07 |
| phi     | r               | (0.015, 0.0325]  | 295 |  -0.6  |      0.1  |
| phi     | d               | (0.0175, 0.035]  | 317 |  -0.51 |      0.11 |
| phi     | d               | (0.035, 0.05]    | 268 |  -0.66 |      0.22 |
| delta_r | moneyness       | (0.8, 0.93]      |  64 |  -5.91 |      2.17 |
| delta_r | r               | (0.0325, 0.05]   |  59 |  -4.45 |      1.71 |
| delta_d | moneyness       | (0.8, 0.93]      |  49 |   8.03 |      2.42 |
| delta_d | r               | (0.0325, 0.05]   |  53 |   4.95 |      1.86 |

## Largest errors (in units of the typical error)

| file                 |    id |   moneyness |   sigma |    T |    r |    d | greek   |   error_% |   x_typical |
|:---------------------|------:|------------:|--------:|-----:|-----:|-----:|:--------|----------:|------------:|
| sample1000_exact.csv | 11260 |        0.99 |    0.04 | 1.79 | 0.03 | 0    | delta_r |     69.47 |      190.2  |
| sample1000_exact.csv | 79808 |        0.85 |    0.02 | 1.84 | 0.03 | 0.04 | delta_r |     62.53 |      171.21 |
| sample1000_exact.csv | 75744 |        0.86 |    0.05 | 1.98 | 0.03 | 0.03 | delta_r |    -53.65 |      146.89 |
| sample1000_exact.csv | 85752 |        0.82 |    0.06 | 0.96 | 0.04 | 0.04 | delta_r |    -52.01 |      142.41 |
| sample1000_exact.csv | 92607 |        0.86 |    0.08 | 1.63 | 0.01 | 0.01 | delta_r |    -51.46 |      140.9  |
| sample1000_exact.csv | 91860 |        0.91 |    0.15 | 0.36 | 0.04 | 0.04 | delta_r |    -44.17 |      120.93 |
| sample1000_exact.csv | 50664 |        0.84 |    0.08 | 0.95 | 0.03 | 0.04 | delta_d |     46.01 |       91.17 |
| sample1000_exact.csv | 15416 |        0.81 |    0.1  | 1.5  | 0.04 | 0.05 | delta_r |    -32.78 |       89.74 |
| sample1000_exact.csv | 55816 |        0.83 |    0.11 | 1.34 | 0.03 | 0.03 | vega    |    -39.82 |       85.19 |
| sample1000_exact.csv | 11979 |        0.92 |    0.05 | 1.57 | 0.02 | 0.02 | gamma   |    -92.05 |       85.15 |

