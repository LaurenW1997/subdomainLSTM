"""Fine terrain along the river lines: for every point of river_line_reaches.py the lowest elevation of the USGS 3DEP terrain
within 50, 100, 150, 250 and 400 m (the water surface of the day the lidar was flown, where the river is wider than a pixel).

Source: the public USGS 3DEP elevation service (ImageServer, exportImage), read in tiles of --tile degrees at about --res m
per pixel (nearest neighbour), only the part of a tile that holds river points. The answers per tile are kept in
<dir>/terrain_tiles/ so that a second run asks only for what is missing.
Input : <dir>/points.csv (reach, km, lat, lon)
Output: <dir>/points_terrain.csv (the same rows with elev_at_the_point_m, low_50m_m, low_100m_m, low_150m_m, low_250m_m, low_400m_m)
Usage : python scripts/p2m/river_line_terrain.py --dir data/p2m_three_domains_v1/river_line_v1
"""
import argparse
import io
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests

URL = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"; RAD = (50, 100, 150, 250, 400)
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--tile", type=float, default=0.1); ap.add_argument("--res", type=float, default=5.0); ap.add_argument("--threads", type=int, default=4); a = ap.parse_args(); D = Path(a.dir)
assert not (D / "points_terrain.csv").exists(), "points_terrain.csv exists"; TD = D / "terrain_tiles"; TD.mkdir(exist_ok=True)
P = pd.read_csv(D / "points.csv"); P["ti"] = np.floor(P.lat / a.tile).astype(int); P["tj"] = np.floor(P.lon / a.tile).astype(int)


def one(key):
    (ti, tj), q = key; f = TD / f"tile_{ti}_{tj}.csv"
    if f.exists():
        return 0
    lat0 = q.lat.mean(); mx = 450 / (111320 * np.cos(np.deg2rad(lat0))); my = 450 / 110540; w, e, s, n = q.lon.min() - mx, q.lon.max() + mx, q.lat.min() - my, q.lat.max() + my
    nx = max(int((e - w) * 111320 * np.cos(np.deg2rad(lat0)) / a.res), 8); ny = max(int((n - s) * 110540 / a.res), 8); z = None
    for k in range(4):
        try:
            r = requests.get(URL, params={"bbox": f"{w},{s},{e},{n}", "bboxSR": 4326, "imageSR": 4326, "size": f"{nx},{ny}", "format": "tiff", "pixelType": "F32", "interpolation": "RSP_NearestNeighbor", "f": "image"}, timeout=300, headers={"User-Agent": "python-requests"})
            if r.headers.get("content-type", "").startswith("image"):
                with rasterio.open(io.BytesIO(r.content)) as ds:      # the service widens the box to square pixels in degrees: the place of the image is read from the image itself
                    z = ds.read(1).astype(np.float32); w, s, e, n = ds.bounds
                break
        except Exception:
            pass
        time.sleep(6 * (k + 1))
    if z is None:
        return -1
    z[(z < -500) | (z > 5000) | ~np.isfinite(z)] = np.nan; ny, nx = z.shape; px = (e - w) / nx * 111320 * np.cos(np.deg2rad(lat0)); py = (n - s) / ny * 110540
    col = np.clip(((q.lon.to_numpy() - w) / (e - w) * nx).astype(int), 0, nx - 1); row = np.clip(((n - q.lat.to_numpy()) / (n - s) * ny).astype(int), 0, ny - 1); out = {"elev_at_the_point_m": z[row, col]}
    hx, hy = int(np.ceil(RAD[-1] / px)), int(np.ceil(RAD[-1] / py)); YY, XX = np.mgrid[-hy:hy + 1, -hx:hx + 1]; dist = np.hypot(YY * py, XX * px); low = {r_: np.full(len(q), np.nan, np.float32) for r_ in RAD}
    zp = np.pad(z, ((hy, hy), (hx, hx)), constant_values=np.nan)
    for i, (r0, c0) in enumerate(zip(row, col)):
        win = zp[r0:r0 + 2 * hy + 1, c0:c0 + 2 * hx + 1]
        if np.isfinite(win).any():
            for r_ in RAD:
                v = win[dist <= r_]; low[r_][i] = np.nanmin(v) if np.isfinite(v).any() else np.nan
    for r_ in RAD:
        out[f"low_{r_}m_m"] = low[r_]
    pd.DataFrame(out, index=q.index).round(3).to_csv(f, index_label="point"); return 1


keys = list(P.groupby(["ti", "tj"])); t0 = time.time(); done = bad = 0
with ThreadPoolExecutor(a.threads) as ex:
    for k, r in enumerate(ex.map(one, keys)):
        done += r == 1; bad += r == -1
        if k % 20 == 0:
            print(f"{k} of {len(keys)} tiles, {time.time() - t0:.0f} s, failed so far {bad}", flush=True)
print(f"{done} tiles read now, {bad} failed, {len(keys)} in all")
if bad == 0:
    T = pd.concat([pd.read_csv(f, index_col="point") for f in TD.glob("tile_*.csv")]); Q = P.drop(columns=["ti", "tj"]).join(T); assert len(Q) == len(P) and Q.index.is_unique
    Q.to_csv(D / "points_terrain.csv", index=False); print(f"-> {D / 'points_terrain.csv'}: {len(Q)} points, without terrain {int(Q.low_150m_m.isna().sum())}")
