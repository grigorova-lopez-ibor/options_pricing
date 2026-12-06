# labels_100k.csv

100,000 Bermudan puts with their labels (price and 12 Greeks), made with
`experiments/generate_labels.py --n 100000 --ntasks 2` (seed 1, S0 = 100, 252 exercise
dates a year, 600,000 main + 100,000 pilot paths, in-sample exercise rule, paper's width
selector, no PDE reference values). Run on 2 Google Cloud n2-standard-32 Spot VMs,
Dec 2-6 2026: about 4,450 CPU hours (mean 160 s a label with 32 labels on 16 physical
cores), 0 preemptions. That run split the options by id % 2, so one VM had r in 2.5-5 %
and the other 0-2.5 %; the merged file is the same as with any split (fixed after the run).

Checks on the merged file:

* every id 0..99,999 once; the inputs equal `sample_options(100000, 100, 1)` exactly
* no missing or non-finite values; 3,405 options in the immediate-exercise region
* no price below the intrinsic value (one deep out-of-the-money price is -7e-6)
* 174 labels (0.17 %) have a sign that the true Greek cannot have (Delta outside
  [-1, 0] 12, Gamma < 0 112, Vega < 0 83, Rho > 0 7, Phi < 0 7). Nearly all are deep
  in the money (median S0/K 0.85), at low volatility (median 5 %) with the price close
  to intrinsic, where the true Greeks are close to 0 and the label's noise can change
  their sign; they are kept as they are.
