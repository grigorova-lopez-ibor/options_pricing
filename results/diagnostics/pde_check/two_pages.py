import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
BLUE, ORANGE, INK, INK2 = "#257de0", "#f47230", "#191919", "#666666"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": INK2,
                     "axes.grid": True, "grid.color": "#ececec", "xtick.color": INK2, "ytick.color": INK2, "axes.formatter.useoffset": False})
NAME = dict(price="Price", delta="Delta", gamma="Gamma", vega="Vega", volga="Volga")
conv = pd.read_csv("conv.csv"); ex = pd.read_csv("extra.csv")
LV = {"L0 (h,k x2)": .5, "L1 production": 1, "L2 (h,k /2)": 2, "L3 (h,k /4)": 4}
OPTS = {"typical ATM": "Typical: ATM, sigma 25 %, T = 1", "ATM low vol short": "Hard: ATM, sigma 2 %, T = 2 months",
        "strong early ex": "Early exercise: ITM, sigma 20 %, r 5 %, T = 2"}
with PdfPages("pde_convergence_smoothness.pdf") as pdf:
    # page 1: convergence
    G = ["price", "delta", "gamma", "vega"]
    fig, axs = plt.subplots(3, 4, figsize=(11, 7.6))
    fig.suptitle("PDE convergence: the value settles as the grid gets finer", x=.02, ha="left", fontsize=14, fontweight="bold")
    fig.text(.02, .925, "x: grid fineness vs production (S nodes and time steps both scaled; 1/8 = 8x coarser, 4 = 4x finer). "
             "Dashed line: finest grid. Blue dot: production.", color=INK2)
    for i, (o, t) in enumerate(OPTS.items()):
        c = conv[conv.option == o].set_index("level"); e = ex[(ex.kind == "conv") & (ex.name == o)].set_index("f")
        f = np.array([1 / 8, 1 / 4] + list(LV.values()))
        for j, g in enumerate(G):
            ax = axs[i, j]; y = np.array([e.loc[1 / 8, g], e.loc[1 / 4, g]] + [c.loc[l, g] for l in LV])
            ax.plot(f, y, "-o", color=INK2, ms=4, lw=1.2); ax.plot(1, c.loc["L1 production", g], "o", color=BLUE, ms=8, zorder=5)
            ax.axhline(y[-1], color=INK, ls="--", lw=.8); ax.set_xscale("log", base=2)
            ax.set_xticks(f, ["1/8", "1/4", "1/2", "1\nprod", "2", "4"]); ax.minorticks_off()
            err = abs(y[-3] - y[-1]) / abs(y[-1]) * 100
            ax.set_xlabel(f"production off by {err:.2g} %  (1/8 grid: {abs(y[0]-y[-1])/abs(y[-1])*100:.2g} %)", fontsize=7.5, color=INK)
            if i == 0: ax.set_title(NAME[g], fontweight="bold")
            if j == 0: ax.set_ylabel(t.replace(": ", ":\n"), fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, .91)); pdf.savefig(fig); plt.close(fig)

    # page 2: smoothness
    sm = pd.read_csv("smooth.csv"); G = ["delta", "gamma", "vega", "volga"]
    CASES = {"sigma25 T1 r3 d1": ("Typical: sigma 25 %, T = 1", (0.8, 1.2)), "sigma5 T0.25 r3 d1": ("Hard: sigma 5 %, T = 3 months", (0.95, 1.1))}
    fig, axs = plt.subplots(2, 4, figsize=(11, 6.2))
    fig.suptitle("PDE smoothness: moving the spot gives a smooth curve, not spikes", x=.02, y=.99, ha="left", fontsize=14, fontweight="bold")
    fig.text(.02, .905, "Each point is a separate PDE solve at that spot (161 spots, S0/K 0.80-1.20). Blue: production grid. Orange: an 8x coarser grid.\n"
             "No spikes or wiggles in either; the orange line is almost hidden under the blue one. Grey band: immediate exercise (label = intrinsic).", color=INK2)
    for i, (c, (t, xl)) in enumerate(CASES.items()):
        p = sm[sm.case == c].sort_values("m"); q = ex[(ex.kind == "sweep") & (ex.name == c) & (ex.f == 1 / 8)].sort_values("m")
        exr = p[p.ex_region].m.max() if p.ex_region.any() else None
        for j, g in enumerate(G):
            ax = axs[i, j]
            if exr: ax.axvspan(xl[0], exr, color="#efefef", zorder=0)
            ax.plot(q.m, q[g], color=ORANGE, lw=1, label="8x coarser grid")
            ax.plot(p.m, p[g], ".-", color=BLUE, lw=1.6, ms=3, label="production grid")
            ax.set_xlim(*xl); ax.axvline(1, color=INK2, ls=":", lw=.7)
            if i == 0: ax.set_title(NAME[g], fontweight="bold")
            if j == 0: ax.set_ylabel(t.replace(": ", ":\n"), fontsize=8)
            ax.set_xlabel("S0/K")
    axs[0, 0].legend(frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, .85)); pdf.savefig(fig); plt.close(fig)
    # page 3: European PDE vs Black-Scholes
    import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
    from simgreeks.core import PutSpec
    from simgreeks.reference import bs_put
    eu = pd.read_csv("euro.csv"); G = ["price", "delta", "gamma", "vega", "volga"]
    PAR = {"sigma25 T1 r3 d1": (0.25, 0.03, 0.01, 1.0), "sigma5 T0.25 r3 d1": (0.05, 0.03, 0.01, 0.25)}
    fig, axs = plt.subplots(2, 5, figsize=(11, 6.2))
    fig.suptitle("PDE vs the exact answer: European options against Black-Scholes", x=.02, y=.99, ha="left", fontsize=14, fontweight="bold")
    fig.text(.02, .905, "Same PDE code and production settings, with early exercise switched off, so the exact answer is known (Black-Scholes formula).\n"
             "Line: Black-Scholes. Dots: PDE (41 spots). Below each panel: largest gap, as % of the curve's peak.", color=INK2)
    for i, (c, (t, xl)) in enumerate(CASES.items()):
        d = eu[eu.case == c].sort_values("m"); s, r, dd, T = PAR[c]; xs = np.linspace(.8, 1.2, 801)
        for j, g in enumerate(G):
            ax = axs[i, j]; bs = [bs_put(PutSpec(S0=100 * x, K=100, sigma=s, r=r, d=dd, T=T))[g] for x in xs]
            ax.plot(xs, bs, color=INK, lw=1.3, label="Black-Scholes")
            ax.plot(d.m, d[g + "_pde"], "o", color=BLUE, ms=4, mec="white", mew=.5, label="PDE")
            gap = 100 * np.max(np.abs(d[g + "_pde"] - d[g + "_bs"])) / np.max(np.abs(d[g + "_bs"]))
            ax.set_xlim(*xl); ax.set_xlabel(f"S0/K   (largest gap {gap:.1g} %)", fontsize=7.5, color=INK)
            if i == 0: ax.set_title(NAME[g], fontweight="bold")
            if j == 0: ax.set_ylabel(t.replace(": ", ":\n"), fontsize=8)
    axs[0, 0].legend(frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, .85)); pdf.savefig(fig); plt.close(fig)
print("ok")
