"""Signed bias and MAE of trained nets on the whole test set (10,000 options),
against the PDE (data/pde_prices_100k.csv): price, Delta, Gamma, Theta, Charm.

    python experiments/nn_bias.py                       # phaseA and phase1, 5x256
    python experiments/nn_bias.py --arch d5w128 d5w192 d5w256

For each net (one per seed) and for the labels themselves:
  bias      mean(x - PDE), with a 95 % t-interval over the test options
  mae       mean |x - PDE|
  bias_rel, mae_rel   the same divided by mean |PDE|, in %
Rows "full" / "full_no_ex": every test option and every Greek, against the full PDE
(sample1000_exact plus data/pde_exact_test.csv). Rows "pde1000" are the 1,000 PDE-checked test options, with every Greek against
the full PDE (sample1000_exact). Rows "all" use every test option; rows "no_ex" leave out the options where
exercising now is optimal (there the PDE value is exact: price K - S, Delta -1,
Gamma = Theta = Charm = 0, and the labels are exact too).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nnpricing import data as D                     # noqa: E402
from nnpricing.model import Surrogate               # noqa: E402
from nnpricing.train import Prepared, predict       # noqa: E402

Q = D.PDE_TARGETS
CKPT = ROOT / "results" / "nn" / "ckpt"
EXACT_TEST = ROOT / "data" / "pde_exact_test.csv"     # experiments/pde_exact_test.py


def stats(err, true):
    n = len(err)
    b, se = err.mean(), err.std(ddof=1) / np.sqrt(n)
    scale = np.abs(true).mean()
    return {"n": n, "bias": b, "ci_lo": b - 1.96 * se, "ci_hi": b + 1.96 * se,
            "mae": np.abs(err).mean(), "bias_rel": 100 * b / scale,
            "mae_rel": 100 * np.abs(err).mean() / scale}


def load_net(path, prep):
    ck = torch.load(path, map_location="cpu", weights_only=False)
    c = ck["config"]
    m = Surrogate(c["depth"], c["width"], c["activation"], prep.x_mean, prep.x_std,
                  prep.y_mean, prep.y_std)
    m.load_state_dict(ck["state_dict"])
    return m.eval()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phases", nargs="+", default=["phaseA", "phase1"])
    ap.add_argument("--arch", nargs="+", default=["d5w256"])
    ap.add_argument("--out", default=str(ROOT / "results" / "nn" / "bias_test"))
    a = ap.parse_args()

    prep = Prepared()
    x, K, _, sub = prep.arrays("test", Q)
    true = {q: sub[f"pde_{q}"].to_numpy() for q in Q}
    pde_ex = pd.read_csv(D.PDE_PRICES, usecols=["id", "ex_region"]).set_index("id")["ex_region"]
    ex = pde_ex.loc[sub["id"]].to_numpy().astype(bool)      # PDE says: exercise now
    masks = {"all": np.ones(len(sub), bool), "no_ex": ~ex}

    rows = []
    def add(phase, arch, seed, pred):
        for mname, m in masks.items():
            for q in Q:
                rows.append({"phase": phase, "arch": arch, "seed": seed, "set": mname,
                             "greek": q, **stats(pred[q][m] - true[q][m], true[q][m])})

    # the 1,000 PDE-checked options (all in test): every Greek against the full PDE
    QA = list(D.QUANTITIES)
    s1k = sub["exact_price"].notna().to_numpy()
    true_1k = {q: sub[f"exact_{q}"].to_numpy()[s1k] for q in QA}
    rows_1k = []
    def add_1k(phase, arch, seed, pred):
        for q in QA:
            rows_1k.append({"phase": phase, "arch": arch, "seed": seed, "set": "pde1000",
                            "greek": q, **stats(pred[q][s1k] - true_1k[q], true_1k[q])})
    add_1k("labels", "-", "-", {q: sub[q].to_numpy() for q in QA})

    # every test option, every Greek: the 1,000 sample plus data/pde_exact_test.csv
    full = None
    if EXACT_TEST.exists():
        et = pd.read_csv(EXACT_TEST).set_index("id")
        full = {}
        for q in QA:
            v = sub[f"exact_{q}"].to_numpy().copy()
            miss = np.isnan(v)
            v[miss] = et.loc[sub["id"].to_numpy()[miss], f"exact_{q}"].to_numpy()
            full[q] = v
        assert not any(np.isnan(v).any() for v in full.values()), "PDE value missing"
    rows_full = []
    def add_full(phase, arch, seed, pred):
        if full is None:
            return
        for mname, m in (("full", np.ones(len(sub), bool)), ("full_no_ex", ~ex)):
            for q in QA:
                rows_full.append({"phase": phase, "arch": arch, "seed": seed, "set": mname,
                                  "greek": q, **stats(pred[q][m] - full[q][m], full[q][m])})
    add_full("labels", "-", "-", {q: sub[q].to_numpy() for q in QA})

    add("labels", "-", "-", {q: sub[q].to_numpy() for q in Q})
    for ph in a.phases:
        for arch in a.arch:
            for p in sorted(CKPT.glob(f"{ph}_{arch}_silu_L0_k1_mse*_s*.pt")):
                seed = p.stem.rsplit("_s", 1)[1]
                print(p.name, flush=True)
                pred = predict(load_net(p, prep), x, K, QA, "cpu")
                add(ph, arch, seed, pred)
                add_1k(ph, arch, seed, pred)
                add_full(ph, arch, seed, pred)

    r = pd.DataFrame(rows + rows_1k + rows_full)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    r.to_csv(out / "bias_per_seed.csv", index=False)
    # mean over seeds (the CI is the mean seed's CI; seeds share the test options)
    g = (r.groupby(["set", "phase", "arch", "greek"], sort=False)
         [["n", "bias", "ci_lo", "ci_hi", "mae", "bias_rel", "mae_rel"]].mean().reset_index())
    g.to_csv(out / "bias_summary.csv", index=False)
    print(g.to_string())


if __name__ == "__main__":
    main()
