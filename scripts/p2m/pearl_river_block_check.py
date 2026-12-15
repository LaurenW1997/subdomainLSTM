"""Flood map, Louisiana100m: the block on the lower Pearl River where the product takes the depth from the marsh level fitted
on observations (source 1) and shows the valley dry. Is that right?

The archive of the runs holds the depth on the cells of the land model and the level on the cells of the ocean model
(p2m_paper.load_depth), so the depth of the numerical model is water_level on land cells and water_level + h on ocean cells.

In the box --box (lon0 lon1 lat0 lat1), for the cells of the product with source 1 (marsh level) and, separately, with source 2
(mapping model):
  ground    of the grid, and the one the marsh half uses
  gauges    observed level (dataset) of the river gauges and marsh gauges of --gauges, next to the level of the numerical model
            (Francine hindcast) at the lowest cell within 3 cells of the gauge, and the level of the product there
  areas     per valid hour of the product maps (--maps DIR with <issue>/floodmap.nc): wet cells (deeper than 0.05 m, and than
            0.3 m) of the product, of its mapping model alone, of the numerical model, and of 'the level of the two river
            gauges, interpolated by latitude between them, minus the ground of the grid' (a reference of mine, not a product)
Nothing is fitted; nothing existing is written to.
Input : --maps DIR, --run NC (water_level of the hindcast), --grid NC (h), --marsh-cells NPZ, --dataset DIR, --gauges source:id ...,
        --river-gauges id_south id_north
Output: --out DIR (new): areas.csv, gauges.csv, block.npz (fields of the box for the figure)
"""
import argparse
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--maps", required=True); ap.add_argument("--run", required=True); ap.add_argument("--grid", required=True); ap.add_argument("--marsh-cells", required=True); ap.add_argument("--dataset", required=True)
ap.add_argument("--gauges", nargs="+", required=True); ap.add_argument("--river-gauges", nargs=2, required=True); ap.add_argument("--box", nargs=4, type=float, default=[-89.85, -89.50, 30.25, 30.60]); ap.add_argument("--out", required=True)
a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True)
g = netCDF4.Dataset(a.grid); lat, lon = np.asarray(g["lat"][:]), np.asarray(g["lon"][:]); j = np.where((lat >= a.box[2]) & (lat <= a.box[3]))[0]; i = np.where((lon >= a.box[0]) & (lon <= a.box[1]))[0]; J, I = slice(j[0], j[-1] + 1), slice(i[0], i[-1] + 1)
ground = -np.asarray(g["h"][J, I], np.float64); roms = np.asarray(g["domain_mask"][J, I]) == 1; la, lo = lat[J], lon[I]; issues = sorted(p.name for p in Path(a.maps).iterdir() if (p / "floodmap.nc").exists())
d0 = netCDF4.Dataset(Path(a.maps) / issues[0] / "floodmap.nc"); assert np.allclose(d0["lat"][:], lat) and np.allclose(d0["lon"][:], lon); src = np.asarray(d0["source"][J, I]); blk = src == 1; GR = {"marsh level (source 1)": src == 1, "mapping model (source 2)": src == 2}
cz = np.load(a.marsh_cells); gm = np.full(ground.shape, np.nan); m = (cz["jj"] >= J.start) & (cz["jj"] < J.stop) & (cz["ii"] >= I.start) & (cz["ii"] < I.stop); gm[cz["jj"][m] - J.start, cz["ii"][m] - I.start] = cz["ground"][m]
print(f"box {a.box}: {ground.size / 100:.0f} km2; source of the product: " + ", ".join(f"{k}: {(src == k).sum() / 100:.0f} km2" for k in np.unique(src)))
print(f"cells with the marsh level (source 1): {blk.sum() / 100:.1f} km2; ground of the grid there (m): " + ", ".join(f"p{q} {np.percentile(ground[blk], q):.2f}" for q in (5, 25, 50, 75, 95)) + "; ground the marsh half uses: " + ", ".join(f"p{q} {np.nanpercentile(gm[blk], q):.2f}" for q in (5, 25, 50, 75, 95)))
for lv in (0.8, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5):
    print(f"  ground of the grid below {lv} m: {(ground[blk] < lv).sum() / 100:.1f} km2 ({100 * (ground[blk] < lv).mean():.0f}%)")

