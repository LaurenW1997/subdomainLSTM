"""Marsh half: the gauge-storms with an observed largest depth above 1.2 m, and features of each peak (how high, how fast the rise,
how long, whether it is the highest of the gauge in the training years, the fitted peak and its lag, the real-time gauges around).
Run on sv7, read only; the table goes to standard output. marsh_core_missed_look.py joins it with sites.csv of
marsh_left_out_storms.py and compares the gauge-storms the map misses with the ones it gets.
Input : p2m/marsh_left_out_v2_levels.npz (marsh_left_out_storms.py --save-levels), p2m/marsh_v9/model.npz, data/dataset_v6
Usage : python marsh_core_features.py > features.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

R = Path("/data/ywan245/subdomainLSTM"); z = np.load(R / "p2m/marsh_left_out_v2_levels.npz"); m = np.load(R / "p2m/marsh_v9/model.npz"); ds = R / "data/dataset_v6"
storms = [str(s) for s in z["storms"]]; site = [str(s) for s in z["site"]]; surf = z["marsh_surface"].astype(float); norm = z["normal_level"].astype(float); lat, lon = z["lat"], z["lon"]; S = len(site)
print("keys:", [k for k in z.files if not k[-1].isdigit()], [k for k in z.files if k.endswith("_0")], file=sys.stderr)
st = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); row = {(s, i): k for k, (s, i) in enumerate(zip(st.source, st.station_id))}
keys = list(zip(m["input_source"], m["input_station"])); rin = [row[k] for k in keys]; rs = [row[("CRMS", i)] for i in site]; tr = [str(x) for x in m["train"]]; i0, i1 = (int(tm.get_indexer([pd.Timestamp(x)])[0]) for x in tr[:2])
X = np.asarray(vals[rin, i0:i1], np.float64).T; Y = np.asarray(vals[rs, i0:i1], np.float64).T; tt = tm[i0:i1]
with np.errstate(all="ignore"):
    xn = np.nanmedian(X, 0)                                                # normal level of every real-time gauge (training years)
ilat = np.array([st.lat[r] for r in rin]); ilon = np.array([st.lon[r] for r in rin]); dist = np.hypot((lon[:, None] - ilon[None, :]) * np.cos(np.deg2rad(29.7)) * 111.2, (lat[:, None] - ilat[None, :]) * 111.2); near = np.argsort(dist, 1)
rows = []
for j, k in enumerate(storms):
    hrs = pd.DatetimeIndex(z[f"hours_{j}"]); obs = z[f"observed_{j}"].astype(float); fit = z[f"level_forecast_{j}"].astype(float); fit0 = z[f"level_observed_{j}"].astype(float)
    a, b = int(tm.get_indexer([hrs[0]])[0]), int(tm.get_indexer([hrs[-1]])[0]) + 1; Xs = np.asarray(vals[rin, a:b], np.float64).T                     # the real-time gauges in the storm hours
    with np.errstate(all="ignore"):
        xpk = np.nanmax(Xs, 0) - xn; xcov = np.isfinite(Xs).mean(0)
    out = (tt < hrs[0] - pd.Timedelta("7D")) | (tt > hrs[-1] + pd.Timedelta("7D")) if hrs[0] < tt[-1] else np.ones(len(tt), bool)
    for s in range(S):
        o, f = obs[:, s], fit[:, s]
        if not (np.isfinite(o).mean() >= 0.6 and np.isfinite(f).any() and np.isfinite(surf[s])):
            continue
        io = int(np.nanargmax(o)); Lo = o[io]
        if Lo - surf[s] <= 1.2:
            continue
        jf = int(np.nanargmax(f)); Lf = f[jf]; before = o[max(io - 6, 0)]; prior = np.nanmax(Y[out, s]) if np.isfinite(Y[out, s]).any() else np.nan
        with np.errstate(all="ignore"):
            p99 = np.nanpercentile(Y[out, s], 99.9) if np.isfinite(Y[out, s]).any() else np.nan
        n3 = near[s, :3]; okn = xcov[n3] > 0.6; n8 = near[s, :8]; ok8 = xcov[n8] > 0.6
        rows.append({"storm": k, "site": site[s], "lat": lat[s], "lon": lon[s], "observed_largest_depth_m": Lo - surf[s], "fitted_largest_depth_m": Lf - surf[s], "fitted_lead0_largest_depth_m": np.nanmax(fit0[:, s]) - surf[s],
                     "fitted_at_the_observed_peak_m": f[io] - surf[s], "lag_of_the_fitted_peak_h": (hrs[jf] - hrs[io]) / pd.Timedelta("1h"), "peak_above_normal_m": Lo - norm[s], "rise_in_6h_before_the_peak_m": Lo - before if np.isfinite(before) else np.nan,
                     "hours_within_0.3m_of_the_peak": int((o > Lo - 0.3).sum()), "peak_above_the_highest_of_the_other_training_hours_m": Lo - prior, "peak_above_the_99.9th_percentile_m": Lo - p99,
                     "km_to_the_nearest_real_time_gauge": dist[s, near[s, 0]], "peak_above_normal_highest_of_3_nearest_real_time_m": np.nanmax(xpk[n3][okn]) if okn.any() else np.nan, "peak_above_normal_highest_of_8_nearest_real_time_m": np.nanmax(xpk[n8][ok8]) if ok8.any() else np.nan,
                     "real_time_gauges_with_data_of_8_nearest": int(ok8.sum()), "marsh_surface_m": surf[s], "normal_level_above_the_surface_m": norm[s] - surf[s]})
pd.DataFrame(rows).to_csv(sys.stdout, index=False, float_format="%.4f")
