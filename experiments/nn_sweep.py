"""Run one phase of the neural-network study (docs/nn_plan.md).

    python experiments/nn_sweep.py --config experiments/nn_configs/phase1.yaml
    python experiments/nn_sweep.py --config ... --push --drive /content/drive/MyDrive/nn_results

Each finished run appends a row to results/nn/runs.csv and writes its checkpoint
and training curve; runs already in runs.csv are skipped, so an interrupted phase
resumes where it stopped. --push commits results/nn and pushes to the
colab-results branch every --push-every runs and at the end; --drive copies
results/nn to that folder after every run (and restores from it at the start if it
holds runs this checkout does not).
"""
import argparse
import itertools
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nnpricing.train import Prepared, RunConfig, label_reference, train_run  # noqa: E402

CONFIGS = ROOT / "experiments" / "nn_configs"
GRID_KEYS = ("activation", "loss", "noise_k", "robust", "target", "seed")


def load_config(path):
    with open(path) as fh:
        return yaml.safe_load(fh)


def best_architectures(runs, phase, top):
    """The `top` (depth, width) of a phase with the lowest validation loss averaged
    over seeds. Fails if the phase is not finished."""
    expected = len(expand(load_config(CONFIGS / f"{phase}.yaml"), runs))
    sub = runs[runs["phase"] == phase] if len(runs) else runs
    if len(sub) < expected:
        raise SystemExit(f"{phase} is not finished ({len(sub)} of {expected} runs): "
                         f"run it before this phase")
    mean = sub.groupby(["depth", "width"])["val_loss"].mean().sort_values()
    return [tuple(int(v) for v in ix) for ix in mean.index[:top]]


def expand(cfg, runs):
    """All RunConfigs of a phase config, seeds outermost (a whole seed finishes first)."""
    grid = cfg["grid"]
    arch = grid.get("architectures")
    if isinstance(arch, dict):
        archs = best_architectures(runs, arch["best_of"], arch["top"])
    elif isinstance(arch, list):                      # explicit [[depth, width], ...]
        archs = [tuple(a) for a in arch]
    else:
        archs = list(itertools.product(grid["depth"], grid["width"]))
    other = {k: grid.get(k, [RunConfig.__dataclass_fields__[k].default]) for k in GRID_KEYS}
    train = cfg.get("train", {})
    out = []
    for seed in other["seed"]:
        for act, loss, k, rob, tgt in itertools.product(other["activation"], other["loss"],
                                                        other["noise_k"], other["robust"],
                                                        other["target"]):
            for depth, width in archs:
                out.append(RunConfig(phase=cfg["phase"], depth=depth, width=width,
                                     activation=act, loss=loss, seed=seed, noise_k=k,
                                     robust=rob, target=tgt, **train))
    return out


def read_runs(path):
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def append_row(path, row):
    runs = read_runs(path)
    runs = pd.concat([runs, pd.DataFrame([row])], ignore_index=True)
    runs = runs.drop_duplicates("run_id", keep="last")
    runs.to_csv(path, index=False)


def restore_from_drive(out, drive):
    """Copy files from the Drive backup that this checkout lacks (a run finished but
    the session died before the push)."""
    src = Path(drive)
    if not (src / "runs.csv").exists():
        return
    mine, theirs = read_runs(out / "runs.csv"), read_runs(src / "runs.csv")
    have = set(mine["run_id"]) if len(mine) else set()
    missing = theirs[~theirs["run_id"].isin(have)]
    if not len(missing):
        return
    print(f"restoring {len(missing)} run(s) from {src}")
    for sub in ("ckpt", "history"):
        for f in (src / sub).glob("*"):
            if not (out / sub / f.name).exists():
                (out / sub).mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, out / sub / f.name)
    pd.concat([mine, missing], ignore_index=True).to_csv(out / "runs.csv", index=False)


