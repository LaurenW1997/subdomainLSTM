"""Flood map, Galveston100m: pack one coupled run shared by Daoyang Bao into one array the mapping model can read fast.

The shared folder holds one file per day, Coupled_simulation_MMDD.nc, with lon(y, x), lat(y, x), h(y, x), time(t) as text and
depth(t, y, x) as double (total water depth of the cell; h is the bed, positive down, so the water level is depth - h). The
files are only read. Written, all new:
  depth_<run>.npy   float32 [hours, y, x], the depth as in the files
  info_<run>.npz    times (text), deepest and shallowest depth and number of hours deeper than --wet of every cell, and the depth
                    in a window of --radius cells around every gauge of --table (window [hours, gauges, 2r+1, 2r+1], with their h)
  grid.npz          h, lon, lat of the files and mask_rho of --grid (1 = cell of the ocean model), written once
Input : --src DIR, --run NAME, --table CSV (station_id, source, i_xi, j_eta; zero-based cell of the gauge), --grid ROMS grid file
Usage : python pack_shared_run.py --src /work/ray/share/Harvey_coupled_run --run Harvey --table gauges.csv --grid G.nc --out DIR
"""
from __future__ import annotations

import argparse
import glob
import time
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--run", required=True); ap.add_argument("--table", required=True)
    ap.add_argument("--grid", required=True); ap.add_argument("--out", required=True); ap.add_argument("--radius", type=int, default=5); ap.add_argument("--wet", type=float, default=0.05)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    fa, fi = out / f"depth_{a.run}.npy", out / f"info_{a.run}.npz"; assert not fa.exists() and not fi.exists(), f"{a.run} is packed already in {out}"
    files = sorted(glob.glob(a.src + "/Coupled_simulation_*.nc")); assert files, "no daily files"
    nt = []
    for f in files:
        d = netCDF4.Dataset(f); nt.append(len(d.dimensions["t"])); d.close()
    d = netCDF4.Dataset(files[0]); d.set_auto_mask(False); h = np.asarray(d["h"][:]); lon = np.asarray(d["lon"][:]); lat = np.asarray(d["lat"][:]); d.close()
    NY, NX = h.shape; T = int(sum(nt)); print(f"{a.run}: {len(files)} files, {T} hours, grid {NY} x {NX}", flush=True)
    g = netCDF4.Dataset(a.grid); g.set_auto_mask(False); mask = np.asarray(g["mask_rho"][:]).astype(np.int8); hg = np.asarray(g["h"][:]); g.close()
    assert mask.shape == h.shape, "the grid file has another shape"
    print(f"h of the files against h of the grid file: largest difference {np.nanmax(np.abs(h - hg)):.4f} m; ocean-model cells {int(mask.sum())}", flush=True)
    if not (out / "grid.npz").exists():
        np.savez_compressed(out / "grid.npz", h=h.astype(np.float32), lon=lon, lat=lat, mask_rho=mask, h_grid_file=hg.astype(np.float32))
    st = pd.read_csv(a.table, dtype={"station_id": str}); r = a.radius; w = np.arange(-r, r + 1)
    JW = np.clip(st.j_eta.to_numpy(int)[:, None, None] + w[None, :, None], 0, NY - 1); IW = np.clip(st.i_xi.to_numpy(int)[:, None, None] + w[None, None, :], 0, NX - 1)
    mm = np.lib.format.open_memmap(fa, "w+", np.float32, (T, NY, NX)); win = np.empty((T, len(st), 2 * r + 1, 2 * r + 1), np.float32)
    dmax = np.full((NY, NX), -np.inf, np.float32); dmin = np.full((NY, NX), np.inf, np.float32); nwet = np.zeros((NY, NX), np.int32); nnan = 0; times = []; k = 0
    for f, n in zip(files, nt):
        d = netCDF4.Dataset(f); d.set_auto_mask(False); x = np.asarray(d["depth"][:], np.float32); times += [str(s) for s in d["time"][:]]
        assert np.array_equal(np.asarray(d["h"][:]), h), f"h differs in {f}"; d.close()
        bad = ~np.isfinite(x); nnan += int(bad.sum()); mm[k:k + n] = x; win[k:k + n] = x[:, JW, IW]
        dmax = np.maximum(dmax, np.nanmax(x, 0)); dmin = np.minimum(dmin, np.nanmin(x, 0)); nwet += (x > a.wet).sum(0, dtype=np.int32); k += n
        print(f"  {Path(f).name}: {times[-n]} to {times[-1]}, {time.time() - t0:.0f} s", flush=True)
    mm.flush(); del mm
    tt = pd.to_datetime(times); step = np.diff(tt.values).astype("timedelta64[s]").astype(int); assert (step == 3600).all(), "the hours are not consecutive"
    np.savez_compressed(fi, times=np.array(times), dmax=dmax, dmin=dmin, hours_flooded=nwet, wet=a.wet, window=win, window_h=h[JW, IW].astype(np.float32),
                        station_id=st.station_id.to_numpy(str), source=st.source.to_numpy(str), j_eta=st.j_eta.to_numpy(int), i_xi=st.i_xi.to_numpy(int), radius=r)
    print(f"{a.run}: {T} hours from {times[0]} to {times[-1]}, values not finite {nnan}; cells deeper than {a.wet} m at some hour {int((nwet > 0).sum())}, in every hour {int((nwet == T).sum())}; {time.time() - t0:.0f} s -> {out}")


if __name__ == "__main__":
    main()
