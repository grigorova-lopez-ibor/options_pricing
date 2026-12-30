"""Full Bermudan-PDE Greeks (generate_labels.exact, the recipe of
results/diagnostics/labels_100k_check/sample1000_exact.csv) for every test option of
the neural-network split that is not in that sample, so that every Greek of the nets
can be scored on the whole test set (experiments/nn_bias.py).

    python experiments/pde_exact_test.py --workers 4   # resumable, writes data/pde_exact_test.csv
"""
import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(v, "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

import pandas as pd  # noqa: E402

from generate_labels import exact, spec_of  # noqa: E402
from nnpricing import data as D  # noqa: E402

OUT = ROOT / "data" / "pde_exact_test.csv"


def one(row) -> dict:
    return {"id": int(row["id"]), **{k: float(v) for k, v in exact(spec_of(row)).items()}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    out = Path(a.out)
    part = out.with_suffix(".partial.csv")
    df = D.load()
    test = df.iloc[D.split(df)["test"]]
    test = test[test["exact_price"].isna()]          # the 1,000-option sample is done
    done = pd.read_csv(part) if part.exists() else pd.DataFrame(columns=["id"])
    todo = test[~test["id"].isin(done["id"])].to_dict("records")
    print(f"{len(test)} options, {len(done)} done, {len(todo)} to do", flush=True)
    rows = done.to_dict("records")
    with ProcessPoolExecutor(a.workers) as ex:
        for k, r in enumerate(ex.map(one, todo, chunksize=10), 1):
            rows.append(r)
            if k % 250 == 0 or k == len(todo):
                pd.DataFrame(rows).to_csv(part, index=False, float_format="%.10g")
                print(f"  {len(rows)} of {len(test)}", flush=True)
    res = pd.DataFrame(rows).sort_values("id")
    assert sorted(res["id"]) == sorted(test["id"]), "missing or duplicate ids"
    res.to_csv(out, index=False, float_format="%.10g")
    part.unlink(missing_ok=True)
    print("written", out, len(res))


if __name__ == "__main__":
    main()