def backup(out, drive):
    shutil.copytree(out, drive, dirs_exist_ok=True)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def push(out, message, branch):
    git("add", str(out.relative_to(ROOT)))
    if git("diff", "--cached", "--quiet").returncode == 0:
        return True
    git("commit", "-q", "-m", message)
    for attempt in range(4):
        r = git("push", "-q", "origin", f"HEAD:{branch}")
        if r.returncode == 0:
            print(f"pushed to {branch}: {message}", flush=True)
            return True
        git("pull", "-q", "--no-edit", "origin", branch)   # someone else pushed: merge, retry
        time.sleep(2 ** attempt)
    print(f"push failed (will retry later): {r.stderr.strip()[-300:]}", flush=True)
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", default=str(ROOT / "results" / "nn"))
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--push", action="store_true", help="commit and push results to --branch")
    ap.add_argument("--branch", default="colab-results")
    ap.add_argument("--push-every", type=int, default=3)
    ap.add_argument("--drive", default="", help="backup folder (Google Drive)")
    ap.add_argument("--quick", action="store_true",
                    help="smoke test: 4,000 train rows, 3 epochs, results in results/nn_quick")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many new runs")
    ap.add_argument("--log-every", type=int, default=100, help="print every N epochs (0 = off)")
    args = ap.parse_args()

    out = Path(args.out)
    if args.quick:
        out = ROOT / "results" / "nn_quick"
    out.mkdir(parents=True, exist_ok=True)
    if args.drive:
        Path(args.drive).mkdir(parents=True, exist_ok=True)
        restore_from_drive(out, args.drive)
    device = torch.device(args.device)
    print(f"device {device}" + (f" ({torch.cuda.get_device_name(0)})" if device.type == "cuda" else ""))

    cfg = load_config(args.config)
    if args.quick:
        cfg.setdefault("train", {}).update(max_epochs=3, patience=2, max_train=4000)
    runs_path = out / "runs.csv"
    todo = expand(cfg, read_runs(runs_path if not args.quick else ROOT / "results" / "nn" / "runs.csv"))
    done = set(read_runs(runs_path)["run_id"]) if runs_path.exists() else set()
    todo_new = [r for r in todo if r.run_id not in done]
    print(f"{cfg['phase']}: {len(todo)} runs, {len(todo) - len(todo_new)} already done, "
          f"{len(todo_new)} to go", flush=True)

    prep = Prepared()
    ref = out / "label_reference.csv"
    if not ref.exists():
        pd.DataFrame([label_reference(prep)]).to_csv(ref, index=False)

    n_new, n_before = 0, len(todo) - len(todo_new)
    for i, rc in enumerate(todo_new, 1):
        print(f"[{i}/{len(todo_new)}] {rc.run_id}", flush=True)
        row, ckpt, hist = train_run(rc, prep, device, log_every=args.log_every)
        (out / "ckpt").mkdir(exist_ok=True)
        (out / "history").mkdir(exist_ok=True)
        torch.save(ckpt, out / "ckpt" / f"{rc.run_id}.pt")
        pd.DataFrame(hist).to_csv(out / "history" / f"{rc.run_id}.csv", index=False,
                                  float_format="%.6g")
        append_row(runs_path, row)
        print(f"    {row['epochs']} epochs ({row['train_seconds']} s), val loss {row['val_loss']:.3e}, "
              f"PDE rel. error price {row['test_pde_price_rel']:.3f} %, "
              f"delta {row['test_pde_delta_rel']:.3f} %, gamma {row['test_pde_gamma_rel']:.3f} %",
              flush=True)
        n_new += 1
        if args.drive:
            backup(out, args.drive)
        if args.push and not args.quick and n_new % args.push_every == 0:
            push(out, f"{cfg['phase']}: {n_before + n_new} of {len(todo)} runs done", args.branch)
        if args.limit and n_new >= args.limit:
            break
    if args.push and not args.quick:
        push(out, f"{cfg['phase']}: {n_before + n_new} of {len(todo)} runs done", args.branch)
    print("done")


if __name__ == "__main__":
    main()
