# Phase A: price-only networks trained on PDE prices

Setup as Phase 1 (`phase1_report.md`) except for the training target: the Bermudan
PDE price of every option (`data/pde_prices_100k.csv`, `experiments/pde_prices.py`)
instead of the simulated label price. 15 architectures (3/4/5 layers x
64/96/128/192/256 units), SiLU, loss on the price only (L0), 3 seeds, 45 runs
(`experiments/nn_configs/phaseA.yaml`). Greeks by automatic differentiation of the
net; no Greek is used in training. Same 80/10/10 split as Phase 1 (checked: identical
train, validation and test options).

Ground truth: full Bermudan-PDE Greeks (`generate_labels.exact`) for all 10,000 test
options (`sample1000_exact.csv` plus `data/pde_exact_test.csv`,
`experiments/pde_exact_test.py`). Numbers: `bias_test/`, `experiments/nn_bias.py`.

## Best architecture

5 x 256, in Phase A and in Phase 1 (lowest validation loss, mean over seeds).
5 x 192 and 5 x 128 are within seed noise; depth matters more than width.
Every Phase A run reached the 6,000-epoch cap (Phase 1 runs stopped early).

## Errors on all 10,000 test options (5 x 256, mean of 3 seeds)

Error = x - PDE, in % of mean |PDE|. **Bold** bias: 95 % interval excludes 0.
**Bold** MAE: best of the three.

| Greek | Phase A bias | Phase A MAE | Phase 1 bias | Phase 1 MAE | labels bias | labels MAE |
|---|---|---|---|---|---|---|
| price | +0.001 | **0.019** | **+0.017** | 0.034 | **+0.017** | 0.055 |
| delta | +0.002 | **0.20** | +0.007 | 0.25 | **-0.037** | 0.32 |
| gamma | +0.39 | 5.2 | +0.24 | 5.9 | **+0.28** | **4.4** |
| theta | -0.011 | 0.22 | **-0.015** | 0.28 | **-0.043** | **0.15** |
| vega | **-0.031** | **0.36** | -0.020 | 0.47 | **+0.048** | 1.13 |
| rho | -0.027 | **0.96** | +0.037 | 1.34 | **+0.47** | 1.01 |
| phi | +0.013 | 0.99 | -0.058 | 1.34 | **-0.34** | **0.85** |
| vanna | **+2.2** | **10.3** | **+2.1** | 11.6 | -0.40 | 14.7 |
| volga | **+3.9** | **20.1** | **+4.3** | 23.1 | **+6.1** | 32.4 |
| charm | **+1.14** | **5.3** | **+1.13** | 6.0 | **+1.28** | 6.3 |
| delta_r | **-2.6** | 12.2 | **-2.7** | 14.0 | **-2.8** | **7.3** |
| delta_d | **+3.1** | 14.2 | **+3.1** | 16.0 | **+2.6** | **7.4** |

## Without the 332 options in the immediate-exercise region

| Greek | Phase A bias | Phase A MAE | Phase 1 bias | Phase 1 MAE | labels bias | labels MAE |
|---|---|---|---|---|---|---|
| price | **+0.001** | **0.018** | **+0.019** | 0.033 | **+0.017** | 0.057 |
| delta | -0.008 | **0.18** | -0.007 | 0.23 | **-0.042** | 0.34 |
| gamma | -0.59 | **3.7** | **-0.80** | 4.3 | **+0.27** | 4.4 |
| theta | -0.009 | 0.20 | -0.010 | 0.26 | **-0.042** | **0.15** |
| vega | **-0.043** | **0.30** | **-0.037** | 0.39 | +0.045 | 1.13 |
| rho | +0.035 | **0.81** | **+0.11** | 1.16 | **+0.47** | 1.00 |
| phi | **-0.054** | **0.82** | **-0.14** | 1.14 | **-0.35** | 0.84 |
| vanna | +0.05 | **7.3** | -0.20 | 8.4 | -0.53 | 14.5 |
| volga | +0.22 | **14.9** | +0.27 | 17.7 | **+5.9** | 32.1 |
| charm | **+1.60** | **4.7** | **+1.62** | 5.3 | **+1.33** | 6.3 |
| delta_r | +0.22 | 8.5 | +0.19 | 10.1 | **-2.6** | **7.1** |
| delta_d | -0.19 | 9.7 | -0.31 | 11.5 | **+2.4** | **7.2** |

## Findings

1. Training on PDE prices beats training on label prices for every Greek (price
   error about halved, Greeks 10-25 % lower).
2. A net trained on labels keeps the labels' bias: Phase 1's price bias (+0.017 %)
   equals the labels'. Trained on the PDE, the price bias is gone.
3. Autodiff Greeks of the PDE-trained net beat the simulated labels for price, Delta,
   Vega (3-4x), Rho, Vanna and Volga (about 2x), Charm, and Gamma outside the exercise
   region. The labels remain better for Theta, Delta_r and Delta_d; Phi is similar.
4. The nets' Vanna, Volga, Delta_r and Delta_d biases come from the exercise region
   (true value 0 there; the smooth net cannot follow the kink) and vanish without it.
   The labels' biases (Rho, Phi, Volga, Delta_r, Delta_d) remain: they come from the
   simulation.
5. Charm shows the same +1 to +1.6 % bias for every method, including the net that
   never saw a label: probably the PDE Charm itself, to be checked.
6. Train and validation loss differ by about 15 % at the end: little overfitting, so
   more PDE data should help only a little; longer training may help more.
