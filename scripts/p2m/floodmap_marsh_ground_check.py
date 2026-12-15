"""Check of floodmap_cycle.py --marsh-ground-below: a map made by the new program against the map of the same forecast made by
the program in use (floodmap_cycle_v17.py on sv7).

  --same      the new map was made without the option: every variable must be the same
  otherwise   the new map was made with --marsh-ground-below M: the source of the cells near the marsh gauges with ground of M
              or more must have gone from 1 (marsh level) to 2 (mapping model) or 0 (no mapping model there), their depth must
              be the depth of the mapping model of the map in use, and nothing else may change (cells in a trench of the
              terrain take the median of the land around them, so a few of them next to a changed cell change too)
Input : --new floodmap.nc, --old floodmap.nc, --grid DIR (grid of the runs, for the ground), --code DIR (mapping_fit.py)
Output: printed
"""
import argparse, sys
from pathlib import Path

import netCDF4
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("--new", required=True); ap.add_argument("--old", required=True); ap.add_argument("--grid", required=True); ap.add_argument("--code", required=True); ap.add_argument("--below", type=float, default=1.0); ap.add_argument("--same", action="store_true")
ap.add_argument("--box", nargs=4, type=float, default=[-89.85, -89.50, 30.25, 30.60]); a = ap.parse_args(); sys.path.insert(0, a.code)
from mapping_fit import grid  # noqa: E402
n, o = netCDF4.Dataset(a.new), netCDF4.Dataset(a.old); f = lambda d, v: np.ma.filled(d[v][:].astype(np.float32), np.nan); sn, so = np.asarray(n["source"][:]), np.asarray(o["source"][:]); print("forecast time", n.forecast_time_utc, "|", a.new)


def differ(x, y, m=None):
    b = (np.isfinite(x) != np.isfinite(y)) | (np.nan_to_num(np.abs(x - y)) > 0.011); b = b if m is None else b & m; return int(b.any(0).sum()) if x.ndim == 3 else int(b.sum())


if a.same:
    for v in ("depth", "depth_mapping_model", "water_level"):
        x, y = f(n, v), f(o, v); print(f"  {v}: cells that differ {differ(x, y)}; largest difference {float(np.nanmax(np.abs(x - y))):.3f} m")
    print("  source: cells that differ", int((sn != so).sum())); sys.exit(0)
h, roms, lat, lon = grid(Path(a.grid)); ground = -h; zone = so == 1; high = zone & (ground >= a.below); dn, do, mo = f(n, "depth"), f(o, "depth"), f(o, "depth_mapping_model"); tr = np.asarray(n["terrain_trench"][:]) == 1
print(f"  marsh level in the map in use: {zone.sum() / 100:.0f} km2; of it ground of {a.below} m or more: {high.sum() / 100:.0f} km2 -> source now 2 (mapping model): {(high & (sn == 2)).sum() / 100:.0f} km2, 0 (no map): {(high & (sn == 0)).sum() / 100:.0f} km2, other: {int((high & ~np.isin(sn, [0, 2])).sum())} cells")
print(f"  source changed anywhere else: {int(((sn != so) & ~high).sum())} cells; marsh level now: {(sn == 1).sum() / 100:.0f} km2")
print(f"  changed cells: depth differs from the mapping model of the map in use at {differ(dn, mo, high & ~tr)} cells (trench cells apart: {int((high & tr).sum())})")
print(f"  other cells: depth differs at {differ(dn, do, ~high & ~tr)} cells that are not in a trench and at {differ(dn, do, ~high & tr)} trench cells; water level differs at {differ(f(n, 'water_level'), f(o, 'water_level'))} cells")
box = np.zeros(ground.shape, bool); box[np.ix_((lat >= a.box[2]) & (lat <= a.box[3]), (lon >= a.box[0]) & (lon <= a.box[1]))] = True
for L in (0, 3, 6):
    print(f"  lead {L} h: land deeper than 0.3 m {np.nansum(do[L] > 0.3) / 100:,.0f} -> {np.nansum(dn[L] > 0.3) / 100:,.0f} km2; on the changed cells {np.nansum(do[L][high] > 0.3) / 100:.0f} -> {np.nansum(dn[L][high] > 0.3) / 100:.0f} km2; lower Pearl River block {np.nansum(do[L][high & box] > 0.3) / 100:.0f} -> {np.nansum(dn[L][high & box] > 0.3) / 100:.0f} km2")
