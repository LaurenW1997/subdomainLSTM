"""Flood map, Galveston100m: a trial of a water level taken from the gauge around the gauges where the numerical model is off.

In the way of the Atchafalaya floodway of the Louisiana product (floodway_zone.py): the level comes from the gauge, the depth is
level minus the ground of the grid. Around every gauge that is not a control point of the mapping model and has a NAVD88 datum:
  zone    the cells within --radius-km of the gauge
  level   the level of the gauge (NAVD88) at that hour, the same over the zone (no slope along the stream)
  flooded the cells of the zone with ground below the level that are joined to the channel at the gauge (the lowest cell within
          --seed cells of the gauge) through such cells; depth = level - ground; a cell not joined keeps the map
Written for a storm of the packed runs, next to the numerical model and the mapping model at the same cells. Nothing is fitted
and no numerical model is run.
Input : --runs DIR, --run, --model model.npz, --inputs FILE:key (inputs of the mapping model), --land land.npz, --landfall,
        --gauges DIR (controls.npz, controls_used.csv), --datum CSV (station_datum), --kept FILE
Output: --out DIR (new): zones.npz (per cell: gauge, j, i, lat, lon, ground, land, distance, peak depth of the numerical model,
        of the mapping model and from the gauge, hours joined), gauges.csv, hourly.csv (land area over 0.1 / 0.5 / 1.0 m)
Usage : python gauge_zone_packed.py --runs runs --run Harvey --model FILE --inputs in.npz:observed --land land.npz
            --landfall 2017-08-26T03:00 --gauges DIR --datum FILE --kept FILE --out DIR
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p2m_paper_v3 import predict  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--run", required=True); ap.add_argument("--model", required=True); ap.add_argument("--inputs", required=True); ap.add_argument("--land", required=True)
ap.add_argument("--landfall", required=True); ap.add_argument("--window", type=int, default=120); ap.add_argument("--gauges", required=True); ap.add_argument("--datum", required=True); ap.add_argument("--kept", required=True)
ap.add_argument("--radius-km", type=float, default=5.0); ap.add_argument("--seed", type=int, default=3); ap.add_argument("--out", required=True)
a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time(); R = Path(a.runs)
z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); g = np.load(R / "grid.npz"); h = g["h"]; lat, lon = g["lat"], g["lon"]; NY, NX = h.shape; land = np.load(a.land)["land"]
when = pd.DatetimeIndex(pd.to_datetime(np.load(R / f"info_{a.run}.npz")["times"])); keep = np.where(np.asarray(abs((when - pd.Timestamp(a.landfall)) / pd.Timedelta(hours=1)) <= a.window))[0]; T = len(keep)
f, _, key = a.inputs.rpartition(":"); X = np.asarray(np.load(f)[key], np.float64)[keep]; assert X.shape[1] == len(model["xmean"]) and np.isfinite(X).all()
mj, mi = model["jj"].astype(np.int64), model["ii"].astype(np.int64); where = np.full(NY * NX, -1, np.int64); where[mj * NX + mi] = np.arange(len(mj)); has = model["model"] > 0
c = np.load(Path(a.gauges) / "controls.npz"); U = pd.read_csv(Path(a.gauges) / "controls_used.csv", dtype={"station_id": str}); assert list(U.station_id) == [str(s) for s in c["station_id"]]
dat = pd.read_csv(a.datum, dtype={"station_id": str}).drop_duplicates("station_id").set_index("station_id").station_datum; kept = set(Path(a.kept).read_text().split())
obs = c[f"observed_{a.run}"].astype(np.float64)[keep]; sel = [k for k, s in enumerate(U.station_id) if s not in kept and dat.get(s) == "NAVD88" and np.isfinite(obs[:, k]).sum() >= 24]
KY = 111.2; cell_km2 = 68326.0 / (NY * NX); mm = np.load(R / f"depth_{a.run}.npy", mmap_mode="r"); st = np.ones((3, 3), bool); thr = [0.1, 0.5, 1.0]; cells, rows, hourly = [], [], []
for n, k in enumerate(sel):
    gla, glo = float(U.lat[k]), float(U.lon[k]); kx = KY * np.cos(np.deg2rad(gla)); d = np.hypot((lat - gla) * KY, (lon - glo) * kx); j0, i0 = np.unravel_index(d.argmin(), d.shape)
    jj, ii = np.nonzero(d <= a.radius_km); ja, jb, ia, ib = jj.min(), jj.max() + 1, ii.min(), ii.max() + 1; inz = d[ja:jb, ia:ib] <= a.radius_km; gr = -h[ja:jb, ia:ib].astype(np.float64); ld = land[ja:jb, ia:ib]
    sj, si = np.mgrid[max(j0 - a.seed, ja):min(j0 + a.seed + 1, jb), max(i0 - a.seed, ia):min(i0 + a.seed + 1, ib)]; q = gr[sj - ja, si - ia].argmin(); sj, si = int(sj.ravel()[q]) - ja, int(si.ravel()[q]) - ia
    lev = obs[:, k]; pg = np.zeros(gr.shape, np.float32); hrs = np.zeros(gr.shape, np.int32); pn = np.zeros(gr.shape, np.float32); pm = np.zeros(gr.shape, np.float32)
    flat = ((jj) * NX + ii); idx = where[flat]; ok = (idx >= 0) & has[np.maximum(idx, 0)]; P = np.zeros((T, len(flat)), np.float32)
    if ok.any():
        p = np.nan_to_num(predict(model, X, idx[ok])); p[p <= wet] = 0; P[:, ok] = p
    for t in range(T):
        x = np.array(mm[keep[t], ja:jb, ia:ib]); x[~(x > wet)] = 0; m2 = np.zeros(gr.shape, np.float32); m2[jj - ja, ii - ia] = P[t]; dg = np.zeros(gr.shape, np.float32)
        if np.isfinite(lev[t]) and gr[sj, si] < lev[t]:
            lab, _ = ndi.label((gr < lev[t]) & inz, structure=st); join = lab == lab[sj, si]; dg = np.where(join, lev[t] - gr, 0).astype(np.float32); hrs += join
        np.maximum(pg, dg, out=pg); np.maximum(pn, x, out=pn); np.maximum(pm, m2, out=pm); w = inz & ld
        hourly.append({"station_id": U.station_id[k], "time": str(when[keep[t]]), "gauge_level_m": lev[t]} | {f"land_km2_over_{v}m | {s}": float(((y > v) & w).sum() * cell_km2) for v in thr for s, y in [("numerical model", x), ("mapping model", m2), ("level of the gauge", dg)]})
    cells.append(dict(gauge=np.full(len(jj), n, np.int16), j=jj.astype(np.int32), i=ii.astype(np.int32), lat=lat[jj, ii].astype(np.float32), lon=lon[jj, ii].astype(np.float32), ground=gr[jj - ja, ii - ia].astype(np.float32), land=ld[jj - ja, ii - ia], distance_km=d[jj, ii].astype(np.float32),
                      peak_numerical_model=pn[jj - ja, ii - ia], peak_mapping_model=pm[jj - ja, ii - ia], peak_level_of_the_gauge=pg[jj - ja, ii - ia], hours_joined=hrs[jj - ja, ii - ia], has_mapping_model=ok))
    rows.append({"station_id": U.station_id[k], "name": U.name[k], "lat": gla, "lon": glo, "cell_j": int(j0), "cell_i": int(i0), "channel_j": int(sj + ja), "channel_i": int(si + ia), "channel_ground_m": float(gr[sj, si]), "observed_hours": int(np.isfinite(lev).sum()), "level_lowest_m": float(np.nanmin(lev)), "level_peak_m": float(np.nanmax(lev)), "cells_in_zone": int(len(jj)), "land_km2_in_zone": float((inz & ld).sum() * cell_km2)}
                | {f"peak_land_km2_over_{v}m | {s}": float(((y > v) & inz & ld).sum() * cell_km2) for v in thr for s, y in [("numerical model", pn), ("mapping model", pm), ("level of the gauge", pg)]})
    print(f"{U.station_id[k]} {U.name[k][:40]:40s} peak {np.nanmax(lev):6.2f} m, channel ground {gr[sj, si]:6.2f} m, land over 0.5 m at the peak: numerical {rows[-1]['peak_land_km2_over_0.5m | numerical model']:5.1f}, mapping {rows[-1]['peak_land_km2_over_0.5m | mapping model']:5.1f}, gauge {rows[-1]['peak_land_km2_over_0.5m | level of the gauge']:5.1f} km2, {time.time() - t00:.0f} s", flush=True)
np.savez_compressed(out / "zones.npz", station_id=np.array([U.station_id[k] for k in sel]), radius_km=a.radius_km, cell_km2=cell_km2, **{k: np.concatenate([x[k] for x in cells]) for k in cells[0]})
pd.DataFrame(rows).to_csv(out / "gauges.csv", index=False); pd.DataFrame(hourly).to_csv(out / "hourly.csv", index=False); print("->", out, f"{time.time() - t00:.0f} s")
