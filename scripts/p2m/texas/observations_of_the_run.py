"""Flood map, Texas100m: hourly observations of the gauges of a domain during a numerical run, and whether the LSTM forecasts them now.

The same file as observations_of_the_runs.py of Galveston100m writes, for any domain and any number of runs.
Input : --dataset DIR (stations.csv, time.npy, values.npy), --forecast forecast.csv of a recent forecast (status per station),
        --domain, --run NAME "FIRST HOUR" HOURS (may be repeated)
Output: --out NPZ (new): source, station_id, name, lat, lon, datum, status, domains, and obs_<run> [stations, hours] with time_<run> (text)
Usage : python observations_of_the_run.py --dataset DIR --forecast FILE --domain Texas100m --run Harvey "2017-08-23 01:00" 264 --out FILE
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--dataset", required=True); ap.add_argument("--forecast", required=True); ap.add_argument("--domain", required=True)
ap.add_argument("--run", nargs=3, action="append", required=True, metavar=("NAME", "FIRST", "HOURS")); ap.add_argument("--out", required=True); a = ap.parse_args()
assert not Path(a.out).exists(); D = Path(a.dataset); st = pd.read_csv(D / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(D / "time.npy")); v = np.load(D / "values.npy", mmap_mode="r")
print("values", v.shape, "stations", len(st)); orient = v.shape[0] == len(st)
fc = pd.read_csv(a.forecast, dtype={"station_id": str}).set_index(["source", "station_id"]); g = st[st.domains.astype(str).str.contains(a.domain)].copy()
g["status"] = [fc.status.get((s, i), "not in the forecast") for s, i in zip(g.source, g.station_id)]; out = {c: g[c].to_numpy(str) for c in ("source", "station_id", "name", "datum", "status", "domains")}
out["lat"] = g.lat.to_numpy(float); out["lon"] = g.lon.to_numpy(float); rows = g.index.to_numpy()
for r, t0, n in a.run:
    n = int(n); i0 = int(tm.get_indexer([pd.Timestamp(t0)])[0]); assert i0 >= 0
    x = np.asarray(v[rows, i0:i0 + n] if orient else v[i0:i0 + n, rows].T, np.float32); out[f"obs_{r}"] = x; out[f"time_{r}"] = tm[i0:i0 + n].strftime("%Y-%m-%d %H:%M:%S").to_numpy(str)
    print(r, x.shape, tm[i0], "to", tm[i0 + n - 1], "stations with at least 100 observed hours:", int((np.isfinite(x).sum(1) >= 100).sum()))
np.savez_compressed(a.out, **out); print(len(g), "gauges of", a.domain, g.status.value_counts().to_dict(), g.source.value_counts().to_dict(), g.datum.value_counts().to_dict(), "->", a.out)
