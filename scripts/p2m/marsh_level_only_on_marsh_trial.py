"""Flood map, Louisiana100m, trial (nothing of the product is changed): inside the area where the product takes the marsh level
fitted on observations (source 1, every cell within 10 km of a marsh gauge), use that level only on cells that are marsh, and
the mapping model on the others. Rules tried (the cells that keep the marsh level):
  product                           every cell (as the product does)
  wet by the marsh level            cells that the marsh level floods (deeper than 0.05 m); the others take the mapping model
  ground below 1.0 m / 1.5 m        ground of the grid below that level (NAVD88)
  within 0.7 m of the marsh surface ground of the grid at most 0.7 m above the marsh surface of the gauges around (weights of the
                                    marsh half; 0.7 m is the limit the ground correction of the marsh half already uses)
  mapping model alone               no cell
Scored 6 h ahead (and at lead 0) for every map of --maps against
  the numerical model (hindcast; depth = water_level on land cells, water_level + h on ocean cells), by class of ground
  the marsh gauges: depth of the cell of the gauge against observed level minus marsh surface (observations)
Input : --maps DIR (<issue>/floodmap.nc, marsh_sites.csv), --run NC, --grid NC, --marsh-cells NPZ, --dataset DIR
Output: --out DIR (new): against_numerical_model.csv, at_marsh_gauges.csv, cells_changed.csv, fields_<issue>.npz (400 m block means, lead 6)
"""
import argparse
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--maps", required=True); ap.add_argument("--run", required=True); ap.add_argument("--grid", required=True); ap.add_argument("--marsh-cells", required=True); ap.add_argument("--dataset", required=True)
ap.add_argument("--box", nargs=4, type=float, default=[-89.85, -89.50, 30.25, 30.60], help="lon0 lon1 lat0 lat1 of the block reported separately (lower Pearl River)"); ap.add_argument("--out", required=True)
a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True)
g = netCDF4.Dataset(a.grid); lat, lon = np.asarray(g["lat"][:]), np.asarray(g["lon"][:]); ground = -np.asarray(g["h"][:], np.float32); roms = np.asarray(g["domain_mask"][:]) == 1; NY, NX = ground.shape
issues = sorted(p.name for p in Path(a.maps).iterdir() if (p / "floodmap.nc").exists()); d0 = netCDF4.Dataset(Path(a.maps) / issues[0] / "floodmap.nc"); src = np.asarray(d0["source"][:]); zone = src == 1
cz = np.load(a.marsh_cells); cj, ci = cz["jj"], cz["ii"]; S0 = pd.read_csv(Path(a.maps) / issues[0] / "marsh_sites.csv"); S0 = S0[S0.lead_h == 0].set_index("site"); ms = np.array([S0.marsh_surface_m.get(str(s), np.nan) for s in cz["site"]])
w = cz["weight"].astype(np.float64); v = ms[cz["neighbour"]]; ok = np.isfinite(v); surf = np.where(ok.any(1), (np.where(ok, v, 0) * w).sum(1) / np.maximum((w * ok).sum(1), 1e-9), np.nan); above = np.full((NY, NX), np.nan, np.float32); above[cj, ci] = cz["ground_of_the_grid"] - surf
inbox = np.zeros((NY, NX), bool); inbox[np.ix_((lat >= a.box[2]) & (lat <= a.box[3]), (lon >= a.box[0]) & (lon <= a.box[1]))] = True
CLASS = {"ground below 1 m": ground < 1.0, "ground 1 to 2 m": (ground >= 1.0) & (ground < 2.0), "ground 2 m or more": ground >= 2.0}
AREA = {"whole area with the marsh level": zone, "lower Pearl River block": zone & inbox}
print(f"area with the marsh level: {zone.sum() / 100:.0f} km2; " + ", ".join(f"{n}: {(zone & m).sum() / 100:.0f} km2" for n, m in CLASS.items()) + f"; ground more than 0.7 m above the marsh surface around: {(zone & (above > 0.7)).sum() / 100:.0f} km2; lower Pearl River block {(zone & inbox).sum() / 100:.0f} km2", flush=True)

r = netCDF4.Dataset(a.run); rt = pd.DatetimeIndex(pd.to_datetime(np.asarray(r["time"][:]), unit="h")); D = Path(a.dataset); st = pd.read_csv(D / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(D / "time.npy")); vals = np.load(D / "values.npy", mmap_mode="r")
srow = {s: k for s, k in zip(st.station_id, st.row)}; sites = S0[np.isfinite(S0.marsh_surface_m)].copy(); sites["j"] = [int(np.abs(lat - y).argmin()) for y in sites.lat]; sites["i"] = [int(np.abs(lon - x).argmin()) for x in sites.lon]; sites = sites[[s in srow for s in sites.index]]
sj, si = sites.j.to_numpy(), sites.i.to_numpy(); print(f"marsh gauges with a marsh surface and observations: {len(sites)}; their cells in the area with the marsh level: {int(zone[sj, si].sum())}", flush=True)


