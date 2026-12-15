"""Flood map, Galveston100m: the map driven by forecasts of the water-level model, for a storm without a run of the numerical model.

For every input series of --inputs (observed levels at the control points; forecasts issued 1 .. 6 h before the valid hour) the
mapping model gives the hourly depth of every cell that has a model. Written:
  gauges   hourly level (bed + depth) at the cell of every gauge, against observation + offset of the gauge. For the gauges that
           are not control points this is a check with observations that are not inputs. Next to it the forecast of the
           water-level model at the gauge itself for the same lead (the map does not use it at those gauges).
  maps     peak depth of every cell for every series, flooded land of every hour, and the difference of every forecast series
           from the series of observed levels (what the error of the forecasts does to the map).
Nothing is fitted and no numerical model is run.
Input : --runs DIR (grid.npz), --model model.npz, --land land.npz, --controls DIR (controls.npz of the control points of the
        model: their order is checked), --inputs NPZ (forecast_inputs_for_the_map.py)
Output: --out DIR (new): gauges.csv (one row per gauge and series), gauge_series.npz, peaks.npz (peak depth [series, y, x],
        NaN where the cell has no model), metrics.csv, hourly.csv
Usage : python forecast_map_packed.py --runs DIR --model FILE --land FILE --controls DIR --inputs FILE --out DIR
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

THR = (0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0)

ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--model", required=True); ap.add_argument("--land", required=True); ap.add_argument("--controls", required=True)
ap.add_argument("--inputs", required=True); ap.add_argument("--chunk", type=int, default=200000); ap.add_argument("--out", required=True)
a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time()
z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); g = np.load(Path(a.runs) / "grid.npz"); h = g["h"]; NY, NX = h.shape; NA = NY * NX
q = np.load(a.inputs); names = [str(s) for s in q["series"]]; X = q["input"].astype(np.float64); L, T, P = X.shape; times = pd.DatetimeIndex(q["times"])
assert [str(s) for s in q["station_id"]] == [str(s) for s in np.load(Path(a.controls) / "controls.npz")["station_id"]], "control points of the inputs are not those of the model, or not in its order"
assert P == len(model["xmean"]) and np.isfinite(X).all() and names[0] == "observed"
jj, ii = model["jj"].astype(np.int64), model["ii"].astype(np.int64); N = len(jj); flat = jj * NX + ii; has = model["model"] > 0; land = np.load(a.land)["land"].ravel(); landM = land[flat]
where = np.full(NA, -1, np.int64); where[flat] = np.arange(N)
print(f"{T} hours {times[0]} .. {times[-1]}; {L} series; {P} control points; cells with a model {int(has.sum())}, of them on land {int((has & landM).sum())}", flush=True)

# gauges
gid = [str(s) for s in q["gauge_station_id"]]; gj, gi = q["gauge_best_j"].astype(int), q["gauge_best_i"].astype(int); isc = q["gauge_is_control_point"].astype(bool); obs = q["gauge_observed"].astype(np.float64); fc = q["gauge_forecast"].astype(np.float64)
idx = where[gj * NX + gi]; okg = (idx >= 0) & has[np.maximum(idx, 0)]; bed = -h[gj, gi].astype(np.float64); lev = np.full((L, T, len(gid)), np.nan); rows = []
for k in range(L):
    p = np.zeros((T, len(gid)), np.float32)
    if okg.any():
        v = np.nan_to_num(predict(model, X[k], idx[okg])); v[v <= wet] = 0; p[:, okg] = v
    lev[k] = np.where(p > 0, p + bed[None, :], bed[None, :])
for n in range(len(gid)):
    m = np.isfinite(obs[:, n])
    for k in range(L):
        r = {"station_id": gid[n], "control_point": bool(isc[n]), "cell_has_a_mapping_model": bool(okg[n]), "bed_level_m": bed[n], "series": names[k], "observed_hours": int(m.sum()),
             "observed_peak_m": float(np.nanmax(obs[:, n])), "observed_range_m": float(np.nanmax(obs[:, n]) - np.nanmin(obs[:, n])),
             "rmse_m | map": float(np.sqrt(np.mean((lev[k, m, n] - obs[m, n]) ** 2))), "peak_minus_observed_m | map": float(lev[k, :, n].max() - np.nanmax(obs[:, n]))}
        if k > 0:                                                         # the forecast of the water-level model at the gauge itself, same lead
            f = fc[k - 1, :, n]; mf = m & np.isfinite(f); r["rmse_m | forecast at the gauge"] = float(np.sqrt(np.mean((f[mf] - obs[mf, n]) ** 2))) if mf.sum() >= 24 else np.nan
            r["peak_minus_observed_m | forecast at the gauge"] = float(np.nanmax(f) - np.nanmax(obs[:, n])) if mf.sum() >= 24 else np.nan
            r["rmse_m | map against the map of observed levels"] = float(np.sqrt(np.mean((lev[k, :, n] - lev[0, :, n]) ** 2)))
        rows.append(r)
G = pd.DataFrame(rows); G.to_csv(out / "gauges.csv", index=False)
np.savez_compressed(out / "gauge_series.npz", times=np.asarray(times.astype(str)), station_id=np.array(gid), control_point=isc, cell_has_a_mapping_model=okg, bed=bed, observed=obs, forecast_at_the_gauge=fc, series=np.array(names), level_of_the_map=lev)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); S = G[G.cell_has_a_mapping_model]
print("median over the gauges on a cell with a mapping model (m):"); print(S.groupby(["control_point", "series"])[[c for c in G.columns if c.startswith("rmse")]].median().round(3).to_string(), flush=True)
print("gauges:", S[S.series == "observed"].groupby("control_point").size().to_dict(), f"{time.time() - t00:.0f} s", flush=True)

# maps
pk = np.full((L, NA), np.nan, np.float32); arP = np.zeros((L, T, len(THR))); seh = np.zeros((L, T, 3)); nseh = np.zeros(3)
for s0 in range(0, N, a.chunk):
    sl = slice(s0, min(s0 + a.chunk, N)); ix = np.arange(sl.start, sl.stop); hm = has[sl]; lm = landM[sl] & hm; wm = ~landM[sl] & hm; p0 = None
    nseh += [hm.sum(), lm.sum(), wm.sum()]
    for k in range(L):
        p = np.nan_to_num(predict(model, X[k], ix)); p[p <= wet] = 0; p[:, ~hm] = 0; pk[k, flat[sl]] = np.where(hm, p.max(0), np.nan); arP[k] += np.stack([(p[:, lm] > th).sum(1) / 100 for th in THR], 1)
        if k == 0:
            p0 = p
        else:
            e2 = (p - p0).astype(np.float64) ** 2; seh[k, :, 0] += e2[:, hm].sum(1); seh[k, :, 1] += e2[:, lm].sum(1); seh[k, :, 2] += e2[:, wm].sum(1)
    if s0 % (a.chunk * 5) == 0:
        print(f"  cells {sl.stop} of {N}, {time.time() - t00:.0f} s", flush=True)
print(f"mapping model applied, {time.time() - t00:.0f} s", flush=True)
hasA = np.zeros(NA, bool); hasA[flat] = has; groups = {"entire area (land and water)": hasA, "land": hasA & land, "water": hasA & ~land}; rows = []; y = pk[0]
for gi_, (gname, m) in enumerate(groups.items()):
    for k in range(L):
        p = pk[k, m].astype(np.float64); r = {"group": gname, "cells": "cells with a mapping model", "area_km2": int(m.sum()) / 100, "hours": T, "series": names[k], "averaged_flood_peak_m": float(p.mean())}
        if k > 0:
            d = p - y[m].astype(np.float64); r["peak_rmse_from_the_map_of_observed_levels_m"] = float(np.sqrt((d ** 2).mean())); r["peak_mean_difference_m"] = float(d.mean()); r["rmse_every_hour_m"] = float(np.sqrt(seh[k, :, gi_].sum() / (nseh[gi_] * T)))
        for th in THR:
            A, B = y[m] > th, pk[k, m] > th; r[f"peak_above_{th}m_km2"] = B.sum() / 100; r[f"peak_above_{th}m_also_in_the_map_of_observed_levels_km2"] = (A & B).sum() / 100
        rows.append(r)
M = pd.DataFrame(rows); M.to_csv(out / "metrics.csv", index=False); print(M[["group", "series", "area_km2", "averaged_flood_peak_m", "peak_rmse_from_the_map_of_observed_levels_m", "rmse_every_hour_m", "peak_above_0.5m_km2", "peak_above_0.5m_also_in_the_map_of_observed_levels_km2", "peak_above_1.0m_km2"]].round(3).to_string())
H = pd.DataFrame({"time": times})
for k in range(L):
    for i_, th in enumerate(THR):
        H[f"land_above_{th}m_km2 | {names[k]}"] = arP[k, :, i_]
    if k > 0:
        for gi_, gname in enumerate(("entire", "land", "water")):
            H[f"rmse_from_the_map_of_observed_levels_m | {gname} | {names[k]}"] = np.sqrt(seh[k, :, gi_] / nseh[gi_])
H.to_csv(out / "hourly.csv", index=False)
np.savez_compressed(out / "peaks.npz", series=np.array(names), peak=pk.reshape(L, NY, NX).astype(np.float16), land=land.reshape(NY, NX), has_a_mapping_model=hasA.reshape(NY, NX))
print("->", out, f"{time.time() - t00:.0f} s")
