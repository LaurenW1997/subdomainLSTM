"""Flood map, Galveston100m: the input series of the mapping model from forecasts of the water-level model, for a storm
without a run of the numerical model.

For every valid hour within --window hours of --landfall:
  observed   observed level of the control point (as inputs_packed.py: + conversion to NAVD88 + offset of the control point, the
             mean of model minus observed in the training storm; gaps filled by linear interpolation in time; not below the bed
             level of the control point where one is given)
  lead_<h>h  the forecast for that hour issued h hours before (h = 1 .. 6), treated the same way
and, for every gauge of --gauges (control point or not), the observation + offset and the forecast of every lead at the gauge
itself (not gap-filled), for the check of the map.
Input : --forecasts NPZ (forecast_inputs.py: t0, forecast [issue, lead, gauge], valid, observed [valid, gauge], station_id),
        --gauges DIR (controls_used.csv of all the gauges with a cell), --kept FILE (station ids of the control points of the model)
Output: --out NPZ (new): times [T], series [7], input [7, T, control points], filled_hours [7, control points], station_id (control
        points, in the order of the model), gauge_station_id, gauge_best_j, gauge_best_i, gauge_is_control_point,
        gauge_observed [T, gauges], gauge_forecast [6, T, gauges]
Usage : python forecast_inputs_for_the_map.py --forecasts FILE --gauges DIR --kept FILE --landfall 2024-07-08T09:00 --out FILE
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--forecasts", required=True); ap.add_argument("--gauges", required=True); ap.add_argument("--kept", required=True)
ap.add_argument("--landfall", required=True); ap.add_argument("--window", type=int, default=120); ap.add_argument("--out", required=True); a = ap.parse_args(); assert not Path(a.out).exists(), f"{a.out} exists"
z = np.load(a.forecasts); U = pd.read_csv(Path(a.gauges) / "controls_used.csv", dtype={"station_id": str}); assert list(U.station_id) == [str(s) for s in z["station_id"]]
kept = set(Path(a.kept).read_text().split()); isc = U.station_id.isin(kept).to_numpy(); assert isc.sum() == len(kept)
valid = pd.DatetimeIndex(z["valid"]); t0 = pd.DatetimeIndex(z["t0"]); F = z["forecast"].astype(np.float64); O = z["observed"].astype(np.float64); H = F.shape[1]
w = np.where(np.asarray(abs((valid - pd.Timestamp(a.landfall)) / pd.Timedelta(hours=1)) <= a.window))[0]; T = len(w); times = valid[w]
off = (U.to_navd88_add_m.fillna(0) + U.best_bias_m).to_numpy(float)[None, :]; bed = U.bed_level_m.to_numpy(float) if "bed_level_m" in U else np.full(len(U), np.nan)
obs = O[w] + off; fc = np.full((H, T, len(U)), np.nan)
for h in range(1, H + 1):                                                 # the forecast for the valid hour t issued at t - h
    k = t0.get_indexer(times - pd.Timedelta(hours=h)); assert (k >= 0).all(), f"no issue time {h} h before some valid hour"; fc[h - 1] = F[k, h - 1] + off
series = ["observed"] + [f"lead_{h}h" for h in range(1, H + 1)]; raw = np.concatenate([obs[None], fc])[:, :, isc]; X = raw.copy(); filled = (~np.isfinite(raw)).sum(1); t = np.arange(T); bc = bed[isc]
for s in range(len(series)):
    for k in range(X.shape[2]):
        ok = np.isfinite(raw[s, :, k]); assert ok.sum() >= 24, f"{series[s]}: {U.station_id[isc].iloc[k]} has fewer than 24 hours"; X[s, :, k] = np.interp(t, t[ok], raw[s, ok, k])
X = np.where(np.isfinite(bc)[None, None, :], np.maximum(X, np.nan_to_num(bc, nan=-1e9)[None, None, :]), X)
np.savez_compressed(a.out, times=np.asarray(times.strftime("%Y-%m-%d %H:%M"), dtype=str), series=np.array(series), input=X, filled_hours=filled, station_id=U.station_id[isc].to_numpy(str),
                    gauge_station_id=U.station_id.to_numpy(str), gauge_best_j=U.best_j.to_numpy(int), gauge_best_i=U.best_i.to_numpy(int), gauge_is_control_point=isc, gauge_observed=obs, gauge_forecast=fc)
print(f"{T} valid hours {times[0]} .. {times[-1]}; {int(isc.sum())} control points of {len(U)} gauges; hours filled per series (sum over control points): " + ", ".join(f"{n} {int(v)}" for n, v in zip(series, filled.sum(1))))
for h in (1, 3, 6):
    e = X[h] - X[0]; print(f"  lead {h} h: input minus observed input at the control points, RMSE {np.sqrt((e ** 2).mean()):.3f} m, largest {np.abs(e).max():.2f} m")
print("->", a.out)
