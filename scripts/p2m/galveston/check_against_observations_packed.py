"""Flood map, Galveston100m: the map against observations that are not among its inputs, for a packed run.

  gauges   the gauges of --gauges that are not in --kept (they are not control points of the model): hourly level at the cell of
           the gauge, of the numerical model and of the mapping model for every input series, against observation + offset of
           the gauge (the offset is the mean of model minus observation in the training storm, as for the inputs)
  marks    (--hwm) high-water marks: peak water surface (peak depth + bed level) of the numerical model and of the mapping model
           at the cell with the deepest peak within --radius cells of the mark (the channel or the flood plain next to the mark;
           the median over all flooded cells is written too, it takes in shallow water on higher ground); a mark with no cell
           deeper than 0.1 m counts as not flooded. marks_cells.npz keeps the peak depth of every cell around the marks.
Nothing is fitted and no numerical model is run.
Input : --runs DIR, --run, --model model.npz, --inputs FILE:key ... with --names, --landfall, --gauges DIR (controls.npz and
        controls_used.csv of the larger set), --kept FILE (station ids that are control points of the model), --hwm CSV (optional)
Output: --out DIR (new): gauges.csv, gauge_series.npz, marks.csv
Usage : python check_against_observations_packed.py --runs DIR --run Harvey --model FILE --inputs in.npz:observed --names observed_levels
            --landfall 2017-08-26T03:00 --gauges DIR --kept FILE --hwm FILE --out DIR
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
ap.add_argument("--landfall", required=True); ap.add_argument("--window", type=int, default=120); ap.add_argument("--gauges", required=True); ap.add_argument("--kept", required=True); ap.add_argument("--hwm"); ap.add_argument("--radius", type=int, default=2); ap.add_argument("--out", required=True)
a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time(); R = Path(a.runs)
z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); g = np.load(R / "grid.npz"); h = g["h"]; lat, lon = g["lat"], g["lon"]; NY, NX = h.shape
when = pd.DatetimeIndex(pd.to_datetime(np.load(R / f"info_{a.run}.npz")["times"])); keep = np.where(np.asarray(abs((when - pd.Timestamp(a.landfall)) / pd.Timedelta(hours=1)) <= a.window))[0]; T = len(keep)
X = []
for s in a.inputs:
    f, _, key = s.rpartition(":"); x = np.asarray(np.load(f)[key], np.float64)[keep]; assert x.shape[1] == len(model["xmean"]) and np.isfinite(x).all(), s; X.append(x)
jj, ii = model["jj"].astype(np.int64), model["ii"].astype(np.int64); where = np.full(NY * NX, -1, np.int64); where[jj * NX + ii] = np.arange(len(jj)); has = model["model"] > 0


def depth_of(flat: np.ndarray) -> list[np.ndarray]:
    """Hourly depth [T, cells] of the mapping model for every input series; 0 where the cell has no model or the depth is not above the wet depth."""
    idx = where[flat]; ok = (idx >= 0) & has[np.maximum(idx, 0)]; res = []
    for x in X:
        p = np.zeros((T, len(flat)), np.float32)
        if ok.any():
            q = predict(model, x, idx[ok]); q = np.nan_to_num(q); q[q <= wet] = 0; p[:, ok] = q
        res.append(p)
    return res, ok


# gauges that are not control points
c = np.load(Path(a.gauges) / "controls.npz"); U = pd.read_csv(Path(a.gauges) / "controls_used.csv", dtype={"station_id": str}); kept = set(Path(a.kept).read_text().split())
sel = np.array([s not in kept for s in U.station_id]); U = U[sel].reset_index(drop=True); gj, gi = U.best_j.to_numpy(int), U.best_i.to_numpy(int); bed = -h[gj, gi].astype(np.float64)
obs = c[f"observed_{a.run}"].astype(np.float64)[keep][:, sel] + U.best_bias_m.to_numpy()[None, :]; num = c[f"model_{a.run}"].astype(np.float64)[keep][:, sel]
P, okg = depth_of(gj * NX + gi); series = {"numerical model": num} | {n: np.where(p > 0, p + bed[None, :], bed[None, :]) for n, p in zip(a.names, P)}; rows = []
for k in range(len(U)):
    m = np.isfinite(obs[:, k]); r = {"station_id": U.station_id[k], "name": U.name[k], "lat": U.lat[k], "lon": U.lon[k], "cell_has_a_mapping_model": bool(okg[k]), "bed_level_m": bed[k], "observed_hours": int(m.sum()), "observed_peak_m": float(np.nanmax(obs[:, k])) if m.any() else np.nan, "observed_range_m": float(np.nanmax(obs[:, k]) - np.nanmin(obs[:, k])) if m.any() else np.nan}
    for n, v in series.items():
        r[f"rmse_m | {n}"] = float(np.sqrt(np.mean((v[m, k] - obs[m, k]) ** 2))) if m.sum() >= 24 else np.nan; r[f"peak_minus_observed_m | {n}"] = float(v[:, k].max() - np.nanmax(obs[:, k])) if m.sum() >= 24 else np.nan
    rows.append(r)
G = pd.DataFrame(rows); G.to_csv(out / "gauges.csv", index=False); np.savez_compressed(out / "gauge_series.npz", times=np.asarray(when[keep].astype(str)), station_id=U.station_id.to_numpy(str), observed=obs, bed=bed, names=np.array(list(series)), **{f"level | {n}": v for n, v in series.items()})
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); cols = [x for x in G.columns if x.startswith(("rmse", "peak_minus"))]
print(f"{a.run}: {len(G)} gauges that are not control points, {int(G.cell_has_a_mapping_model.sum())} on a cell with a mapping model; medians over those:"); print(G[G.cell_has_a_mapping_model][cols].median().round(3).to_string()); print(G[["station_id", "cell_has_a_mapping_model", "observed_range_m"] + cols].round(2).to_string(), flush=True)

# high-water marks
if a.hwm:
    H = pd.read_csv(a.hwm); la, lo = H.latitude_dd.to_numpy(float), H.longitude_dd.to_numpy(float); kx = np.cos(np.deg2rad(float(lat.mean())))
    if lat.ndim == 2:                                                       # nearest cell of every mark on a grid given cell by cell
        nn = np.array([int((((lat - y_) ** 2) + ((lon - x_) * kx) ** 2).argmin()) for y_, x_ in zip(la, lo)]); hj, hi = nn // NX, nn % NX
    else:
        hj = np.abs(lat[:, None] - la[None, :]).argmin(0); hi = np.abs(lon[:, None] - lo[None, :]).argmin(0)
    inside = (H.latitude_dd.to_numpy() >= lat.min()) & (H.latitude_dd.to_numpy() <= lat.max()) & (H.longitude_dd.to_numpy() >= lon.min()) & (H.longitude_dd.to_numpy() <= lon.max()); r_ = a.radius
    off = [(dj, di) for dj in range(-r_, r_ + 1) for di in range(-r_, r_ + 1)]; cj = np.clip(hj[:, None] + np.array([o[0] for o in off])[None, :], 0, NY - 1); ci = np.clip(hi[:, None] + np.array([o[1] for o in off])[None, :], 0, NX - 1)
    flat = np.unique((cj * NX + ci)[inside]); pos = np.searchsorted(flat, cj * NX + ci); mm = np.load(R / f"depth_{a.run}.npy", mmap_mode="r"); pk = np.zeros(len(flat), np.float32)
    for k in keep:
        x = np.array(mm[k]).ravel()[flat]; x[x <= wet] = 0; np.maximum(pk, x, out=pk)
    print(f"numerical model read at {len(flat)} cells around {int(inside.sum())} marks, {time.time() - t00:.0f} s", flush=True)
    peaks = {"numerical model": pk}; Pm, okm = depth_of(flat)
    for n, p in zip(a.names, Pm):
        peaks[n] = p.max(0)
    hb = -h.ravel()[flat].astype(np.float64); nearest = np.searchsorted(flat, hj * NX + hi); H["inside_grid"] = inside; H["j"] = hj; H["i"] = hi; H["cells_with_a_mapping_model"] = np.where(inside, okm[np.minimum(pos, len(flat) - 1)].sum(1), 0); H["bed_level_nearest_cell_m"] = np.where(inside, hb[np.minimum(nearest, len(flat) - 1)], np.nan)
    for n, v in peaks.items():
        d = v[np.minimum(pos, len(flat) - 1)]; w = d > 0.1; ws = np.where(w, d + hb[np.minimum(pos, len(flat) - 1)], np.nan)
        with np.errstate(all="ignore"):
            H[f"flooded_cells | {n}"] = np.where(inside, w.sum(1), 0); H[f"peak_level_m | {n}"] = np.where(inside, np.nanmedian(ws, 1), np.nan); H[f"peak_depth_nearest_cell_m | {n}"] = np.where(inside, v[np.minimum(nearest, len(flat) - 1)], np.nan)
            dm = d.argmax(1); H[f"peak_level_deepest_cell_m | {n}"] = np.where(inside & (d.max(1) > 0.1), ws[np.arange(len(H)), dm], np.nan); H[f"peak_depth_deepest_cell_m | {n}"] = np.where(inside, d.max(1), np.nan)
    np.savez_compressed(out / "marks_cells.npz", hwm_id=H.hwm_id.to_numpy(), inside=inside, cell_of_mark=np.minimum(pos, len(flat) - 1), cell_flat=flat, bed=hb, names=np.array(list(peaks)), **{f"peak_depth | {n}": v for n, v in peaks.items()})
    H.to_csv(out / "marks.csv", index=False); I = H[H.inside_grid]; print(f"{len(I)} marks inside the grid")
    for n in peaks:
        f = I[f"flooded_cells | {n}"] > 0; d = I.loc[f, f"peak_level_deepest_cell_m | {n}"] - I.loc[f, "elev_m"]; print(f"  {n}: flooded at {int(f.sum())} marks; peak level minus mark: mean {d.mean():.2f} m, median {d.median():.2f} m, RMSE {np.sqrt((d ** 2).mean()):.2f} m, after taking out the mean {d.std():.2f} m")
print("->", out, f"{time.time() - t00:.0f} s")
