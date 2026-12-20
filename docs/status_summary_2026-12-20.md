# Status summary (20 Dec 2026)

## 1. PDE ground truth check

Can the Crank-Nicolson Bermudan PDE (`simgreeks/reference.py`) serve as ground truth?
Details: `results/diagnostics/pde_check/`.

- **Convergence:** grids from 8x coarser to 4x finer; production is within 0.007 % of
  the finest for price, Delta, Gamma, Vega (8x coarser within 0.4 %).
- **Smoothness:** Delta, Gamma, Vega, Volga against S/K (161 solves): smooth, no spikes.
- **Exactness:** early exercise off, the same code matches Black-Scholes to 0.003 % of
  each curve's peak.
- **Hard cases:** 16 corner / worst-label options, all 12 Greeks within 0.05 % of a 4x
  finer grid.
- **Independent methods:** paper's 33 binomial benchmarks within 1 in the 4th decimal;
  independent daily-date binomial tree under ~0.01 % (price to Vanna, Rho, Phi).
- **Caveats:** Volga moves 0.1-0.5 in absolute terms with the grid (median |Volga| ~9);
  dDelta/dr and dDelta/dd up to ~10 % (Rho ~2 %) deep in the money at low vol with r < d,
  from the bump size.
- **Verdict:** ground truth for price through Vanna; care for the r/d cross-Greeks in
  that corner.

## 2. Where the labels behave badly

100k labels (`data/labels_100k.md`) and a PDE check on 1,000 random labels
(`results/diagnostics/labels_100k_check/report.md`).

| Greek | Typical error of one label |
|---|---|
| Price | 0.03 % |
| Delta, Theta | 0.1-0.2 % |
| Vega, Rho, Phi | ~0.5 % |
| Gamma | ~1 % |
| Volga, Vanna | 4-5 % |

- **Heavy tails:** about 22-45 % of the error is in rare large misses; mean errors read
  higher than typical ones.
- **Where:** low volatility (sigma ~2-11 %), in or near the money (S/K 0.8-1.0), mostly
  longer maturities. Worst: dDelta/dr and dDelta/dd (up to ~70 %), then Vega and Gamma
  (up to 40-90 %).
- **Wrong signs:** 174 labels (0.17 %), nearly all deep in the money (median S/K 0.85) at
  low vol (median 5 %), price close to intrinsic, true Greeks near 0: noise flips the sign.
- **Small systematic biases:** price ~0.02 %; Rho ~+0.5 % and Phi ~-0.4 % everywhere;
  dDelta/dr and dDelta/dd 5-8 % deep in the money.
- **Exercise decision:** label and PDE agree on 999 of 1,000 options.

## 3. Neural networks so far

**Setup:** inputs S/K, sigma, T, r, d; output price/K; Greeks by autodiff; 80/10/10 split
with the 1,000 PDE options in test; Colab T4, results on `colab-results`, merged into
`carlos`. Plan: `docs/nn_plan.md`.

**Phase 1** (price-only loss, 15 architectures x 3 seeds, 3.6 GPU hours;
`results/nn/phase1_report.md`). Mean error against the PDE (%):

| | price | delta | gamma | vega | theta | rho | phi |
|---|---|---|---|---|---|---|---|
| best net (5 x 256) | **0.032** | **0.23** | **3.6** | **0.40** | 0.27 | 1.31 | 1.32 |
| labels | 0.052 | 0.32 | 4.6 | 1.19 | **0.14** | **1.12** | **0.96** |

- Depth helps everything; width 256 helps price, Theta, Rho (11-20 %), not Delta or Gamma.
- The networks beat their labels on price, Delta, Gamma, Vega: the smooth fit averages
  out the Monte Carlo noise (gain is in the labels' outliers).
- Worse than labels on Theta, Rho, Phi: prices alone do not pin those slopes.
- ~3 % of options slightly break a no-arbitrage bound (price up to 0.05 below intrinsic,
  Gamma or Vega below 0): low vol, in the money, at or next to the exercise boundary.
- Training fix: the first schedule cut the learning rate too early; a slower decay gave
  about 3x lower loss for the same network.

**GELU check** (9 runs paired with their SiLU twins): GELU 5-11 % worse on every
quantity, loses most pairs. SiLU kept.

**Next:** phase 2, Greeks in the loss (Delta, Vega, Theta, Rho, Phi), depth 4-5 x widths
96, 128, 256 x 3 seeds (18 runs), to fix Theta, Rho, Phi.
