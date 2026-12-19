"""Error metrics of predicted against true values."""
import numpy as np

METRICS = ("rmse", "mae", "rel", "max", "r2")


def scores(pred, true):
    """rmse, mae, rel (mae / mean |true|, in %), max absolute error and R^2."""
    pred, true = np.asarray(pred, float), np.asarray(true, float)
    e = pred - true
    ss_tot = float(np.sum((true - true.mean()) ** 2))
    return {
        "rmse": float(np.sqrt(np.mean(e ** 2))),
        "mae": float(np.mean(np.abs(e))),
        "rel": float(100 * np.mean(np.abs(e)) / max(np.mean(np.abs(true)), 1e-300)),
        "max": float(np.max(np.abs(e))),
        "r2": float(1 - np.sum(e ** 2) / ss_tot) if ss_tot > 0 else float("nan"),
    }


def score_table(pred, true, names, prefix):
    """Flat dict {prefix_quantity_metric: value} for one set."""
    row = {}
    for q in names:
        for m, v in scores(pred[q], true[q]).items():
            row[f"{prefix}_{q}_{m}"] = v
    return row


def arbitrage(pred, K, S0=100.0, tol=1e-6):
    """Share (%) of options where the network breaks a bound the true put satisfies."""
    intrinsic = np.maximum(K - S0, 0.0)
    return {
        "arb_price_below_intrinsic": float(100 * np.mean(pred["price"] < intrinsic - tol * K)),
        "arb_delta_outside": float(100 * np.mean((pred["delta"] < -1 - tol) | (pred["delta"] > tol))),
        "arb_gamma_negative": float(100 * np.mean(pred["gamma"] < -tol)),
        "arb_vega_negative": float(100 * np.mean(pred["vega"] < -tol)),
    }
