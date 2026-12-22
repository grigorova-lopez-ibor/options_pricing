"""Labels, the fixed train / validation / test split and label noise.

Inputs are the five Black-Scholes-Merton inputs of a put (S0 = 100 fixed, so
S/K carries both S and K); the network's output is price / K.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "data" / "labels_100k.csv"
PDE_SAMPLE = ROOT / "results" / "diagnostics" / "labels_100k_check" / "sample1000_exact.csv"
# PDE price and the grid's own Greeks of every option (experiments/pde_prices.py): the
# noise-free target of RunConfig(target="pde")
PDE_PRICES = ROOT / "data" / "pde_prices_100k.csv"
PDE_TARGETS = ("price", "delta", "gamma", "theta", "charm")

INPUTS = ("moneyness", "sigma", "T", "r", "d")
# every quantity the network is scored on, in label conventions
QUANTITIES = ("price", "delta", "gamma", "theta", "vega", "rho", "phi",
              "volga", "vanna", "charm", "delta_r", "delta_d")
FIRST_ORDER = ("price", "delta", "vega", "theta", "rho", "phi")
LOSS_SETS = {
    "L0": ("price",),
    "L1": FIRST_ORDER,
    "L2": FIRST_ORDER + ("gamma",),
}
SPLIT_SEED = 12345


def load(labels=LABELS, pde_sample=PDE_SAMPLE, pde_prices=PDE_PRICES):
    """The 100k labels with the PDE values (exact_*) joined on; NaN where there is none.
    The PDE prices of every option (pde_*) are joined on too when the file exists."""
    df = pd.read_csv(labels)
    pde = pd.read_csv(pde_sample)
    exact = ["id"] + [f"exact_{q}" for q in QUANTITIES]
    df = df.merge(pde[exact], on="id", how="left", validate="one_to_one")
    if pde_prices is not None and Path(pde_prices).exists():
        pp = pd.read_csv(pde_prices)
        cols = ["id"] + [f"pde_{q}" for q in PDE_TARGETS]
        df = df.merge(pp[cols], on="id", how="left", validate="one_to_one")
    return df.reset_index(drop=True)


def target_columns(names, target="labels"):
    """Columns of the training targets: the labels themselves, or the PDE values
    (target="pde", only for the quantities in PDE_TARGETS)."""
    if target == "labels":
        return list(names)
    if target == "pde":
        bad = [q for q in names if q not in PDE_TARGETS]
        if bad:
            raise ValueError(f"no PDE training target for {bad}")
        return [f"pde_{q}" for q in names]
    raise ValueError(f"unknown target {target!r}")


def split(df, n_val=10_000, n_test=10_000, seed=SPLIT_SEED):
    """Row positions of train / val / test. Every option with PDE values goes to test."""
    has_pde = df["exact_price"].notna().to_numpy()
    pde_rows = np.flatnonzero(has_pde)
    if len(pde_rows) > n_test:
        raise ValueError("more PDE options than test rows")
    rest = np.random.default_rng(seed).permutation(np.flatnonzero(~has_pde))
    n_fill = n_test - len(pde_rows)
    test = np.sort(np.concatenate([pde_rows, rest[:n_fill]]))
    val = np.sort(rest[n_fill:n_fill + n_val])
    train = np.sort(rest[n_fill + n_val:])
    return {"train": train, "val": val, "test": test}


def label_noise_scale(df):
    """Typical error of one label for each quantity, in its own units: robust standard
    deviation (1.4826 x median absolute deviation) of label - PDE on the PDE sample."""
    sub = df[df["exact_price"].notna()]
    out = {}
    for q in QUANTITIES:
        e = (sub[q] - sub[f"exact_{q}"]).to_numpy()
        out[q] = 1.4826 * float(np.median(np.abs(e - np.median(e))))
    return out


def add_noise(values, names, sigma0, k, rng):
    """Labels whose total noise is k times sigma0: Gaussian with standard deviation
    sigma0 * sqrt(k^2 - 1) added to each column (k = 1 returns the labels unchanged)."""
    values = np.array(values, dtype=np.float64, copy=True)
    if k <= 1:
        return values
    extra = np.sqrt(k * k - 1.0)
    for j, q in enumerate(names):
        values[:, j] += rng.normal(0.0, sigma0[q] * extra, size=len(values))
    return values


def robust_scale(values):
    """Interquartile range of each column (the loss scale of each quantity)."""
    q75, q25 = np.percentile(values, [75, 25], axis=0)
    return np.maximum(q75 - q25, 1e-12)
