"""PDE (Crank-Nicolson) ground-truth check: grid/time-step/bump convergence and smoothness in S0.
Uses the production reference settings of experiments/generate_labels.exact, scaled."""
import sys, time, json
from dataclasses import replace
from multiprocessing import Pool
import numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3])); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3] / "experiments"))
from simgreeks.core import PutSpec
from simgreeks.reference import put_fd_greeks, grid_for, _half_width

G = ["price", "delta", "gamma", "theta", "charm", "vega", "volga", "vanna", "rho", "phi", "delta_r", "delta_d"]

def prod_setup(spec):
    """grid and bumps exactly as generate_labels.exact"""
    sd = spec.sigma * np.sqrt(spec.T)
    g = grid_for(spec)
    if sd < 0.1:
        g = replace(g, n_x=8001, half_width=abs(np.log(spec.S0 / spec.K)) + 12 * sd + 0.02)
    else:
        g = replace(g, half_width=_half_width(spec, g))
    b = {"sigma": min(0.005, spec.sigma / 10), "r": min(0.002, spec.r / 2) if spec.r > 0 else 0.002, "d": 0.002}
    return g, b

def run(job):
    key, spec, fx, fk, fb, fw = job
    g, b = prod_setup(spec)
    n = int((g.n_x - 1) * fx * fw) + 1
    g = replace(g, n_x=n | 1, steps_per_dt=max(1, int(round(g.steps_per_dt * fk))), half_width=g.half_width * fw)
    b = {k: v * fb for k, v in b.items()}
    t = time.time()
    f = put_fd_greeks(spec, "bermudan", g, b, vera=False)
    out = {q: float(f[q]) for q in G}
    out.update(ex_region=bool(f["ex_region"]), secs=time.time() - t, n_x=g.n_x, steps=g.steps_per_dt)
    return key, out

def spec(m, s, r, d, T, K=None):
    K = K if K is not None else round(100 / m, 2)
    return PutSpec(S0=100.0, K=K, sigma=s, r=r, d=d, T=T, steps_per_year=252)

if __name__ == "__main__":
    part = sys.argv[1]
    if part == "conv":
        opts = {  # name: (S0/K, sigma, r, d, T)
            "typical ATM": (1.00, 0.25, 0.03, 0.01, 1.0),
            "OTM": (1.20, 0.10, 0.03, 0.01, 0.5),
            "high vol long": (1.00, 0.60, 0.03, 0.01, 2.0),
            "strong early ex": (0.90, 0.20, 0.05, 0.00, 2.0),
            "r small": (1.00, 0.15, 0.0025, 0.03, 1.0),
            "ATM low vol long": (1.00, 0.03, 0.03, 0.01, 2.0),
            "ATM low vol short": (1.00, 0.02, 0.03, 0.01, 1 / 6),
            "ATM vol5 3m": (1.00, 0.05, 0.03, 0.01, 0.25),
            "deep ITM low vol": (0.85, 0.05, 0.05, 0.00, 1.0),
            "ITM low vol r<d": (0.85, 0.08, 0.01, 0.04, 1.0),
            # worst label-vs-PDE options of the 1,000-label check
            "id85752": (0.8242, 0.0596, 0.035, 0.0425, 0.965),
            "id79808": (0.8526, 0.0166, 0.0325, 0.04, 1.845),
            "id78184": (0.8413, 0.5111, 0.0475, 0.0225, 1.39),
            "id32518": (1.0072, 0.0976, 0.0425, 0.0425, 1.674),
            "id89126": (1.0193, 0.2288, 0.035, 0.01, 1.561),
            "id30648": (0.8157, 0.3051, 0.0375, 0.0475, 1.471),
        }
        levels = {"L0 (h,k x2)": (0.5, 0.5, 1, 1), "L1 production": (1, 1, 1, 1),
                  "L2 (h,k /2)": (2, 2, 1, 1), "L3 (h,k /4)": (4, 4, 1, 1),
                  "x only /4": (4, 1, 1, 1), "t only /4": (1, 4, 1, 1),
                  "wider x1.5": (1, 1, 1, 1.5),
                  "bump x2": (1, 1, 2, 1), "bump /2": (1, 1, 0.5, 1),
                  "L2 bump /2": (2, 2, 0.5, 1), "L3 bump /4": (4, 4, 0.25, 1)}
        jobs = [((o, l), spec(*p), *f) for o, p in opts.items() for l, f in levels.items()]
        jobs.sort(key=lambda j: -j[2] * j[3] * j[4] * (1 if j[1].sigma * np.sqrt(j[1].T) >= .1 else 4))
        rows = []
        with Pool(4) as pool:
            for i, (k, out) in enumerate(pool.imap_unordered(run, jobs)):
                rows.append(dict(option=k[0], level=k[1], **out)); print(i, k, round(out["secs"], 1), flush=True)
        df = pd.DataFrame(rows)
        meta = pd.DataFrame([dict(option=o, moneyness=p[0], sigma=p[1], r=p[2], d=p[3], T=p[4]) for o, p in opts.items()])
        df.merge(meta, on="option").to_csv("conv.csv", index=False)
    else:
        cases = {"sigma25 T1 r3 d1": (0.25, 0.03, 0.01, 1.0), "sigma3 T2 r3 d1": (0.03, 0.03, 0.01, 2.0),
                 "sigma5 T0.25 r3 d1": (0.05, 0.03, 0.01, 0.25), "sigma10 T0.5 r5 d0": (0.10, 0.05, 0.0, 0.5)}
        ms = np.round(np.linspace(0.80, 1.20, 161), 4)
        # K fixed at 100, S0 varies (spec S0 field). put_fd is homogeneous so this is the same as the label's K = 100/m.
        jobs = [((c, m), PutSpec(S0=100.0 * m, K=100.0, sigma=s, r=r, d=d, T=T, steps_per_year=252), 1, 1, 1, 1)
                for c, (s, r, d, T) in cases.items() for m in ms]
        rows = []
        with Pool(4) as pool:
            for i, (k, out) in enumerate(pool.imap_unordered(run, jobs, chunksize=2)):
                rows.append(dict(case=k[0], m=k[1], **out))
                if i % 40 == 0: print(i, k, flush=True)
        pd.DataFrame(rows).sort_values(["case", "m"]).to_csv("smooth.csv", index=False)
