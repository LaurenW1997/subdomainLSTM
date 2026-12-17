"""Flood map, Galveston100m: hourly depth of the numerical model and of the mapping model at given points, for a packed run.

For every point of --points (id, lat, lon; gauges that are not in the data of the fit, e.g. the gauges of a county) the cells
within --radius cells of the nearest cell are read: depth of the numerical model at every hour of the run, depth of the mapping
model for every input series, bed level, and whether the cell has a mapping model. Which cell stands for the gauge, and the
comparison with the observations, are done afterwards where the observations are kept (they are not needed here).
Nothing is fitted and no numerical model is run.
Input : --runs DIR (grid.npz, info_<run>.npz, depth_<run>.npy), --run, --model model.npz, --inputs FILE:key ... with --names,
        --points CSV
Output: --out DIR (new): points.npz (times, id, lat, lon, inside, j, i [points, cells], bed, has_model, wet,
        "depth | numerical model" and "depth | <name>" [hours, points, cells], names)
Usage : python depth_at_points_packed.py --runs DIR --run Nicholas --model FILE --inputs in.npz:model in.npz:observed
            --names model_levels observed_levels --points FILE --out DIR
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p2m_paper_v3 import predict  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--run", required=True); ap.add_argument("--model", required=True); ap.add_argument("--inputs", nargs="+", required=True); ap.add_argument("--names", nargs="+", required=True)
ap.add_argument("--points", required=True); ap.add_argument("--radius", type=int, default=2); ap.add_argument("--out", required=True)
a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; t00 = time.time(); R = Path(a.runs); assert len(a.inputs) == len(a.names)
z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); g = np.load(R / "grid.npz"); h = g["h"]; lat, lon = g["lat"], g["lon"]; NY, NX = h.shape
when = pd.DatetimeIndex(pd.to_datetime(np.load(R / f"info_{a.run}.npz")["times"])); T = len(when)
X = []
for s in a.inputs:
    f, _, key = s.rpartition(":"); x = np.asarray(np.load(f)[key], np.float64); assert x.shape == (T, len(model["xmean"])) and np.isfinite(x).all(), (s, x.shape); X.append(x)
P = pd.read_csv(a.points, dtype={"id": str}); la, lo = P.lat.to_numpy(float), P.lon.to_numpy(float); kx = np.cos(np.deg2rad(float(lat.mean())))
if lat.ndim == 2:                                                           # nearest cell of every point on a grid given cell by cell
    nn = np.array([int((((lat - y_) ** 2) + ((lon - x_) * kx) ** 2).argmin()) for y_, x_ in zip(la, lo)]); pj, pi = nn // NX, nn % NX
else:
    pj = np.abs(lat[:, None] - la[None, :]).argmin(0); pi = np.abs(lon[:, None] - lo[None, :]).argmin(0)
r_ = a.radius; inside = (la >= lat.min()) & (la <= lat.max()) & (lo >= lon.min()) & (lo <= lon.max()) & (pj >= r_) & (pj < NY - r_) & (pi >= r_) & (pi < NX - r_)
off = [(dj, di) for dj in range(-r_, r_ + 1) for di in range(-r_, r_ + 1)]; cj = np.clip(pj[:, None] + np.array([o[0] for o in off])[None, :], 0, NY - 1); ci = np.clip(pi[:, None] + np.array([o[1] for o in off])[None, :], 0, NX - 1)
flat = np.unique(cj * NX + ci); pos = np.searchsorted(flat, cj * NX + ci); fj, fi = flat // NX, flat % NX; order = np.lexsort((fi, fj))
mm = np.load(R / f"depth_{a.run}.npy", mmap_mode="r"); assert mm.shape == (T, NY, NX), mm.shape; num = np.zeros((T, len(flat)), np.float32)
for k in range(T):
    num[k, order] = np.asarray(mm[k][fj[order], fi[order]])
print(f"numerical model read at {len(flat)} cells around {len(P)} points ({int(inside.sum())} inside the grid), {T} hours, {time.time() - t00:.0f} s", flush=True)
jj, ii = model["jj"].astype(np.int64), model["ii"].astype(np.int64); where = np.full(NY * NX, -1, np.int64); where[jj * NX + ii] = np.arange(len(jj)); has = model["model"] > 0
idx = where[flat]; ok = (idx >= 0) & has[np.maximum(idx, 0)]; res = {"depth | numerical model": num[:, pos]}
for n, x in zip(a.names, X):
    p = np.zeros((T, len(flat)), np.float32)
    if ok.any():
        q = np.nan_to_num(predict(model, x, idx[ok])); q[q <= wet] = 0; p[:, ok] = q
    res[f"depth | {n}"] = p[:, pos]; print(f"mapping model, {n}: {int(ok.sum())} of {len(flat)} cells have a model, {time.time() - t00:.0f} s", flush=True)
out.mkdir(parents=True)
np.savez_compressed(out / "points.npz", times=np.asarray(when.astype(str)), id=P.id.to_numpy(str), lat=la, lon=lo, inside=inside, j=cj, i=ci, cell_lat=(lat[cj, ci] if lat.ndim == 2 else lat[cj]), cell_lon=(lon[cj, ci] if lon.ndim == 2 else lon[ci]),
                    bed=-h[cj, ci].astype(np.float32), has_model=ok[pos], kind=model["model"][np.maximum(idx, 0)][pos] * (idx >= 0)[pos], wet=wet, names=np.array(["numerical model"] + list(a.names)), **res)
print("->", out / "points.npz", f"{time.time() - t00:.0f} s")
