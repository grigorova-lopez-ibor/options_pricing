# PDE check: can the Crank-Nicolson reference serve as ground truth?

`pde_convergence_smoothness.pdf` (3 pages) checks the reference used for the labels'
`exact_*` values (`experiments/generate_labels.exact`: Bermudan Crank-Nicolson,
`simgreeks/reference.py`, production grid and bumps).

1. **Convergence.** Three options (typical ATM; ATM sigma 2 %, T = 2 months; ITM with
   strong early exercise) on grids from 8x coarser to 4x finer than production (S nodes
   and time steps scaled together). The values settle; production is within 0.007 % of
   the finest grid for price, Delta, Gamma and Vega (the 8x coarser grid within 0.4 %).
2. **Smoothness.** Delta, Gamma, Vega and Volga against S0/K (161 separate solves) for
   sigma 25 %, T = 1 and sigma 5 %, T = 3 months: smooth curves, no spikes; an 8x coarser
   grid gives practically the same curves.
3. **Exactness.** With early exercise off, the same code against the Black-Scholes formula:
   largest gap 0.003 % of each curve's peak (price, Delta, Gamma, Vega, Volga).

Further results from the same study (not plotted here):

- 16 options (hard corners and the worst label-vs-PDE cases), all 12 Greeks: production
  within 0.05 % of a 4x finer grid for price, Delta, Gamma, Theta, Charm, Vega, Vanna;
  errors fall at Crank-Nicolson's second-order rate (`conv.csv`).
- Paper's binomial benchmarks (33 options, price/Delta/Gamma): all within 1 in the 4th decimal.
- An independent binomial tree (daily Bermudan dates, BBS + Richardson): under ~0.01 %
  for price to Vanna, Rho and Phi.
- Caveats: Volga moves by ~0.1-0.5 in absolute terms with the grid and the sigma bump
  (median |Volga| ~ 9), so compare Volga in absolute terms; dDelta/dr and dDelta/dd (and
  Rho by ~2 %) depend on the r/d bump (0.002) deep in the money at low vol with r < d,
  up to ~10 %; a smaller bump fixes it.

Reproduce (from this folder): `python pde_check.py conv`, `python pde_check.py smooth`,
`python extra.py`, `python euro.py`, then `python two_pages.py`.
