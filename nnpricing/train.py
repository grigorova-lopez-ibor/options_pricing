"""One training run: fit, early stopping, evaluation on validation, test and PDE."""
import copy
import time
from dataclasses import asdict, dataclass, field

import numpy as np
import torch
import torch.nn.functional as F

from . import data as D
from .metrics import arbitrage, score_table
from .model import Surrogate, quantities


@dataclass
class RunConfig:
    phase: str
    depth: int
    width: int
    activation: str = "silu"
    loss: str = "L0"            # L0 price, L1 + first-order Greeks, L2 + Gamma
    seed: int = 0
    noise_k: float = 1.0        # total label noise = k x the labels' own noise
    robust: str = "mse"         # mse or huber
    target: str = "labels"      # labels (Monte Carlo) or pde (noise-free PDE values)
    batch: int = 4096
    lr: float = 1e-3
    max_epochs: int = 6000
    patience: int = 300         # early stopping: epochs without a min_delta improvement
    min_delta: float = 1e-3     # relative improvement that resets the patience
    lr_patience: int = 100      # epochs without improvement before the lr is halved
    lr_factor: float = 0.5
    min_lr: float = 1e-6
    huber_delta: float = 3.0    # in units of the quantity's total label noise
    max_train: int = 0          # 0 = all; >0 subsamples train and val (quick tests)
    extra: dict = field(default_factory=dict)

    @property
    def run_id(self):
        k = f"{self.noise_k:g}"
        tgt = "" if self.target == "labels" else f"_{self.target}"
        return (f"{self.phase}_d{self.depth}w{self.width}_{self.activation}_{self.loss}"
                f"_k{k}_{self.robust}{tgt}_s{self.seed}")


class Prepared:
    """Data shared by every run: labels, split, scales, noise levels."""

    def __init__(self, df=None):
        self.df = D.load() if df is None else df
        self.split = D.split(self.df)
        self.sigma0 = D.label_noise_scale(self.df)
        tr = self.df.iloc[self.split["train"]]
        x = tr[list(D.INPUTS)].to_numpy()
        f = (tr["price"] / tr["K"]).to_numpy()
        self.x_mean, self.x_std = x.mean(0), x.std(0)
        self.y_mean, self.y_std = float(f.mean()), float(f.std())
        q = tr[list(D.QUANTITIES)].to_numpy()
        self.scale = dict(zip(D.QUANTITIES, D.robust_scale(q)))

    def arrays(self, part, names, noise_k=1.0, seed=0, max_rows=0, target="labels"):
        rows = self.split[part]
        if max_rows and len(rows) > max_rows:
            rows = rows[:max_rows]
        sub = self.df.iloc[rows]
        x = sub[list(D.INPUTS)].to_numpy()
        K = sub["K"].to_numpy()
        cols = D.target_columns(names, target)
        missing = [c for c in cols if c not in sub]
        if missing:
            raise SystemExit(f"missing {missing}: run experiments/pde_prices.py first")
        y = sub[cols].to_numpy()
        if noise_k > 1 and part in ("train", "val"):
            rng = np.random.default_rng([seed, int(round(noise_k * 1000)), part == "val"])
            y = D.add_noise(y, names, self.sigma0, noise_k, rng)
        return x, K, y, sub


def _tensor(a, device, dtype=torch.float32):
    return torch.as_tensor(np.array(a), dtype=dtype, device=device)


def _loss(pred, y, names, scale, cfg, delta):
    total = 0.0
    for j, q in enumerate(names):
        e = (pred[q] - y[:, j]) / scale[j]
        if cfg.robust == "huber":
            total = total + F.huber_loss(e, torch.zeros_like(e), delta=float(delta[j]))
        else:
            total = total + (e * e).mean()
    return total


def _val_loss(model, x, K, y, names, scale, cfg, delta, chunk=8192):
    tot, n = 0.0, len(x)
    for s in range(0, n, chunk):
        sl = slice(s, s + chunk)
        pred = quantities(model, x[sl], K[sl], names, create_graph=False)
        tot += float(_loss(pred, y[sl], names, scale, cfg, delta).detach()) * (min(n, s + chunk) - s)
    return tot / n


def predict(model, x, K, names, device, chunk=4096):
    """All quantities in float64 (a float64 copy of the model), as numpy arrays."""
    m64 = copy.deepcopy(model).double().to(device)
    out = {q: [] for q in names}
    for s in range(0, len(x), chunk):
        xs = _tensor(x[s:s + chunk], device, torch.float64)
        ks = _tensor(K[s:s + chunk], device, torch.float64)
        for q, v in quantities(m64, xs, ks, names, create_graph=False).items():
            out[q].append(v.detach().cpu().numpy())
    return {q: np.concatenate(v) for q, v in out.items()}


