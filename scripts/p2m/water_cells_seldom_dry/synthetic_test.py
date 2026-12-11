"""Synthetic test of p2m_fit_water_cells_seldom_dry.py: made-up control-point series and depths, no file of the project is read."""
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, "/data/ywan245/subdomainLSTM/p2m/code_v16")
import p2m_fit_water_cells_seldom_dry as F
import pandas as pd

rng = np.random.default_rng(0); tmp = Path(tempfile.mkdtemp(prefix="seldom_dry_test_")); P, NY, NX = 30, 20, 30; runs = ["a", "b", "c"]; Ts = [400, 300, 500]
base = [np.cumsum(rng.normal(0, 0.05, (t, 3)), 0) for t in Ts]; Xs = [b @ rng.normal(0, 1, (3, P)) + rng.normal(0, 0.03, (len(b), P)) + 0.3 for b in base]
for r, x in zip(runs, Xs):
    np.savez(tmp / f"sums_{r}.npz", X=x)
jj, ii = np.mgrid[0:NY, 0:NX]; jj, ii = jj.ravel(), ii.ravel(); N = len(jj); wgt = rng.dirichlet(np.ones(P), N); off = np.concatenate([np.full(100, 3.0), rng.uniform(0.0, 0.6, 300), np.full(100, -3.0), rng.uniform(-0.6, 0.0, N - 500)])
D = {r: np.maximum(x @ wgt.T + off[None, :] + rng.normal(0, 0.01, (len(x), N)), 0).astype(np.float32) for r, x in zip(runs, Xs)}
area = np.ones((NY, NX), bool); np.savez(tmp / "area.npz", area=area)
F.grid = lambda ida: (np.ones((NY, NX), np.float32), np.ones((NY, NX), bool), np.arange(NY) * 0.001 + 29, np.arange(NX) * 0.001 - 90)
F.controls = lambda sums: (pd.DataFrame({"lat": np.zeros(P), "lon": np.zeros(P)}), np.ones(P, bool))
F.load_depth = lambda ida, run, h, roms, j, i: D[run]
sys.argv = ["x", "--ida", str(tmp), "--sums", str(tmp), "--area", str(tmp / "area.npz"), "--train-runs", *runs, "--noise", "0.12", "--k", "30", "--threads", "4", "--chunk", "250", "--out", str(tmp / "fit")]
F.main()
m = np.load(tmp / "fit" / "model.npz", allow_pickle=True); typ, mdl = m["type"], m["model"]
print("types", {int(t): int((typ == t).sum()) for t in np.unique(typ)}, "models", {int(t): int((mdl == t).sum()) for t in np.unique(mdl)})
sys.path.insert(0, "/data/ywan245/subdomainLSTM/p2m/code_v16"); from p2m_paper_v3 import predict
model = {k: m[k] for k in m.files}; X = np.concatenate(Xs); Y = np.concatenate([D[r] for r in runs]); p = predict(model, X, np.arange(N)); t5 = typ == 5
print("cells with a model", int((mdl > 0).sum()), "| RMSE of the fitted series on the training hours, type 5 cells: median %.3f max %.3f | type 1: median %.3f" % (np.median(np.sqrt(((p[:, t5] - Y[:, t5]) ** 2).mean(0))), np.max(np.sqrt(((p[:, t5] - Y[:, t5]) ** 2).mean(0))), np.median(np.sqrt(((p[:, typ == 1] - Y[:, typ == 1]) ** 2).mean(0)))))
print("flooded share of type 5: min %.2f | of type 3: max %.2f" % (m["flooded_share"][t5].min(), m["flooded_share"][typ == 3].max() if (typ == 3).any() else np.nan), "| test folder", tmp)
