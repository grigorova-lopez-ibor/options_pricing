"""PDE price (and the grid's own Delta, Gamma, Theta, Charm) of every option of
data/labels_100k.csv: the noise-free training target of the price-only networks
(docs/nn_plan.md, phase A). Same recipe as generate_labels.exact without the
parameter bumps: Bermudan Crank-Nicolson PDE at the label's exercise dates, refined
grid where sigma sqrt(T) < 0.1, closed form where early exercise is never optimal,
exercise value in the immediate-exercise region.

    python experiments/pde_prices.py --workers 4      # resumable, writes data/pde_prices_100k.csv
"""
import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(v, "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from generate_labels import spec_of  # noqa: E402
from simgreeks.reference import bs_option, grid_for, put_fd  # noqa: E402

LABELS = ROOT / "data" / "labels_100k.csv"
OUT = ROOT / "data" / "pde_prices_100k.csv"
Q = ("price", "delta", "gamma", "theta", "charm")


def one(row) -> dict:
    spec = spec_of(row)
    if spec.no_early_exercise:
        f = dict(bs_option(spec), ex_region=False)
    else:
        sd = spec.sigma * np.sqrt(spec.T)
        grid = (replace(grid_for(spec), n_x=8001,
                        half_width=abs(np.log(spec.S0 / spec.K)) + 12 * sd + 0.02)
                if sd < 0.1 else None)
        f = put_fd(spec, "bermudan", grid)
    out = {q: float(f[q]) for q in Q}
    if f.get("ex_region", False):               # exercise at t_0, as the labels do
        out = {q: 0.0 for q in Q}
        out["price"], out["delta"] = spec.K - spec.S0, -1.0
    return {"id": int(row["id"]), **{f"pde_{q}": v for q, v in out.items()},
            "ex_region": bool(f.get("ex_region", False))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out)
    part = out.with_suffix(".partial.csv")
    df = pd.read_csv(LABELS)
    if a.limit:
        df = df.head(a.limit)
    done = pd.read_csv(part) if part.exists() else pd.DataFrame(columns=["id"])
    todo = df[~df["id"].isin(done["id"])].to_dict("records")
    print(f"{len(df)} options, {len(done)} done, {len(todo)} to do", flush=True)
    rows = done.to_dict("records")
    with ProcessPoolExecutor(a.workers) as ex:
        for k, r in enumerate(ex.map(one, todo, chunksize=50), 1):
            rows.append(r)
            if k % 2000 == 0 or k == len(todo):
                pd.DataFrame(rows).to_csv(part, index=False, float_format="%.10g")
                print(f"  {len(rows)} of {len(df)}", flush=True)
    res = pd.DataFrame(rows).sort_values("id")
    assert res["id"].tolist() == df["id"].tolist(), "missing or duplicate ids"
    res.to_csv(out, index=False, float_format="%.10g")
    part.unlink(missing_ok=True)
    print("written", out, len(res))


if __name__ == "__main__":
    main()
