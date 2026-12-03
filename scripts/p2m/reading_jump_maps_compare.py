"""Flood map trial: the scheduled maps against the same maps remade with the gauges marked by the jump check left out (read only).

For every forecast time in --checked (maps of floodmap_cycle.py made from the copy of forecast.csv of reading_jump_check.py) that
also has a map in --scheduled (the scheduled map, or, where the scheduled map was made by an earlier program, the map remade by
the present program from the forecast.csv as it was, so that the two differ in the marked gauges only): per lead, the level of the marsh half at the marsh gauges (marsh_sites.csv), the depth on the
grid (floodmap.nc) and the area deeper than 0.3 m.
Runs on the server with the script on standard input; CSV on standard output, one row per forecast time and lead.
Usage : ssh SERVER "cd /data/ywan245/subdomainLSTM && venv/bin/python - --scheduled DIR --checked DIR" < reading_jump_maps_compare.py > FILE.csv
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ap = argparse.ArgumentParser(); ap.add_argument("--scheduled", required=True); ap.add_argument("--checked", required=True); a = ap.parse_args(); rows = []
for d in sorted(Path(a.checked).iterdir()):
    o = Path(a.scheduled) / d.name
    if not (o / "floodmap.nc").exists():
        continue
    m0 = pd.read_csv(o / "marsh_sites.csv"); m1 = pd.read_csv(d / "marsh_sites.csv"); x0 = xr.open_dataset(o / "floodmap.nc"); x1 = xr.open_dataset(d / "floodmap.nc"); lead = [k for k in x0.depth.dims if k not in ("y", "x", "lat", "lon", "eta_rho", "xi_rho")][0] if x0.depth.ndim == 3 else None
    for L in sorted(m0.lead_h.unique()):
        e = (m1[m1.lead_h == L].set_index("site").level_m - m0[m0.lead_h == L].set_index("site").level_m).dropna(); q = e.abs()
        d0 = np.asarray(x0.depth.isel({lead: int(L)}), np.float32); d1 = np.asarray(x1.depth.isel({lead: int(L)}), np.float32); both = np.isfinite(d0) & np.isfinite(d1); dd = np.abs(d1 - d0)[both]
        rows.append({"forecast_time": d.name, "lead_h": int(L), "marsh_gauges": len(e), "level_largest_change_m": round(float(q.max()), 3), "level_median_change_m": round(float(q.median()), 3), "gauges_changed_more_than_0.05_m": int((q > 0.05).sum()), "gauges_changed_more_than_0.10_m": int((q > 0.10).sum()), "level_mean_change_m": round(float(e.mean()), 3),
                     "cells_with_a_depth_in_one_only": int((np.isfinite(d0) ^ np.isfinite(d1)).sum()), "depth_changed_more_than_0.05_m_km2": round(float((dd > 0.05).sum()) / 100, 1), "depth_changed_more_than_0.10_m_km2": round(float((dd > 0.10).sum()) / 100, 1), "depth_largest_change_m": round(float(dd.max()), 3),
                     "deeper_than_0.3_m_scheduled_km2": round(float((d0 > 0.3).sum()) / 100, 1), "deeper_than_0.3_m_gauge_left_out_km2": round(float((d1 > 0.3).sum()) / 100, 1), "deeper_than_0.1_m_scheduled_km2": round(float((d0 > 0.1).sum()) / 100, 1), "deeper_than_0.1_m_gauge_left_out_km2": round(float((d1 > 0.1).sum()) / 100, 1)})
    print(d.name, "variables", list(x0.data_vars)[:8], "depth dims", x0.depth.dims, file=sys.stderr)
pd.DataFrame(rows).to_csv(sys.stdout, index=False, lineterminator="\n")