# gauges
D = Path(a.dataset); st = pd.read_csv(D / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(D / "time.npy")); vals = np.load(D / "values.npy", mmap_mode="r")
r = netCDF4.Dataset(a.run); rt = pd.DatetimeIndex(pd.to_datetime(np.asarray(r["time"][:]), unit="h")); wl = np.ma.filled(r["water_level"][:, J, I].astype(np.float32), np.nan); ndep = np.maximum(np.nan_to_num(np.where(roms[None], wl - ground[None].astype(np.float32), wl)), 0)   # depth of the numerical model
k0 = tm.get_indexer(rt); assert (k0 >= 0).all()
G = []; series = {}
for s in a.gauges:
    so, sid = s.split(":"); q = st[(st.source == so) & (st.station_id == sid)].iloc[0]; gj, gi = int(np.abs(la - q.lat).argmin()), int(np.abs(lo - q.lon).argmin())
    w = ground[max(gj - 3, 0):gj + 4, max(gi - 3, 0):gi + 4]; dj, di = np.unravel_index(w.argmin(), w.shape); cj, ci = max(gj - 3, 0) + dj, max(gi - 3, 0) + di
    o = np.asarray(vals[q.row, k0], np.float64); mdl = wl[:, cj, ci].astype(np.float64) if roms[cj, ci] else ground[cj, ci] + ndep[:, cj, ci].astype(np.float64); series[sid] = (o, mdl, cj, ci)
    G.append({"source": so, "station_id": sid, "name": q["name"], "lat": q.lat, "lon": q.lon, "ground_of_the_cell_m": ground[cj, ci], "ocean_model_cell": bool(roms[cj, ci]), "numerical_model_depth_max_m": float(ndep[:, cj, ci].max()), "product_source_of_the_cell": int(src[cj, ci]), "observed_min_m": np.nanmin(o), "observed_max_m": np.nanmax(o), "time_of_observed_max": str(rt[np.nanargmax(o)]),
              "numerical_model_min_m": np.nanmin(mdl), "numerical_model_max_m": np.nanmax(mdl), "numerical_model_minus_observed_mean_m": np.nanmean(mdl - o), "rmse_m": float(np.sqrt(np.nanmean((mdl - o) ** 2)))})
G = pd.DataFrame(G); G.to_csv(out / "gauges.csv", index=False); pd.set_option("display.width", 250); print(G.round(2).to_string())

# areas per valid hour of the product maps
(o_s, _, _, _), (o_n, _, _, _) = series[a.river_gauges[0]], series[a.river_gauges[1]]; qs = st[st.station_id == a.river_gauges[0]].iloc[0]; qn = st[st.station_id == a.river_gauges[1]].iloc[0]
wgt = np.clip((la - qs.lat) / (qn.lat - qs.lat), 0, 1)[:, None]; rows = []; keep = {}
for iss in issues:
    d = netCDF4.Dataset(Path(a.maps) / iss / "floodmap.nc"); vt = pd.DatetimeIndex(pd.to_datetime(np.asarray(d["valid_time"][:]), unit="h")); dep = np.ma.filled(d["depth"][:, J, I], np.nan); dm = np.ma.filled(d["depth_mapping_model"][:, J, I], np.nan)
    for L in (0, 6):
        t = vt[L]; kr = rt.get_indexer([t])[0]
        if kr < 0:
            continue
        num = ndep[kr].astype(np.float64); riv = (o_s[kr] + wgt * (o_n[kr] - o_s[kr])) - ground
        f = {"product": np.nan_to_num(dep[L]), "mapping model alone": np.nan_to_num(dm[L]), "numerical model": num, "level of the two river gauges minus ground": riv}
        for gname, gm_ in GR.items():
            row = {"cells": gname, "area_km2": gm_.sum() / 100, "forecast_time": iss, "lead_h": L, "valid_time": str(t), "river_gauge_south_m": o_s[kr], "river_gauge_north_m": o_n[kr]}
            for n, x in f.items():
                for th in (0.05, 0.3):
                    row[f"deeper_than_{th}m_km2 | {n}"] = float((x[gm_] > th).sum() / 100)
                row[f"mean_depth_m | {n}"] = float(np.maximum(x[gm_], 0).mean())
            rows.append(row)
        if L == 6:
            keep[iss] = {k_: v_.astype(np.float32) for k_, v_ in f.items()}
A = pd.DataFrame(rows); A.to_csv(out / "areas.csv", index=False)
for gname in GR:
    B = A[(A.cells == gname) & (A.lead_h == 6)]; print(gname, f"{B.area_km2.iloc[0]:.0f} km2; maps 6 h ahead"); print(B[["valid_time", "river_gauge_south_m", "river_gauge_north_m"] + [c for c in A.columns if c.startswith(("deeper_than_0.05", "deeper_than_0.3"))]].round(1).to_string())
np.savez_compressed(out / "block.npz", lat=la, lon=lo, ground=ground.astype(np.float32), ground_marsh_half=gm.astype(np.float32), source=src, ocean_model=roms, run_times=np.asarray(rt.astype(str)), gauge_ids=np.array(list(series)),
                    **{f"observed | {s}": v[0] for s, v in series.items()}, **{f"numerical model | {s}": v[1] for s, v in series.items()}, issues=np.array(list(keep)), **{f"{iss} | {n}": x for iss, f in keep.items() for n, x in f.items()})
print("->", out)
