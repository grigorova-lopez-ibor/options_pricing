# Phase 1: price-only loss (L0), 15 architectures x 3 seeds

45 runs on a Colab T4, 3.6 GPU hours (4-5 min a run). SiLU, Adam, batch 4,096,
learning rate halved after 100 epochs without improvement, early stopping after 300
epochs without a 0.1 % gain, cap 6,000 epochs (see `docs/nn_plan.md`). Data in
`runs.csv`, training curves in `history/`, weights in `ckpt/`.

Errors are mean absolute error / mean |true value| (%) against the PDE on the 1,000
test options with PDE values, averaged over the 3 seeds. "Labels" is the training
labels' own error against the PDE on the same options (`label_reference.csv`).

## All architectures (sorted by validation loss)

| depth x width | price | delta | gamma | vega | theta | rho | phi | sd price (seeds) |
|---|---|---|---|---|---|---|---|---|
| 5 x 256 | **0.032** | 0.229 | 3.65 | 0.403 | **0.267** | **1.31** | **1.32** | 0.0005 |
| 4 x 256 | **0.032** | 0.255 | 4.04 | **0.395** | 0.320 | 1.32 | 1.37 | 0.0010 |
| 5 x 192 | 0.034 | 0.247 | 3.89 | 0.422 | 0.304 | 1.45 | 1.46 | 0.0023 |
| 5 x 128 | 0.034 | 0.228 | 3.41 | 0.394 | 0.331 | 1.43 | 1.45 | 0.0003 |
| 5 x 96 | 0.034 | **0.222** | **3.23** | 0.400 | 0.353 | 1.39 | 1.42 | 0.0008 |
| 4 x 192 | 0.034 | 0.247 | 3.59 | 0.457 | 0.324 | 1.42 | 1.49 | 0.0033 |
| 4 x 128 | 0.038 | 0.258 | 3.49 | 0.447 | 0.387 | 1.74 | 1.79 | 0.0011 |
| 3 x 256 | 0.038 | 0.322 | 5.54 | 0.566 | 0.364 | 1.51 | 1.58 | 0.0022 |
| 4 x 96 | 0.039 | 0.293 | 4.16 | 0.544 | 0.381 | 1.70 | 1.71 | 0.0032 |
| 3 x 192 | 0.041 | 0.302 | 4.97 | 0.562 | 0.424 | 1.64 | 1.68 | 0.0011 |
| 5 x 64 | 0.040 | 0.256 | 3.39 | 0.499 | 0.420 | 1.91 | 1.92 | 0.0022 |
| 4 x 64 | 0.041 | 0.277 | 3.68 | 0.560 | 0.441 | 1.86 | 1.91 | 0.0010 |
| 3 x 128 | 0.044 | 0.330 | 5.10 | 0.626 | 0.470 | 1.79 | 1.82 | 0.0006 |
| 3 x 96 | 0.044 | 0.357 | 5.28 | 0.588 | 0.451 | 1.83 | 1.91 | 0.0011 |
| 3 x 64 | 0.048 | 0.373 | 5.01 | 0.702 | 0.549 | 2.00 | 2.09 | 0.0031 |
| **labels** | 0.052 | 0.318 | 4.56 | 1.188 | **0.144** | **1.12** | **0.96** | |

Validation loss ranks the models as the PDE does (correlation 0.97 between validation
loss and PDE price error), so choosing on validation is safe.

## Findings

1. **Depth helps everything.** Mean over widths, price 0.043 / 0.037 / 0.035 % and
   Gamma 5.2 / 3.8 / 3.5 % at 3 / 4 / 5 layers.
2. **Width helps price, Theta, Rho and Phi, not Delta or Gamma.** Paired with the
   same depth and seed (9 pairs), 256 vs 128: price -11 % (better in 9/9), Theta
   -20 % (9/9), Rho -16 % (8/9), Delta -1 % (5/9), Gamma +11 % (worse in 8/9). 192
   is in between (price -6 %, 8/9). 64 is worse than 128 in 9/9.
3. **The network beats its labels on price, Delta, Gamma and Vega** (depth 4-5), with
   a price-only loss: it averages the labels' Monte Carlo noise. On a typical option
   the price is as close to the PDE as the label (median 0.027 vs 0.023 %); the gain is
   in the labels' outliers (95th percentile 0.08 vs 0.20 %). Vega: 0.13 vs 0.39 %
   median.
4. **Theta, Rho and Phi are worse than the labels.** The price is not sensitive enough
   to T, r and d for a price-only fit to pin these slopes; phase 2 puts them in the loss.
5. **No-arbitrage bounds.** About 3 % of test options break one slightly (5 x 256,
   seed 0): price below intrinsic (median shortfall 0.005, max 0.046 on K ~ 100), Delta
   above 0 or below -1, Gamma or Vega below 0. They sit at low volatility (median
   sigma 4-5 %) in the money (median S/K 0.86-0.93): half inside the exercise region,
   where the true price is exactly intrinsic, the rest next to the boundary, where the
   true Gamma jumps. The labels break these bounds in 0.1 % of cases or fewer.
6. **Training length.** 14 of 45 runs hit the 6,000 cap (mostly 64-96 wide). Runs
   reach within 1 % of their final validation loss (0.5 % in error) after 83 % of
   their epochs on average; the last 17 % of the time buys less than that.

## For phases 2 and 3

- Keep width 256 (best on price, Theta, Rho, Phi: the targets of phase 2).
- Depth 3 is worst on every quantity; the strongest cut if runs must be saved.
- 192 adds little between 128 and 256; 96 is as good as 128 at depth 5 and best on
  Gamma.
- Bounds near the exercise boundary: a structural fix would be price = intrinsic +
  softplus(network) (price never below intrinsic), not part of the plan yet.

## GELU check (`phase1_gelu`, 9 runs)

GELU instead of SiLU on 5 x 256, 5 x 96 and 4 x 256, price-only loss, seeds 0-2, same
settings; each run paired with its SiLU twin (same architecture and seed).

| | price | delta | gamma | vega | theta | rho | phi | val loss |
|---|---|---|---|---|---|---|---|---|
| GELU vs SiLU (mean of pairs) | +5 % | +9 % | +10 % | +10 % | +4 % | +9 % | +11 % | +3 % |
| GELU better in | 1/9 | 2/9 | 2/9 | 4/9 | 4/9 | 2/9 | 1/9 | 3/9 |

GELU is slightly but consistently worse, most on Delta, Gamma, Rho and Phi (5 x 96:
Gamma +17 %, Rho +21 %). It stops a little earlier (about 10 % less time); the
no-arbitrage violations are the same (about 3 %). **Decision: SiLU for the later
phases.**
