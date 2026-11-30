"""Flood map trial: for every control point the range of water level that counts as a real reading, from its own record.

One range for all control points does not work: the Mississippi River at Baton Rouge stands above 8 m NAVD88 in a flood, a
level no coastal gauge reaches. The range of a control point is its lowest observed level minus --below and its highest
observed level plus --above (hourly observations of the dataset, moved to NAVD88 with the station table); a storm may exceed
the record, hence the margin above.
Input : --dataset DIR (stations.csv, time.npy, values.npy), --controls controls_used.csv, --table config/operational_stations_grid_datum.csv
Output: --out CSV: source, station_id, name, hours, first, last, lowest_observed_navd88_m, highest_observed_navd88_m, lower_bound_navd88_m, upper_bound_navd88_m
Usage : python floodmap_control_point_bounds.py --dataset DIR --controls FILE --table FILE --out FILE
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("dataset", "controls", "table", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--below", type=float, default=1.0); ap.add_argument("--above", type=float, default=2.0); a = ap.parse_args(); assert not Path(a.out).exists(), f"{a.out} exists"
    ds = Path(a.dataset); st = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); row = {(s, i): k for k, (s, i) in enumerate(zip(st.source, st.station_id))}
    c = pd.read_csv(a.controls, dtype={"station_id": str}); tab = pd.read_csv(a.table, dtype=str, keep_default_na=False); tab = tab[tab.domain == "Louisiana100m_full"]; add = {(r.source, r.station_id): float(r.to_navd88_add_m) for r in tab.itertuples() if r.to_navd88_add_m != ""}; rows = []
    for r in c.itertuples():
        key = (r.source, r.station_id); v = np.asarray(vals[row[key]], np.float64) + add.get(key, 0.0); f = np.isfinite(v); assert f.sum() > 1000, f"{key}: too few observations"
        rows.append({"source": r.source, "station_id": r.station_id, "name": r.name, "used": bool(r.used), "hours": int(f.sum()), "first": str(tm[f][0]), "last": str(tm[f][-1]), "lowest_observed_navd88_m": round(float(v[f].min()), 3), "highest_observed_navd88_m": round(float(v[f].max()), 3),
                     "lower_bound_navd88_m": round(float(v[f].min()) - a.below, 3), "upper_bound_navd88_m": round(float(v[f].max()) + a.above, 3)})
    t = pd.DataFrame(rows); t.to_csv(a.out, index=False); pd.set_option("display.width", 250); print(t.drop(columns=["source", "first", "last"]).to_string(index=False)); print("->", a.out)


if __name__ == "__main__":
    main()