def blocks(x: np.ndarray) -> np.ndarray:
    return np.nanmean(np.where(zone, x, np.nan)[:NY // 4 * 4, :NX // 4 * 4].reshape(NY // 4, 4, NX // 4, 4), axis=(1, 3)).astype(np.float32)


R1, R2, R3 = [], [], []
for iss in issues:
    d = netCDF4.Dataset(Path(a.maps) / iss / "floodmap.nc"); vt = pd.DatetimeIndex(pd.to_datetime(np.asarray(d["valid_time"][:]), unit="h"))
    for L in (0, 6):
        kr = rt.get_indexer([vt[L]])[0]
        if kr < 0:
            continue
        P = np.nan_to_num(np.ma.filled(d["depth"][L], np.nan)); Mraw = np.ma.filled(d["depth_mapping_model"][L], np.nan); M = np.nan_to_num(Mraw); wl = np.ma.filled(r["water_level"][kr].astype(np.float32), np.nan); N = np.maximum(np.nan_to_num(np.where(roms, wl - ground, wl)), 0)
        KEEP = {"product": zone, "wet by the marsh level": P > 0.05, "ground below 1.0 m": ground < 1.0, "ground below 1.5 m": ground < 1.5, "within 0.7 m of the marsh surface": ~(above > 0.7), "mapping model alone": np.zeros_like(zone)}
        V = {n: np.where(k, P, M) for n, k in KEEP.items()}
        for an, am in AREA.items():
            for cn, cm in [("all", np.ones_like(zone))] + list(CLASS.items()):
                m = am & cm; n_ = int(m.sum())
                if n_ == 0:
                    continue
                y = N[m].astype(np.float64)
                for vn, x in V.items():
                    e = x[m].astype(np.float64) - y; R1.append({"forecast_time": iss, "lead_h": L, "valid_time": str(vt[L]), "area": an, "ground": cn, "km2": n_ / 100, "rule": vn, "rmse_m": float(np.sqrt((e ** 2).mean())), "mean_difference_m": float(e.mean()),
                                                               "deeper_than_0.3m_km2": float((x[m] > 0.3).sum() / 100), "numerical_model_deeper_than_0.3m_km2": float((y > 0.3).sum() / 100), "both_deeper_than_0.3m_km2": float(((x[m] > 0.3) & (y > 0.3)).sum() / 100)})
        if L == 6:
            for vn, k in KEEP.items():
                ch = zone & ~k; R3.append({"forecast_time": iss, "rule": vn, "cells_given_to_the_mapping_model_km2": float(ch.sum() / 100), "of_them_without_a_mapping_model_km2": float((ch & ~np.isfinite(Mraw)).sum() / 100), "of_them_wet_by_the_marsh_level_km2": float((ch & (P > 0.05)).sum() / 100)})
            np.savez_compressed(out / f"fields_{iss}.npz", lat=lat[:NY // 4 * 4].reshape(-1, 4).mean(1), lon=lon[:NX // 4 * 4].reshape(-1, 4).mean(1), valid_time=str(vt[L]), numerical_model=blocks(N), **{vn: blocks(x) for vn, x in V.items()})
        ki = tm.get_indexer([vt[L]])[0]; o = np.array([float(vals[srow[s], ki]) for s in sites.index]); od = np.maximum(o - sites.marsh_surface_m.to_numpy(), 0); okk = np.isfinite(o) & zone[sj, si]
        for vn, x in V.items():
            e = x[sj, si][okk] - od[okk]; R2.append({"forecast_time": iss, "lead_h": L, "valid_time": str(vt[L]), "rule": vn, "gauges": int(okk.sum()), "gauge_cells_given_to_the_mapping_model": int((okk & ~KEEP[vn][sj, si]).sum()), "rmse_m": float(np.sqrt((e ** 2).mean())), "mean_difference_m": float(e.mean())})
    print(iss, "done", flush=True)
A = pd.DataFrame(R1); A.to_csv(out / "against_numerical_model.csv", index=False); B = pd.DataFrame(R2); B.to_csv(out / "at_marsh_gauges.csv", index=False); C = pd.DataFrame(R3); C.to_csv(out / "cells_changed.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); order = list(KEEP)
print("cells given to the mapping model (mean over the maps, km2):"); print(C.groupby("rule")[[c for c in C.columns if c.endswith("km2")]].mean().loc[order].round(0).to_string())
for L in (6, 0):
    print(f"\nlead {L} h, against the numerical model, mean over the maps: RMSE (m)"); print(A[A.lead_h == L].pivot_table(index=["area", "ground", "km2"], columns="rule", values="rmse_m", aggfunc="mean")[order].round(3).to_string())
    print(f"lead {L} h, mean difference (m)"); print(A[A.lead_h == L].pivot_table(index=["area", "ground"], columns="rule", values="mean_difference_m", aggfunc="mean")[order].round(3).to_string())
    print(f"lead {L} h, at the marsh gauges (observed depth on the marsh), mean over the maps:"); print(B[B.lead_h == L].groupby("rule")[["gauges", "gauge_cells_given_to_the_mapping_model", "rmse_m", "mean_difference_m"]].mean().loc[order].round(3).to_string())
print("->", out)
