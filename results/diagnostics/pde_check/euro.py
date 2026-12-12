import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np, pandas as pd
from multiprocessing import Pool
from simgreeks.core import PutSpec
from simgreeks.reference import put_fd_greeks, bs_put
from pde_check import prod_setup
G = ["price", "delta", "gamma", "vega", "volga"]
CASES = {"sigma25 T1 r3 d1": (0.25, 0.03, 0.01, 1.0), "sigma5 T0.25 r3 d1": (0.05, 0.03, 0.01, 0.25)}
def job(a):
    c, m = a; s, r, d, T = CASES[c]
    sp = PutSpec(S0=100.0 * m, K=100.0, sigma=s, r=r, d=d, T=T, steps_per_year=252); g, b = prod_setup(sp)
    f = put_fd_greeks(sp, "european", g, b, vera=False); e = bs_put(sp)
    return dict(case=c, m=m, **{q + "_pde": float(f[q]) for q in G}, **{q + "_bs": float(e[q]) for q in G})
if __name__ == "__main__":
    jobs = [(c, m) for c in CASES for m in np.round(np.linspace(0.8, 1.2, 41), 4)]
    with Pool(4) as p: pd.DataFrame(p.map(job, jobs)).to_csv("euro.csv", index=False)
    print("done")
