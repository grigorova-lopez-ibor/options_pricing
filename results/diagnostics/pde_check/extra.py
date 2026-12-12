import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np, pandas as pd
from multiprocessing import Pool
from simgreeks.core import PutSpec
from pde_check import run, spec
OPTS = {"typical ATM": (1.00, 0.25, 0.03, 0.01, 1.0), "ATM low vol short": (1.00, 0.02, 0.03, 0.01, 1 / 6),
        "strong early ex": (0.90, 0.20, 0.05, 0.00, 2.0)}
CASES = {"sigma25 T1 r3 d1": (0.25, 0.03, 0.01, 1.0), "sigma5 T0.25 r3 d1": (0.05, 0.03, 0.01, 0.25)}
if __name__ == "__main__":
    jobs = [(("conv", o, f), spec(*p), f, f, 1, 1) for o, p in OPTS.items() for f in (1 / 8, 1 / 4)]
    ms = np.round(np.linspace(0.80, 1.20, 161), 4)
    jobs += [(("sweep", c, f, m), PutSpec(S0=100.0 * m, K=100.0, sigma=s, r=r, d=d, T=T, steps_per_year=252), f, f, 1, 1)
             for c, (s, r, d, T) in CASES.items() for f in (1 / 8, 1 / 4) for m in ms]
    with Pool(4) as pool: res = pool.map(run, jobs, chunksize=4)
    pd.DataFrame([dict(kind=k[0], name=k[1], f=k[2], m=k[3] if len(k) > 3 else np.nan, **o) for k, o in res]).to_csv("extra.csv", index=False)
    print("done")
