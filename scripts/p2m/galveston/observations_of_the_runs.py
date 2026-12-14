"""Flood map, Galveston100m: hourly observations of the gauges of the domain during the Harvey and Nicholas runs, and whether the LSTM forecasts them now.

Input : --dataset DIR (stations.csv, time.npy, values.npy), --forecast forecast.csv of the latest forecast (status per station)
Output: --out NPZ: source, station_id, name, lat, lon, datum, status, and obs_<run> [stations, hours] with time_<run> (text)
Usage : python observations_of_the_runs.py --dataset DIR --forecast FILE --out FILE
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

RUNS = {"Harvey": ("2017-08-01 00:00", 1440), "Nicholas": ("2021-09-01 00:00", 720)}
ap = argparse.ArgumentParser(); ap.add_argument("--dataset", required=True); ap.add_argument("--forecast", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
assert not Path(a.out).exists(); D = Path(a.dataset); st = pd.read_csv(D / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(D / "time.npy")); v = np.load(D / "values.npy", mmap_mode="r")
print("values", v.shape, "stations", len(st)); orient = v.shape[0] == len(st)
fc = pd.read_csv(a.forecast, dtype={"station_id": str}).set_index(["source", "station_id"]); g = st[st.domains.str.contains("Galveston100m")].copy()
g["status"] = [fc.status.get((s, i), "not in the forecast") for s, i in zip(g.source, g.station_id)]; out = {c: g[c].to_numpy(str) for c in ("source", "station_id", "name", "datum", "status", "domains")}
out["lat"] = g.lat.to_numpy(float); out["lon"] = g.lon.to_numpy(float); rows = g.index.to_numpy()
for r, (t0, n) in RUNS.items():
    i0 = int(tm.get_indexer([pd.Timestamp(t0)])[0]); assert i0 >= 0
    x = np.asarray(v[rows, i0:i0 + n] if orient else v[i0:i0 + n, rows].T, np.float32); out[f"obs_{r}"] = x; out[f"time_{r}"] = tm[i0:i0 + n].strftime("%Y-%m-%d %H:%M:%S").to_numpy(str)
    print(r, x.shape, "stations with at least 200 observed hours:", int((np.isfinite(x).sum(1) >= 200).sum()))
np.savez_compressed(a.out, **out); print(g.status.value_counts().to_dict(), "->", a.out)
