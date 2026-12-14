"""Flood map, Galveston100m: a small made-up case in the packed layout, to check fit_packed.py, inputs_packed.py and paper_format_packed.py.

Every cell's depth is a known function of four control-point levels, so the mapping model must give it back.
Usage : python synthetic_test.py DIR   (DIR new; then run the three programs on DIR/runs and DIR/controls)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

D = Path(sys.argv[1]); assert not D.exists(); (D / "runs").mkdir(parents=True); (D / "controls").mkdir(); rng = np.random.default_rng(1); NY, NX, P = 60, 80, 4
h = np.tile(np.linspace(6, -4, NX), (NY, 1)).astype(np.float32); roms = (h > 0).astype(np.int8); lon = np.tile(np.linspace(-95.5, -94.7, NX), (NY, 1)) + 0.0002 * np.arange(NY)[:, None]; lat = np.tile(np.linspace(29.2, 29.8, NY)[:, None], (1, NX))
np.savez_compressed(D / "runs/grid.npz", h=h, lon=lon, lat=lat, mask_rho=roms, h_grid_file=h); w = rng.uniform(0.2, 1.0, (NY * NX, P)); w /= w.sum(1, keepdims=True); o = {"station_id": np.array(["A", "B", "C", "D"]), "source": np.array(["S"] * 4), "best_j": np.arange(4), "best_i": np.arange(4)}
for run, T, t0, amp in (("Train", 600, "2017-08-01", 3.0), ("Test", 300, "2021-09-01", 2.0)):
    t = np.arange(T); storm = amp * np.exp(-((t - T * 0.55) / 30.0) ** 2); X = np.stack([0.3 * np.sin(t / 2.0 + k) + storm * (0.6 + 0.2 * k) + (0.4 * np.exp(-((t - T * 0.2) / 12.0) ** 2) if k == 1 else 0) for k in range(P)], 1)
    lev = X @ w.T; dep = np.maximum(lev.reshape(T, NY, NX) + h[None], 0).astype(np.float32); dep[:, roms == 1] = np.maximum(dep[:, roms == 1], 0.1); dep += (rng.normal(0, 0.01, dep.shape) * (dep > 0.1)).astype(np.float32); dep = np.maximum(dep, 0)
    np.save(D / f"runs/depth_{run}.npy", dep); times = pd.date_range(t0, periods=T, freq="h").strftime("%Y-%m-%d %H:%M:%S").to_numpy(str)
    np.savez_compressed(D / f"runs/info_{run}.npz", times=times, dmax=dep.max(0), dmin=dep.min(0), hours_flooded=(dep > 0.05).sum(0)); o[f"model_{run}"] = X.astype(np.float32); o[f"times_{run}"] = times
    ob = X - 0.3 + rng.normal(0, 0.03, X.shape); ob[50:60, 2] = np.nan; o[f"observed_{run}"] = ob.astype(np.float32)
np.savez_compressed(D / "controls/controls.npz", **o); pd.DataFrame({"source": "S", "station_id": ["A", "B", "C", "D"], "name": ["a", "b", "c", "d"], "best_bias_m": 0.3}).to_csv(D / "controls/controls_used.csv", index=False); print("made", D)
