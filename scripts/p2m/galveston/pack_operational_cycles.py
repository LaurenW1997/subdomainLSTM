"""Flood map, Galveston100m: keep the 72-hour forecasts of the operational model as training data for the mapping model.

Every forecast cycle of the group's operational system holds 73 hourly files of the ocean model (ocean_his_000NN.nc, zeta) and
73 of the land model (hydro_YYYYMMDDHH.nc, sfcheadsubrt, depth of surface water in mm) on the grid of the runs shared by
Daoyang Bao (h and mask_rho are the same, checked). One file per cycle is written here in the layout of those shared runs:
    depth(t, y, x)   total water depth of the cell (m): zeta + h in the cells of the ocean model (mask_rho = 1; a dry cell
                     keeps about 0.1 m, as the ocean model leaves it), depth of surface water in the cells of the land model
so the water level is depth - h. Stored at 1 mm precision. Nothing is quality controlled. The archive is only read.
Input : --archive DIR with <cycle>/<branch>/ocean_his_000NN.nc and hydro_YYYYMMDDHH.nc
Output: --out DIR: depth_operational_<cycle>.nc (t, y, x; time in hours since 1970 and as text), cycles_<job>.csv
Usage : python pack_operational_cycles.py --archive DIR --out DIR [--cycles 20260705 ...] [--workers 12] [--max-hours N] [--check]
        A cycle whose file exists is skipped; nothing is overwritten. --check reads every packed hour of the cycles again
        from the archive and reports the largest difference.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
from multiprocessing import Pool
from pathlib import Path

import netCDF4 as nc
import numpy as np


def hours_of(folder):
    pairs = []
    for f in sorted(Path(folder).glob("ocean_his_*.nc")):
        try:
            d = nc.Dataset(f); t = d["ocean_time"]; when = nc.num2date(t[0], t.units, only_use_cftime_datetimes=False); d.close()
        except Exception:
            continue
        when = dt.datetime(when.year, when.month, when.day, when.hour) + dt.timedelta(hours=1 if when.minute >= 30 else 0); hf = Path(folder) / f"hydro_{when:%Y%m%d%H}.nc"
        if hf.exists():
            pairs.append((when, f, hf))
    return sorted(pairs)


def one_hour(of, hf):
    d = nc.Dataset(of); d.set_auto_mask(False); z = np.asarray(d["zeta"][0], np.float64); h = np.asarray(d["h"][:], np.float64); m = np.asarray(d["mask_rho"][:]) > 0.5; d.close()
    x = nc.Dataset(hf); x.set_auto_mask(False); s = np.asarray(x["sfcheadsubrt"][0], np.float64) / 1000.0; x.close()
    return np.where(m, z + h, s).astype(np.float32), m


def pack(job) -> str:
    cycle, folder, out, max_hours = job; target = Path(out) / f"depth_operational_{cycle}.nc"
    if target.exists():
        return f"{cycle},exists,,,"
    pairs = hours_of(folder); pairs = pairs[:max_hours] if max_hours else pairs
    if len(pairs) < 24 and not max_hours:
        return f"{cycle},too few hours ({len(pairs)}),,,"
    tmp = target.with_suffix(f".part{os.getpid()}"); o = None; n = 0; bad = 0; tv = None; dv = None; txt = []
    for when, of, hf in pairs:
        try:
            x, m = one_hour(of, hf)
        except Exception:
            bad += 1; continue
        if o is None:
            o = nc.Dataset(tmp, "w", format="NETCDF4"); o.createDimension("t", None); o.createDimension("y", x.shape[0]); o.createDimension("x", x.shape[1])
            tv = o.createVariable("time_hours", "f8", ("t",)); tv.units = "hours since 1970-01-01 00:00:00"; tv.long_name = "valid time (UTC)"
            dv = o.createVariable("depth", "f4", ("t", "y", "x"), zlib=True, complevel=4, shuffle=True, chunksizes=(1, 269, 254), least_significant_digit=3); dv.units = "m"
            dv.long_name = "total water depth of the cell: zeta + h in the cells of the ocean model, depth of surface water in the cells of the land model; operational forecast, not quality controlled"
            o.title = f"Operational forecast of the Galveston100m model, cycle {cycle}: hourly water depth"; o.source_folder = str(folder)
            o.history = "Packed from ocean_his_*.nc (zeta, h, mask_rho) and hydro_*.nc (sfcheadsubrt) by pack_operational_cycles.py; the source files were only read."
        ok = np.isfinite(x) & (np.abs(x) < 1e30); bad += int(not ok.all()); dv[n] = np.where(ok, x, 0.0); tv[n] = (when - dt.datetime(1970, 1, 1)).total_seconds() / 3600.0; txt.append(f"{when:%Y-%m-%d %H:%M:%S}"); n += 1
    if o is None:
        return f"{cycle},nothing readable,,,"
    o.times = ";".join(txt); o.hours = n; o.close(); os.replace(tmp, target)
    return f"{cycle},packed,{n},{txt[0]},{txt[-1]}" + (f",{bad} hours unreadable or with values not finite" if bad else "")


def check(job) -> str:
    cycle, folder, out, max_hours = job; target = Path(out) / f"depth_operational_{cycle}.nc"; d = nc.Dataset(target); d.set_auto_mask(False); worst = 0.0; n = 0
    pairs = {f"{w:%Y-%m-%d %H:%M:%S}": (of, hf) for w, of, hf in hours_of(folder)}
    for k, s in enumerate(d.times.split(";")):
        x, m = one_hour(*pairs[s]); y = np.asarray(d["depth"][k]); worst = max(worst, float(np.abs(x - y).max())); n += 1
    d.close(); return f"{cycle},checked,{n} hours,largest difference {worst:.5f} m"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--archive", required=True); ap.add_argument("--out", required=True); ap.add_argument("--branch", default="NAM"); ap.add_argument("--cycles", nargs="*")
    ap.add_argument("--workers", type=int, default=12); ap.add_argument("--max-hours", type=int, default=0); ap.add_argument("--check", action="store_true"); ap.add_argument("--tag", default=str(os.getpid()))
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cycles = a.cycles or sorted(p.name for p in Path(a.archive).iterdir() if p.name.isdigit()); jobs = [(c, str(Path(a.archive) / c / a.branch), str(out), a.max_hours) for c in cycles if os.access(Path(a.archive) / c / a.branch, os.R_OK | os.X_OK)]   # a folder that cannot be read is left out
    print(f"{len(jobs)} of {len(cycles)} cycle folders can be read", flush=True)
    with Pool(a.workers) as pool, open(out / f"cycles_{'check_' if a.check else ''}{a.tag}.csv", "x") as f:
        f.write("cycle,result,hours,first,last,note\n")
        for line in pool.imap_unordered(check if a.check else pack, jobs):
            f.write(line + "\n"); f.flush(); print(line, flush=True)


if __name__ == "__main__":
    main()
