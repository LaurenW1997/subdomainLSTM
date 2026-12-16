"""Wind and rain of the next 6 hours at the stations from four atmospheric forecast products, for the members of the ensemble.

For every forecast time t0 (every hour of the hurricane periods of eval_stale_origin.py) and every product, ONE cycle gives all six
target hours: the newest cycle that is issued at least `latency` hours before t0 (my choice of what would be in hand at t0):
  HRRR  3 km, a cycle every hour,  latency 1 h (as the model was trained: the cycle one hour before the forecast time)
  RAP   13 km, a cycle every hour, latency 1 h
  NAM   3 km CONUS nest, a cycle every 6 h, latency 3 h
  GFS   0.25 degree, a cycle every 6 h, latency 4 h
From that cycle:  wind  10 m u and v at the station cell for t0+1 .. t0+6 (rotated to east / north on the Lambert grids)
                  rain  total of t0+1 .. t0+6, mean of the box of about 45 km around the station (HRRR and NAM 15 x 15 cells,
                        RAP 3 x 3 cells, GFS the station cell), from the accumulations of the run
Source: the public archives on AWS (noaa-hrrr-bdp-pds, noaa-rap-pds, noaa-nam-pds, noaa-gfs-bdp-pds); only the wanted GRIB messages are
read, by byte range through the .idx files, decoded in memory; nothing but the station values is kept.
Output in --out (new files only): <product>_<storm>.npz  origin [n], cycle [n], u, v [n, S, 6] (m/s), rain_6h_mm [n, S]; S = rows of --stations
                                  <product>_cells.csv     the cell of every station
Usage (sv7): python forecast_products.py --stations RUNS/v15r_mean5/stations.csv --out DIR [--products HRRR RAP NAM GFS] [--procs 24]
             [--period NAME START END]   another period, e.g. --period December2026 2026-12-11T18 2026-12-15T18
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "operational"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "report"))
HORIZON = 6
P = {"HRRR": dict(every=1, latency=1, box=15, bucket=0, url=lambda c, k: f"https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{c:%Y%m%d}/conus/hrrr.t{c:%H}z.wrfsfcf{k:02d}.grib2"),
     "RAP": dict(every=1, latency=1, box=3, bucket=0, url=lambda c, k: f"https://noaa-rap-pds.s3.amazonaws.com/rap.{c:%Y%m%d}/rap.t{c:%H}z.awp130pgrbf{k:02d}.grib2"),
     "NAM": dict(every=6, latency=3, box=15, bucket=3, url=lambda c, k: f"https://noaa-nam-pds.s3.amazonaws.com/nam.{c:%Y%m%d}/nam.t{c:%H}z.conusnest.hiresf{k:02d}.tm00.grib2"),
     "GFS": dict(every=6, latency=4, box=1, bucket=0, url=lambda c, k: f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{c:%Y%m%d}/{c:%H}/atmos/gfs.t{c:%H}z.pgrb2.0p25.f{k:03d}")}
CELLS: dict = {}


def get(url: str, rng: tuple[int, int | None] | None = None) -> bytes | None:
    for k in range(4):
        try:
            r = requests.get(url, headers={} if rng is None else {"Range": f"bytes={rng[0]}-{'' if rng[1] is None else rng[1]}"}, timeout=90)
            if r.status_code in (403, 404):
                return None
            if r.status_code in (200, 206):
                return r.content
        except requests.RequestException:
            pass
        time.sleep(2 + 3 * k)
    return None


def ranges(idx: str, wants: list[str]) -> list[tuple[int, int | None]]:
    """Byte ranges of the first index line that holds each of `wants` (fields that share one message are read once)."""
    lines = idx.strip().splitlines(); off = [int(l.split(":")[1]) for l in lines]; out = []
    for w in wants:
        hit = [i for i, l in enumerate(lines) if w in l]
        if not hit:
            return []
        nxt = [o for o in off[hit[0]:] if o > off[hit[0]]]; r = (off[hit[0]], nxt[0] - 1 if nxt else None)
        if r not in out:
            out.append(r)
    return out


def fields(buf: bytes) -> list:
    """GRIB bytes -> list of (category, number, values 2-D, message) through a file that exists in memory only."""
    import pygrib
    fd = os.memfd_create("grib"); out = []
    try:
        os.write(fd, buf); g = pygrib.open(f"/proc/self/fd/{fd}")
        for m in g:
            out.append((int(m["parameterCategory"]), int(m["parameterNumber"]), np.ma.filled(np.asarray(m.values, np.float32), np.nan), m))
        g.close()
    finally:
        os.close(fd)
    return out


def latlon(m) -> tuple[np.ndarray, np.ndarray]:
    lat, lon = m.latlons(); return lat.astype(np.float32), (((lon + 180) % 360) - 180).astype(np.float32)


def work(task):
    """(product, cycle, lead, kind): kind 'wind' -> (u, v) [S] east / north; kind 'rain' -> box mean [S] of the accumulation message of this file."""
    name, cyc, k, kind = task; p = P[name]; c = pd.Timestamp(cyc); url = p["url"](c, k); cell = CELLS[name]
    try:
        idx = get(url + ".idx")
        if idx is None:
            return task, None
        if kind == "wind":
            rr = ranges(idx.decode(), [":UGRD:10 m above ground:", ":VGRD:10 m above ground:"])
        else:
            a = p["bucket"] * ((k - 1) // p["bucket"]) if p["bucket"] else 0
            rr = ranges(idx.decode(), [f":APCP:surface:{a}-{k} hour acc fcst:"])
        if not rr:
            return task, None
        buf = b""
        for r in rr:
            b = get(url, r)
            if b is None:
                return task, None
            buf += b
        fl = fields(buf)
        if kind == "rain":
            v = fl[0][2]; return task, np.nanmean(v[cell["jb"], cell["ib"]], (1, 2)).astype(np.float32)
        u = [f for f in fl if f[0] == 2 and f[1] == 2][0]; v = [f for f in fl if f[0] == 2 and f[1] == 3][0]
        us, vs = u[2][cell["iy"], cell["ix"]], v[2][cell["iy"], cell["ix"]]; m = u[3]
        if m.gridType == "lambert" and int(m["uvRelativeToGrid"]) == 1:      # wind along the grid axes -> east / north
            n = np.sin(np.deg2rad(float(m["Latin1InDegrees"]))); d = ((cell["lon"] - float(m["LoVInDegrees"]) + 180) % 360) - 180; a = np.deg2rad(n * d)
            us, vs = np.cos(a) * us + np.sin(a) * vs, -np.sin(a) * us + np.cos(a) * vs
        return task, (us.astype(np.float32), vs.astype(np.float32))
    except Exception as e:      # noqa: BLE001
        print("failed", task, repr(e)[:200], flush=True); return task, None


def cells_of(name: str, st: pd.DataFrame, c: pd.Timestamp, out: Path) -> dict:
    from hrrr_wind import nearest_cells
    p = P[name]; url = p["url"](c, 1); rr = ranges(get(url + ".idx").decode(), [":UGRD:10 m above ground:"]); m = fields(get(url, rr[0]))[0][3]
    lat, lon = latlon(m); t = nearest_cells(st, lat, lon); f = out / f"{name}_cells.csv"
    if not f.exists():
        t.to_csv(f, index=False)
    iy, ix = t.iy.to_numpy(), t.ix.to_numpy(); off = np.arange(-(p["box"] // 2), p["box"] // 2 + 1); ny, nx = lat.shape
    jb, ib = np.broadcast_arrays(np.clip(iy[:, None, None] + off[None, :, None], 0, ny - 1), np.clip(ix[:, None, None] + off[None, None, :], 0, nx - 1))
    print(f"{name}: grid {lat.shape}, cell size about {111 * abs(float(lat[1, 0] - lat[0, 0])):.1f} km, largest distance station to cell {t.dist_km.max():.1f} km, rain box {p['box']} x {p['box']} cells", flush=True)
    return dict(iy=iy, ix=ix, jb=jb, ib=ib, lon=t.lon.to_numpy(np.float64))


def init(c):
    CELLS.update(c)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--stations", required=True); ap.add_argument("--out", required=True); ap.add_argument("--products", nargs="+", default=list(P)); ap.add_argument("--procs", type=int, default=24)
    ap.add_argument("--period", nargs=3, metavar=("NAME", "START", "END"), help="another period than the hurricane periods: a forecast time from every hour of START (included) to END (not included), files <product>_<NAME>.npz")
    a = ap.parse_args()
    if a.period:
        STORMS = [(a.period[0], a.period[1], a.period[2], None)]
    else:
        from eval_stale_origin import STORMS
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); st = pd.read_csv(a.stations, dtype={"station_id": str}); S = len(st)
    for name in a.products:
        CELLS[name] = cells_of(name, st, pd.Timestamp(STORMS[0][1]), out)
    plan, tasks = {}, set()
    for name in a.products:
        p = P[name]
        for storm, d0, d1, _ in STORMS:
            f = out / f"{name}_{storm}.npz"
            if f.exists():
                print(f, "exists, left as it is"); continue
            org = pd.date_range(d0, d1, freq="h", inclusive="left"); cyc = [(t - pd.Timedelta(hours=p["latency"])).floor(f"{p['every']}h") for t in org]; plan[(name, storm)] = (org, cyc)
            for t, c in zip(org, cyc):
                L = int((t - c) / pd.Timedelta(hours=1))
                for h in range(1, HORIZON + 1):
                    tasks.add((name, str(c), L + h, "wind"))
                for k in (L, L + HORIZON):      # accumulation from the start of the run to k: the file of k and, with buckets, the bucket ends before it
                    while k > 0:
                        tasks.add((name, str(c), k, "rain")); k = p["bucket"] * ((k - 1) // p["bucket"]) if p["bucket"] else 0
    tasks = sorted(tasks); print(len(tasks), "messages to read", flush=True); res = {}; t_0 = time.time()
    with Pool(a.procs, initializer=init, initargs=(CELLS,)) as pool:
        for n, (task, r) in enumerate(pool.imap_unordered(work, tasks, chunksize=4)):
            res[task] = r
            if (n + 1) % 500 == 0:
                print(f"  {n + 1} of {len(tasks)}, {time.time() - t_0:.0f} s, missing so far {sum(v is None for v in res.values())}", flush=True)
    print("missing messages:", sum(v is None for v in res.values()), "of", len(tasks), flush=True)

    def acc(name, c, k):      # rain from the start of the run to lead k
        if k <= 0:
            return np.zeros(S, np.float32)
        b = res.get((name, c, k, "rain"))
        if b is None:
            return np.full(S, np.nan, np.float32)
        p = P[name]; return b + (acc(name, c, p["bucket"] * ((k - 1) // p["bucket"])) if p["bucket"] else 0)

    for (name, storm), (org, cyc) in plan.items():
        u = np.full((len(org), S, HORIZON), np.nan, np.float32); v = u.copy(); rain = np.full((len(org), S), np.nan, np.float32)
        for i, (t, c) in enumerate(zip(org, cyc)):
            L = int((t - c) / pd.Timedelta(hours=1)); rain[i] = np.clip(acc(name, str(c), L + HORIZON) - acc(name, str(c), L), 0, None)
            for h in range(HORIZON):
                w = res.get((name, str(c), L + h + 1, "wind"))
                if w is not None:
                    u[i, :, h], v[i, :, h] = w
        f = out / f"{name}_{storm}.npz"; assert not f.exists()
        np.savez_compressed(f, origin=np.array([str(t) for t in org]), cycle=np.array([str(c) for c in cyc]), u=u, v=v, rain_6h_mm=rain)
        print(f"{name} {storm}: {len(org)} forecast times, wind missing at {int(np.isnan(u).any((1, 2)).sum())}, rain missing at {int(np.isnan(rain).any(1).sum())}; mean wind speed {np.nanmean(np.hypot(u, v)):.2f} m/s, mean 6 h rain {np.nanmean(rain):.2f} mm, largest {np.nanmax(rain):.0f} mm -> {f}", flush=True)


if __name__ == "__main__":
    main()
