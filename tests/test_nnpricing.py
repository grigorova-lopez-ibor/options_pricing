import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments"))

from nnpricing import data as D  # noqa: E402
from nnpricing.model import Surrogate, quantities  # noqa: E402


def _price(model, S, K, sigma, T, r, d):
    x = torch.tensor([[S / K, sigma, T, r, d]], dtype=torch.float64)
    return float(K * model(x))


def test_autodiff_greeks_match_finite_differences():
    torch.manual_seed(0)
    m = Surrogate(3, 32, "silu", np.zeros(5), np.ones(5), 0.1, 0.05).double()
    S, K, sig, T, r, d = 100.0, 95.0, 0.3, 0.8, 0.02, 0.01
    x = torch.tensor([[S / K, sig, T, r, d]], dtype=torch.float64)
    q = quantities(m, x, torch.tensor([K], dtype=torch.float64), D.QUANTITIES, create_graph=False)
    q = {k: float(v) for k, v in q.items()}
    P = lambda **kw: _price(m, **{**dict(S=S, K=K, sigma=sig, T=T, r=r, d=d), **kw})  # noqa: E731
    h = 1e-4

    def d1(name, base):
        return (P(**{name: base + h}) - P(**{name: base - h})) / (2 * h)

    def delta_at(**kw):
        return (P(S=S + h, **kw) - P(S=S - h, **kw)) / (2 * h)

    def cross(name, base):
        return (delta_at(**{name: base + h}) - delta_at(**{name: base - h})) / (2 * h)

    fd = {
        "price": P(),
        "delta": d1("S", S),
        "gamma": (P(S=S + h) - 2 * P() + P(S=S - h)) / h ** 2,
        "vega": d1("sigma", sig),
        "theta": -d1("T", T),
        "rho": d1("r", r),
        "phi": d1("d", d),
        "volga": (P(sigma=sig + h) - 2 * P() + P(sigma=sig - h)) / h ** 2,
        "vanna": cross("sigma", sig),
        "charm": -cross("T", T),
        "delta_r": cross("r", r),
        "delta_d": cross("d", d),
    }
    for k, v in fd.items():
        assert q[k] == pytest.approx(v, rel=1e-4, abs=1e-7), k


@pytest.fixture(scope="module")
def df():
    return D.load()


def test_split_puts_pde_options_in_test(df):
    sp = D.split(df)
    assert [len(sp[k]) for k in ("train", "val", "test")] == [80_000, 10_000, 10_000]
    allrows = np.concatenate(list(sp.values()))
    assert len(np.unique(allrows)) == len(df)
    pde = np.flatnonzero(df["exact_price"].notna())
    assert len(pde) == 1000 and np.isin(pde, sp["test"]).all()
    assert (D.split(df)["val"] == sp["val"]).all()       # fixed


def test_added_noise_has_the_requested_size():
    rng = np.random.default_rng(0)
    y = np.zeros((200_000, 1))
    noisy = D.add_noise(y, ["gamma"], {"gamma": 0.5}, 5, rng)
    assert noisy.std() == pytest.approx(0.5 * np.sqrt(24), rel=0.01)
    assert (D.add_noise(y, ["gamma"], {"gamma": 0.5}, 1, rng) == 0).all()


def test_phase_run_counts():
    import nn_sweep as S
    counts = [len(S.expand(S.load_config(S.CONFIGS / f"phase{i}.yaml"), pd.DataFrame()))
              for i in (1, 2, 3)]
    assert counts == [45, 45, 45]
    fake = pd.DataFrame([{"phase": "phase3", "depth": dp, "width": w, "val_loss": dp * w + s}
                         for dp in (3, 4, 5) for w in (64, 96, 128, 192, 256) for s in range(3)])
    p4 = S.expand(S.load_config(S.CONFIGS / "phase4.yaml"), fake)
    p5 = S.expand(S.load_config(S.CONFIGS / "phase5.yaml"), fake)
    assert len(p4) == 18 and len(p5) == 72
    assert {(r.depth, r.width) for r in p5} == {(3, 64)}
    assert len({r.run_id for r in p5}) == 72
    with pytest.raises(SystemExit):
        S.expand(S.load_config(S.CONFIGS / "phase4.yaml"), fake.iloc[:10])


def test_pde_target_columns_and_phase_a():
    import nn_sweep as S
    assert D.target_columns(["price"]) == ["price"]
    assert D.target_columns(["price"], "pde") == ["pde_price"]
    with pytest.raises(ValueError):
        D.target_columns(["price", "vega"], "pde")          # no PDE Vega for every option
    runs = S.expand(S.load_config(S.CONFIGS / "phaseA.yaml"), pd.DataFrame())
    assert len(runs) == 45 and {r.target for r in runs} == {"pde"}
    assert all(r.run_id.endswith(f"_pde_s{r.seed}") for r in runs)
    phase1 = S.expand(S.load_config(S.CONFIGS / "phase1.yaml"), pd.DataFrame())
    assert phase1[0].run_id == "phase1_d3w64_silu_L0_k1_mse_s0"   # ids of finished runs unchanged
