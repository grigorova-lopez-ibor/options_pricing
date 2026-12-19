"""MLP surrogate and its Greeks by automatic differentiation.

The network maps the raw inputs x = (S/K, sigma, T, r, d) to f = price / K
(standardisation is inside the model, so derivatives are with respect to the
raw inputs). With P = K f(S/K, ...) and K fixed:

    Delta = f_m              Gamma = f_mm / K        Vega  = K f_sigma
    Theta = -K f_T           Rho   = K f_r           Phi   = K f_d
    Vanna = f_m,sigma        Charm = -f_m,T          Volga = K f_sigma,sigma
    dDelta/dr = f_m,r        dDelta/dd = f_m,d
"""
import torch
from torch import nn

ACTIVATIONS = {"silu": nn.SiLU, "gelu": nn.GELU, "softplus": nn.Softplus}


class Surrogate(nn.Module):
    def __init__(self, depth, width, activation, x_mean, x_std, y_mean, y_std):
        super().__init__()
        act = ACTIVATIONS[activation]
        layers, n_in = [], len(x_mean)
        for _ in range(depth):
            layers += [nn.Linear(n_in, width), act()]
            n_in = width
        layers.append(nn.Linear(n_in, 1))
        self.net = nn.Sequential(*layers)
        self.register_buffer("x_mean", torch.as_tensor(x_mean, dtype=torch.float32))
        self.register_buffer("x_std", torch.as_tensor(x_std, dtype=torch.float32))
        self.register_buffer("y_mean", torch.as_tensor(float(y_mean)))
        self.register_buffer("y_std", torch.as_tensor(float(y_std)))

    def forward(self, x):
        z = (x - self.x_mean) / self.x_std
        return self.net(z).squeeze(-1) * self.y_std + self.y_mean


def greek_order(names):
    """Highest derivative order the quantities need: 0 price, 1 first-order, 2 Gamma
    and the cross Greeks, 3 Volga (needs a second pass on Vega)."""
    if "volga" in names:
        return 3
    if set(names) & {"gamma", "vanna", "charm", "delta_r", "delta_d"}:
        return 2
    if set(names) - {"price"}:
        return 1
    return 0


def quantities(model, x, K, names, create_graph):
    """Price and Greeks of the network in label conventions, as a dict of tensors.

    create_graph=True keeps the graph for training (the loss is differentiated
    once more); False for evaluation."""
    order = greek_order(names)
    x = x.detach().requires_grad_(order > 0)
    f = model(x)
    out = {"price": K * f}
    if order >= 1:
        (g,) = torch.autograd.grad(f.sum(), x, create_graph=create_graph or order >= 2)
        out.update(delta=g[:, 0], vega=K * g[:, 1], theta=-K * g[:, 2],
                   rho=K * g[:, 3], phi=K * g[:, 4])
    if order >= 2:
        (h,) = torch.autograd.grad(g[:, 0].sum(), x, create_graph=create_graph,
                                   retain_graph=order >= 3)
        out.update(gamma=h[:, 0] / K, vanna=h[:, 1], charm=-h[:, 2],
                   delta_r=h[:, 3], delta_d=h[:, 4])
    if order >= 3:
        (v,) = torch.autograd.grad(g[:, 1].sum(), x, create_graph=create_graph)
        out["volga"] = K * v[:, 1]
    return {n: out[n] for n in names}
