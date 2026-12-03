"""Atchafalaya floodway in real time: the scored forecasts of the trial at the gauges of the floodway (read only).

Runs on the server with the script on standard input. For every scheduled or backfilled forecast time that has been scored
(floodmap_trial/verify/<time>/verification.csv) and every gauge of the floodway (floodway_zone.py): the forecast of the
water-level model at the gauge against the level observed afterwards, and the level the other gauges give at the place of the
gauge when it is left out (weight 1 / distance^2, distance at least 0.5 km, at least 5 of the others with a forecast), which is
what a cell of the floodway between the gauges gets.
Output: CSV on standard output (one row per forecast time, lead and gauge); a summary on standard error
Usage : ssh SERVER "cd /data/ywan245/subdomainLSTM && venv/bin/python -" < floodway_real_time_check.py > FILE.csv
"""
import glob
import sys

import numpy as np
import pandas as pd

T = "/data/ywan245/subdomainLSTM/floodmap_trial/"; Z = np.load("/data/ywan245/subdomainLSTM/p2m/floodway_v1/floodway_south_of_30N.npz", allow_pickle=True)
ids = [str(x) for x in Z["gauge_id"]]; names = [str(x) for x in Z["gauge_name"]]; la, lo = Z["gauge_lat"].astype(float), Z["gauge_lon"].astype(float)
d = np.hypot((la[:, None] - la[None, :]) * 110.9, (lo[:, None] - lo[None, :]) * 96.3); w = 1 / np.maximum(d, 0.5) ** 2; np.fill_diagonal(w, 0.0); rows = []
for f in sorted(glob.glob(T + "verify/2026*/verification.csv")):
    c = f.split("/")[-2]
    if len(c) != 11:                                                           # a second scoring of the same forecast time
        continue
    v = pd.read_csv(f, dtype={"station_id": str}); v = v[v.station_id.isin(ids)].set_index("station_id")
    for L in range(1, 7):
        fc = np.array([v[f"fcst_{L}h_m"].get(i, np.nan) for i in ids], float); ob = np.array([v[f"obs_{L}h_m"].get(i, np.nan) for i in ids], float)
        for k, n in enumerate(names):
            ok = np.isfinite(fc) & (w[k] > 0); est = (w[k, ok] * fc[ok]).sum() / w[k, ok].sum() if ok.sum() >= 5 else np.nan
            rows.append({"forecast_time": c, "lead_h": L, "gauge": n, "station_id": ids[k], "lat": la[k], "observed_m": ob[k], "forecast_m": fc[k], "from_the_other_gauges_m": round(float(est), 4), "other_gauges_with_a_forecast": int(ok.sum())})
e = pd.DataFrame(rows); e.to_csv(sys.stdout, index=False, lineterminator="\n"); rm = lambda x: float(np.sqrt(np.nanmean(x ** 2)))
print("forecast times scored:", e.forecast_time.nunique(), e.forecast_time.min(), "to", e.forecast_time.max(), file=sys.stderr)
for n in names:
    s = e[(e.gauge == n) & (e.lead_h == 6) & e.observed_m.notna()]; print(f"{n:18s} 6 h ahead, {len(s)} values: own forecast RMSE {rm((s.forecast_m - s.observed_m).to_numpy()):.3f} m; left out {rm((s.from_the_other_gauges_m - s.observed_m).to_numpy()):.2f} m, mean {np.nanmean(s.from_the_other_gauges_m - s.observed_m):+.2f} m", file=sys.stderr)
