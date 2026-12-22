# Neural-network surrogate: experiment plan

Goal: train MLPs that price Bermudan puts and give their Greeks by automatic
differentiation, then test whether putting the (noisy) Monte Carlo Greeks in the
loss helps, and how the network reacts to more label noise.

## Data

- `data/labels_100k.csv`: 100,000 Bermudan puts (S0 = 100, 252 exercise dates a
  year), price and 12 Greeks from the simulated-Greeks method (see `data/labels_100k.md`).
- Typical error of one label against the PDE (1,000-label check,
  `results/diagnostics/labels_100k_check/report.md`): price 0.03 %, Delta and Theta
  0.2 %, Vega, Rho, Phi about 0.5 %, Gamma about 1 %, Volga and Vanna 4-5 %, with
  heavy tails.

### Split (fixed seed, same for every run)

| Set | Size | Use |
|---|---|---|
| Train | 80,000 | weights are fitted on these |
| Validation | 10,000 | early stopping, learning-rate schedule, choosing between models |
| Test | 10,000 | scored once at the end; contains the 1,000 options with PDE values |

The 1,000 options of `results/diagnostics/labels_100k_check/sample1000_exact.csv`
are forced into the test set. Each model gets two test scores:

- **test vs labels** (10,000): error including the labels' Monte Carlo noise;
- **test vs PDE** (1,000): the network's true error. The labels' own error against
  the PDE on the same 1,000 is the reference line: a network below it has beaten
  its training labels.

## Inputs, output, Greeks

- Inputs (5): moneyness S/K, sigma, T, r, d, standardised on the train set.
- Output: price / K (the price is homogeneous of degree 1 in S and K).
- Greeks by autodiff of the network, converted to the label conventions:
  Delta = dP/dS, Gamma = d2P/dS2, Vega = dP/dsigma, Theta = -dP/dT,
  Rho = dP/dr, Phi = dP/dd; second-order Volga, Vanna, Charm, dDelta/dr,
  dDelta/dd for evaluation only.

## Model and training (all phases)

- MLP, no batch norm, no dropout. Activation SiLU (GELU as a check, see below).
- Depth 3, 4, 5 hidden layers x width 64, 96, 128, 192, 256: **15 architectures**.
- Adam, batch 4,096, learning rate 1e-3, halved after 100 epochs without
  improvement of the validation loss (down to 1e-6); early stopping after 300 epochs
  without a 0.1 % improvement, best-validation weights kept; maximum 6,000 epochs.
  (A first try with lr patience 30, stopping patience 100 and 3,000 epochs cut the
  learning rate too early: 3 x 192 ended worse than 3 x 128, still improving.
  Those 4 runs are in `results/nn_archive/phase1_v1/` on `colab-results`.)
- Seeds: **3 per configuration** (0, 1, 2); the seed sets the weights and the batch
  order, not the split.
- float32 for training; evaluation of the Greeks in float64.

## Loss

L = MSE(price) / s_price^2 + sum over Greeks g of lambda_g * MSE(g) / s_g^2

s_g is a robust scale of Greek g on the train set (interquartile range), so that
Vega (~30) does not swamp Gamma (~0.01) and the few huge short-maturity Gammas do
not set the scale. lambda_g = 1 unless stated.

| Loss | Terms |
|---|---|
| L0 | price only |
| L1 | price + Delta, Vega, Theta, Rho, Phi (one backward pass) |
| L2 | L1 + Gamma (second derivative, about 3x the cost) |

Volga, Vanna, Charm, dDelta/dr and dDelta/dd stay out of every loss (labels too
noisy); they are only evaluated.

## Phases

| Phase | What | Runs |
|---|---|---|
| A | L0 on the **PDE prices** (`data/pde_prices_100k.csv`, no Monte Carlo noise), 15 architectures, SiLU, 3 seeds (`phaseA`) | 45 |
| 1 | L0, 15 architectures, SiLU, 3 seeds | 45 |
| 1b | GELU check with L0: 5 x 256, 5 x 96, 4 x 256 (best of phase 1), 3 seeds (`phase1_gelu`) | 9 |
| 2 | L1, 15 architectures, SiLU, 3 seeds | 45 |
| 3 | L2, 15 architectures, SiLU, 3 seeds | 45 |
| 4 | GELU check: the 3 best architectures of phase 3, with L0 and L2, 3 seeds | 18 |
| 5 | Noise: best architecture of phase 3, SiLU, see below | 72 |
| | **Total** | **225** |

