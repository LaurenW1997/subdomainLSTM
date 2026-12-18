"""Flood map, Galveston100m / Texas100m: the input series of the mapping model for a storm with a run of the numerical model,
with the forecasts of the water-level model added, so that the map driven by the forecast 1 to 6 h ahead can be compared with
the numerical model in the same form as the map driven by observed levels (as in Louisiana100m, Hurricane Francine).

  lead_<h>h [hours of the run, control points] = the series `observed` of --inputs (observed level moved to the level of the
              run, gaps filled, as inputs_packed.py made it) + (forecast for that hour issued h hours before - observation
              of that hour), both of the water-level model's own files, station datum.
Where a control point has no forecast or no observation for an hour, the series keeps the value of `observed` (counted).
Hours outside the forecasts keep `observed` too; the comparison only uses the hours within five days of the landfall.
Input : --inputs NPZ of inputs_packed.py (model, observed, times, station_id); --forecasts NPZ of forecast_inputs.py
        (t0, forecast [issue, lead, gauge], observed_at_valid, station_id)
Output: --out NPZ (new): every key of --inputs, lead_1h .. lead_6h, kept_observed_hours [6, control points]
Usage : python inputs_with_forecasts_packed.py --inputs FILE --forecasts FILE --landfall "2021-09-14 05:00" --out FILE
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--inputs", required=True); ap.add_argument("--forecasts", required=True); ap.add_argument("--landfall", required=True); ap.add_argument("--window", type=int, default=120)
ap.add_argument("--out", required=True); a = ap.parse_args(); assert not Path(a.out).exists(), f"{a.out} exists"
z = np.load(a.inputs, allow_pickle=True); f = np.load(a.forecasts, allow_pickle=True); times = pd.DatetimeIndex(pd.to_datetime(z["times"])); t0 = pd.DatetimeIndex(pd.to_datetime(f["t0"]))
obs = np.asarray(z["observed"], np.float64); F = np.asarray(f["forecast"], np.float64); O = np.asarray(f["observed_at_valid"], np.float64); sid = [str(s) for s in f["station_id"]]; H = F.shape[1]
col = [sid.index(str(s)) for s in z["station_id"]]                       # every control point must be a gauge of the forecasts
win = np.asarray(abs((times - pd.Timestamp(a.landfall)) / pd.Timedelta(hours=1)) <= a.window)
o = {k: z[k] for k in z.files}; kept = np.zeros((H, obs.shape[1]), int)
for h in range(1, H + 1):
    k = t0.get_indexer(times - pd.Timedelta(hours=h)); err = np.full(obs.shape, np.nan); ok = k >= 0
    err[ok] = (F[k[ok], h - 1] - O[k[ok], h - 1])[:, col]; x = np.where(np.isfinite(err), obs + err, obs); o[f"lead_{h}h"] = x; kept[h - 1] = (~np.isfinite(err) & win[:, None]).sum(0)
    e = err[win]; print(f"lead {h} h: {win.sum()} hours within {a.window} h of the landfall; error of the forecast at the control points, RMSE {np.sqrt(np.nanmean(e ** 2)):.3f} m; hours that keep the observed level: {int(kept[h - 1].sum())} of {win.sum() * obs.shape[1]} (most at one control point {int(kept[h - 1].max())})")
o["kept_observed_hours"] = kept; np.savez_compressed(a.out, **o); print(f"-> {a.out}")