def train_run(cfg: RunConfig, prep: Prepared, device, log_every=0):
    """Train one model; return (results row, checkpoint dict, history rows)."""
    t0 = time.time()
    torch.manual_seed(cfg.seed)
    np.random.seed(cfg.seed)
    names = D.LOSS_SETS[cfg.loss]
    if cfg.target != "labels" and cfg.noise_k != 1:
        raise ValueError("label noise applies to target='labels' only")
    xtr, Ktr, ytr, _ = prep.arrays("train", names, cfg.noise_k, cfg.seed, cfg.max_train, cfg.target)
    xva, Kva, yva, _ = prep.arrays("val", names, cfg.noise_k, cfg.seed,
                                   cfg.max_train // 8 if cfg.max_train else 0, cfg.target)
    xtr, Ktr, ytr = (_tensor(a, device) for a in (xtr, Ktr, ytr))
    xva, Kva, yva = (_tensor(a, device) for a in (xva, Kva, yva))
    scale = _tensor([prep.scale[q] for q in names], device)
    # Huber threshold: huber_delta x the quantity's total noise, in loss units
    delta = [cfg.huber_delta * cfg.noise_k * prep.sigma0[q] / prep.scale[q] for q in names]

    model = Surrogate(cfg.depth, cfg.width, cfg.activation, prep.x_mean, prep.x_std,
                      prep.y_mean, prep.y_std).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=cfg.lr)
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(
        opt, factor=cfg.lr_factor, patience=cfg.lr_patience, min_lr=cfg.min_lr)
    gen = torch.Generator(device=device).manual_seed(cfg.seed)

    best, best_state, best_epoch, wait, history = float("inf"), None, 0, 0, []
    ref = float("inf")          # loss the patience counts from (moves only on min_delta gains)
    n = len(xtr)
    for epoch in range(1, cfg.max_epochs + 1):
        model.train()
        perm = torch.randperm(n, device=device, generator=gen)
        tr_sum = 0.0
        for s in range(0, n, cfg.batch):
            idx = perm[s:s + cfg.batch]
            pred = quantities(model, xtr[idx], Ktr[idx], names, create_graph=True)
            loss = _loss(pred, ytr[idx], names, scale, cfg, delta)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            tr_sum += float(loss.detach()) * len(idx)
        model.eval()
        vl = _val_loss(model, xva, Kva, yva, names, scale, cfg, delta)
        sched.step(vl)
        lr = opt.param_groups[0]["lr"]
        if epoch == 1 or epoch % 5 == 0:
            history.append({"epoch": epoch, "train_loss": tr_sum / n, "val_loss": vl, "lr": lr})
        if vl < best:               # keep the best weights on any improvement
            best, best_epoch = vl, epoch
            best_state = {k: v.detach().clone().cpu() for k, v in model.state_dict().items()}
        if vl < ref * (1 - cfg.min_delta):
            ref, wait = vl, 0
        else:
            wait += 1
        if log_every and epoch % log_every == 0:
            print(f"  epoch {epoch:5d}  train {tr_sum / n:.3e}  val {vl:.3e}  lr {lr:.1e}", flush=True)
        if wait >= cfg.patience:
            break
    train_seconds = time.time() - t0
    model.load_state_dict(best_state)
    model.eval()

    row = {"run_id": cfg.run_id, **{k: v for k, v in asdict(cfg).items() if k != "extra"},
           "params": sum(p.numel() for p in model.parameters()),
           "epochs": epoch, "best_epoch": best_epoch, "val_loss": best,
           "train_seconds": round(train_seconds, 1), "device": str(device)}
    # scores against the labels as they are (no added noise) and against the PDE
    Q = D.QUANTITIES
    for part, prefix in (("val", "val_lab"), ("test", "test_lab")):
        x, K, y, sub = prep.arrays(part, Q)
        pred = predict(model, x, K, Q, device)
        row.update(score_table(pred, dict(zip(Q, y.T)), Q, prefix))
        if part == "test":
            row.update(arbitrage(pred, K))
            pde = sub["exact_price"].notna().to_numpy()
            true = {q: sub[f"exact_{q}"].to_numpy()[pde] for q in Q}
            row.update(score_table({q: pred[q][pde] for q in Q}, true, Q, "test_pde"))
            if "pde_price" in sub:          # every test option against its PDE price and grid Greeks
                P = D.PDE_TARGETS
                row.update(score_table({q: pred[q] for q in P},
                                       {q: sub[f"pde_{q}"].to_numpy() for q in P}, P, "test_pdeall"))
    row["seconds"] = round(time.time() - t0, 1)
    ckpt = {"config": asdict(cfg), "state_dict": best_state,
            "inputs": D.INPUTS, "output": "price / K"}
    return row, ckpt, history


def label_reference(prep: Prepared):
    """The labels' own error against the PDE on the 1,000 options (the line to beat)."""
    sub = prep.df[prep.df["exact_price"].notna()]
    Q = D.QUANTITIES
    return score_table({q: sub[q].to_numpy() for q in Q},
                       {q: sub[f"exact_{q}"].to_numpy() for q in Q}, Q, "labels_pde")