"Best" = lowest validation loss averaged over the 3 seeds (never the test set).

### Phase A: price-only networks on noise-free prices

The same networks and settings as phase 1, but trained on the PDE price of every
option (`experiments/pde_prices.py`: the Bermudan PDE of `generate_labels.exact`
without the parameter bumps, about 0.25 s an option) instead of the Monte Carlo
label. Its Greek errors against the PDE are what a price-only network can do at
best; phase 1 minus phase A is what the labels' noise in the price costs. Scores:
`test_pde_*` (1,000 options, all Greeks, as in every phase) and `test_pdeall_*`
(all 10,000 test options: price and the grid's Delta, Gamma, Theta, Charm).

### Phase 5: label noise

Extra Gaussian noise is added to the train and validation labels (never to the
test labels) so that the total noise of each quantity is k times its typical label
error from the PDE check, k in {1 (labels as they are), 2, 5, 10}. Drawn once per
seed and kept fixed.

Runs: k (4) x loss {L0, L1, L2} (3) x {MSE, Huber} (2) x 3 seeds = 72.

Questions it answers:

1. Does the network blow up or degrade gracefully as the Greek noise grows?
2. At equal noise, is price + noisy Greeks (L1, L2) better than price alone (L0)?
3. Does Huber help against the heavy-tailed Gamma noise?
4. Does the network's Greek beat its own label (error vs PDE below the label's)?

## Metrics (per run, on validation and test)

For price and each Greek: RMSE, mean absolute error, relative error (%), max
absolute error, R^2. Against the labels (10,000) and against the PDE (1,000).
Plus no-arbitrage checks on a grid: price >= intrinsic, Delta in [-1, 0],
Gamma >= 0, Vega >= 0.

Plots for the final models: each Greek against the input it is the derivative
with respect to (Delta and Gamma vs S/K, Vega vs sigma, Theta vs T, Rho vs r, Phi
vs d) with the network, the labels and the PDE on the same axes; error heatmaps
over (S/K, T) and (S/K, sigma).

Expected weak spot: Gamma jumps at the early-exercise boundary (3,405 options are
in the exercise region), which a smooth network cannot reproduce exactly.

## Code and where it runs

```
nnpricing/          data.py  model.py  losses.py  train.py  metrics.py  plots.py
experiments/nn_sweep.py            runs a config, appends to the results, skips finished runs
experiments/nn_configs/*.yaml      one file per phase
notebooks/colab_run.ipynb          clone, install, run a phase, push results
results/nn/runs.csv                one row per run: config, seed, metrics, epochs, time
results/nn/ckpt/                   best weights of each run (small)
```

- Code is written and tested here on branch `carlos` (a tiny CPU run of every
  phase).
- Phase 1 runs here on CPU (under an hour) as the end-to-end test.
- Phases 2-5 run on a Colab T4. After every run the notebook copies the results to
  Google Drive and pushes them to branch `colab-results` (GitHub token in Colab
  Secrets, limited to this repository, Contents read and write). A disconnect costs
  at most the run in progress: rerunning the notebook skips finished runs.
- Results are then merged into `carlos` and analysed here.

Rough times on a T4: phase 2 about 1 h, phase 3 about 3-5 h, phase 4 about 1 h,
phase 5 about 3-5 h (estimates, to be replaced by the timings of phase 1 and the
first Colab runs).

## Running a phase on Colab

`notebooks/colab_run.ipynb` (open it in Colab: File → Open notebook → GitHub →
`grigorova-lopez-ibor/options_pricing`, branch `carlos`). Set `PHASE` in the first
cell and run all; its top cell lists the one-time setup (GitHub token in Colab
Secrets as `GH_TOKEN`). Locally: `python experiments/nn_sweep.py --config
experiments/nn_configs/phase1.yaml` (`--quick` for a 2-minute smoke test).

## Order of work

1. `nnpricing` package, split and loss, with unit tests (autodiff Greeks against
   finite differences; split puts the 1,000 PDE options in the test set).
2. Sweep runner and results file; phase 1 here on CPU.
3. Colab notebook and the `colab-results` branch; a short Colab test run.
4. Phases 2-5 on Colab; report after each phase.
