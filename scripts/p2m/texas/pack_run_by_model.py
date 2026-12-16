"""Flood map, Texas100m: pack the Harvey run shared by Ziyan Lei into the layout the mapping-model programs of Galveston100m read.

The shared folder holds one file per model (hourly, values as the models wrote them):
  ROMS_<name>.nc       zeta, wetdry_mask_rho on the ocean-model part of the grid (rows 0-3547, columns 1279-3799 of the full grid)
  WRFHydro_<name>.nc   sfcheadsubrt (mm) on the full grid (3700 x 3800)
both with lat, lon (one value per row / column), h (bed, positive down) and domain_mask (1 = cell of the ocean model).
The total water depth of a cell is put together as in the runs of Galveston100m:
  cell of the ocean model   zeta + h (a dry cell keeps about 0.1 m, as the ocean model leaves it)
  cell of the land model    sfcheadsubrt / 1000
so the water level is depth - h. The hours both files hold are kept. The files are only read. Written, all new:
  depth_<run>.npy   float32 [hours, y, x]
  info_<run>.npz    times (text), deepest and shallowest depth and number of hours deeper than --wet of every cell, and the depth
                    in a window of --radius cells around every gauge (window [hours, gauges, 2r+1, 2r+1], with their h)
  grid.npz          h, lon, lat [y, x], mask_rho (1 = cell of the ocean model), lat_1d, lon_1d
  gauges_cells.csv  the gauges of --table that lie in the grid, with their cell (i_xi column, j_eta row, zero-based), its model and h
Input : --src DIR, --name NAME of the files, --run NAME, --table CSV (source, station_id, name, lat, lon, station_datum, to_navd88_add_m)
Usage : python pack_run_by_model.py --src /work/zlei2/share/P2M --name Harvey_Exp1_fully_coupled --run Harvey --table gauges.csv --out DIR
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--name", required=True); ap.add_argument("--run", required=True); ap.add_argument("--table", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--radius", type=int, default=5); ap.add_argument("--wet", type=float, default=0.05); ap.add_argument("--max-hours", type=int, help="for a test")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    fa, fi, fg, ft = out / f"depth_{a.run}.npy", out / f"info_{a.run}.npz", out / "grid.npz", out / "gauges_cells.csv"; assert not any(f.exists() for f in (fa, fi, fg, ft)), f"{a.run} is packed already in {out}"
    r = netCDF4.Dataset(Path(a.src) / f"ROMS_{a.name}.nc"); r.set_auto_maskandscale(False); w = netCDF4.Dataset(Path(a.src) / f"WRFHydro_{a.name}.nc"); w.set_auto_maskandscale(False)
    lat, lon = np.asarray(w["lat"][:]), np.asarray(w["lon"][:]); h = np.asarray(w["h"][:], np.float32); mask = np.asarray(w["domain_mask"][:]).astype(np.int8); NY, NX = h.shape
    lr, lo = np.asarray(r["lat"][:]), np.asarray(r["lon"][:]); j0 = int(np.abs(lat - lr[0]).argmin()); i0 = int(np.abs(lon - lo[0]).argmin()); ny, nx = len(lr), len(lo)
    assert np.array_equal(lat[j0:j0 + ny], lr) and np.array_equal(lon[i0:i0 + nx], lo), "the ocean-model part does not lie on the full grid"
    hr = np.asarray(r["h"][:], np.float32); oc = np.asarray(r["domain_mask"][:]) == 1; assert np.array_equal(hr, h[j0:j0 + ny, i0:i0 + nx]) and np.array_equal(oc, mask[j0:j0 + ny, i0:i0 + nx] == 1)
    assert int(mask.sum()) == int(oc.sum()), "cells of the ocean model outside its part of the grid"
    assert r["time"].units == w["time"].units; tr, tw = np.asarray(r["time"][:]), np.asarray(w["time"][:]); hours = np.intersect1d(tr, tw)[:a.max_hours]; kr = np.searchsorted(tr, hours); kw = np.searchsorted(tw, hours); T = len(hours)
    when = pd.Timestamp(r["time"].units.split("since ")[1]) + pd.to_timedelta(hours, unit="h"); times = [f"{t:%Y-%m-%d %H:%M:%S}" for t in when]; assert (np.diff(hours) == 1).all(), "the hours are not consecutive"
    print(f"{a.run}: grid {NY} x {NX}, ocean-model part rows {j0}-{j0 + ny - 1}, columns {i0}-{i0 + nx - 1} ({int(oc.sum())} cells of the ocean model); {T} hours, {times[0]} to {times[-1]}", flush=True)
    st = pd.read_csv(a.table, dtype={"station_id": str}); jn = np.abs(lat[None, :] - st.lat.to_numpy()[:, None]).argmin(1); inn = np.abs(lon[None, :] - st.lon.to_numpy()[:, None]).argmin(1)
    inside = (st.lat.to_numpy() >= lat[0]) & (st.lat.to_numpy() <= lat[-1]) & (st.lon.to_numpy() >= lon[0]) & (st.lon.to_numpy() <= lon[-1]); print(f"gauges of the table {len(st)}, in the grid {int(inside.sum())}; outside: {st.station_id[~inside].tolist()}")
    st["i_xi"], st["j_eta"] = inn, jn; st["cell_model"] = np.where(mask[jn, inn] == 1, "ROMS", "WRF-Hydro"); st["h_cell_m"] = h[jn, inn].round(2); st = st[inside].reset_index(drop=True)
    st[["source", "station_id", "name", "lat", "lon", "i_xi", "j_eta", "cell_model", "h_cell_m", "station_datum", "to_navd88_add_m"]].to_csv(ft, index=False)
    lon2, lat2 = np.meshgrid(lon, lat); np.savez_compressed(fg, h=h, lon=lon2, lat=lat2, mask_rho=mask, lat_1d=lat, lon_1d=lon)
    rr = a.radius; ww = np.arange(-rr, rr + 1); JW = np.clip(st.j_eta.to_numpy(int)[:, None, None] + ww[None, :, None], 0, NY - 1); IW = np.clip(st.i_xi.to_numpy(int)[:, None, None] + ww[None, None, :], 0, NX - 1)
    mm = np.lib.format.open_memmap(fa, "w+", np.float32, (T, NY, NX)); win = np.empty((T, len(st), 2 * rr + 1, 2 * rr + 1), np.float32)
    dmax = np.full((NY, NX), -np.inf, np.float32); dmin = np.full((NY, NX), np.inf, np.float32); nwet = np.zeros((NY, NX), np.int32); nnan = 0; ndry = 0; ndry_deep = 0; land_in_ocean = 0
    for k in range(T):
        x = np.asarray(w["sfcheadsubrt"][kw[k]], np.float32) / np.float32(1000.0); z = np.asarray(r["zeta"][kr[k]], np.float32); wd = np.asarray(r["wetdry_mask_rho"][kr[k]])
        d = z + hr; dry = oc & (wd == 0); ndry += int(dry.sum()); ndry_deep += int((d[dry] > 0.11).sum()); sub = x[j0:j0 + ny, i0:i0 + nx]; land_in_ocean += int((sub[oc] > 0.11).sum()); sub[oc] = d[oc]
        bad = ~np.isfinite(x); nnan += int(bad.sum()); mm[k] = x; win[k] = x[JW, IW]
        np.maximum(dmax, x, out=dmax); np.minimum(dmin, x, out=dmin); nwet += x > a.wet
        if k % 24 == 0:
            print(f"  {times[k]}: ocean cells dry {int(dry.sum())}, land cells deeper than 0.11 m {int(((x > 0.11) & (mask == 0)).sum())}, {time.time() - t0:.0f} s", flush=True)
    mm.flush(); del mm
    np.savez_compressed(fi, times=np.array(times), dmax=dmax, dmin=dmin, hours_flooded=nwet, wet=a.wet, window=win, window_h=h[JW, IW].astype(np.float32),
                        station_id=st.station_id.to_numpy(str), source=st.source.to_numpy(str), j_eta=st.j_eta.to_numpy(int), i_xi=st.i_xi.to_numpy(int), radius=rr)
    print(f"{a.run}: {T} hours from {times[0]} to {times[-1]}, values not finite {nnan}; dry values of ocean cells {ndry}, of them deeper than 0.11 m {ndry_deep}; values of the land file deeper than 0.11 m on ocean cells (not used) {land_in_ocean}")
    print(f"cells deeper than {a.wet} m at some hour {int((nwet > 0).sum())}, in every hour {int((nwet == T).sum())}; deeper than 0.11 m at some hour: ocean model {int(((dmax > 0.11) & (mask == 1)).sum())}, land model {int(((dmax > 0.11) & (mask == 0)).sum())}; {time.time() - t0:.0f} s -> {out}")


if __name__ == "__main__":
    main()
