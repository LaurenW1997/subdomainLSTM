"""Flood map of the ensemble: the maps of the members put together.

Members: the flood maps made by the map program of the trial product (floodmap_cycle.py) from the forecasts of the water-level
model with the wind and rain of different atmospheric forecast products (floodmap_member.sh), same forecast times for all.
Per forecast time and lead 1 .. 6 h (land depth, variable depth of floodmap.nc):
  area with a depth of at least each of --thresholds for every member, for the mean of the members, where all members and where
  at least one member reach it; the spread (largest minus smallest member) over the cells one member floods to 0.1 m or more;
  at the marsh gauges (as floodmap_replay_score.py: observed level minus the surveyed marsh surface, not below zero; map depth =
  median of the cells within --radius cells) the depth of every member and of the mean of the members.
Over all forecast times: the peak depth of every member (largest over the forecast times and leads), then the mean of the member
peaks, their spread and the number of members whose peak reaches each threshold.
Output in --out (new): area_by_time.csv, marsh_gauges.csv (one line per forecast time, lead, gauge), marsh_gauges_rmse.csv,
  ensemble_peak.nc (full grid), fields_400m.npz (block means of 4 x 4 cells for figures: member peaks, ensemble peak fields, and per
  forecast time the 6 h lead depth of the mean, the spread and the share of members at or above 0.5 m)
Usage (sv7): python ensemble_floodmap.py --members HRRR=DIR/member_HRRR/maps RAP=... --dataset DATA/dataset_v6 --marsh-model P2M/marsh_v9/model.npz --out DIR
"""
from __future__ import annotations

import argparse
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd


def coarse(f: np.ndarray, b: int = 4) -> np.ndarray:
    ny, nx = (f.shape[0] // b) * b, (f.shape[1] // b) * b; x = f[:ny, :nx].reshape(ny // b, b, nx // b, b); ok = np.isfinite(x); n = ok.sum((1, 3))
    return np.where(n > 0, np.where(ok, x, 0).sum((1, 3)) / np.maximum(n, 1), np.nan).astype(np.float32)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--members", nargs="+", required=True); ap.add_argument("--reference", nargs="*", default=[], help="NAME=DIR scored at the marsh gauges where it has the forecast time; not a member")
    ap.add_argument("--dataset", required=True); ap.add_argument("--marsh-model", required=True); ap.add_argument("--out", required=True); ap.add_argument("--thresholds", type=float, nargs="+", default=[0.1, 0.5, 1.0]); ap.add_argument("--radius", type=int, default=3)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True)
    mem = dict(x.split("=", 1) for x in a.members); ref = dict(x.split("=", 1) for x in a.reference); names = list(mem); M = len(names)
    tags = sorted(set.intersection(*[{p.name for p in Path(d).iterdir() if (p / "floodmap.nc").exists()} for d in mem.values()])); print(M, "members,", len(tags), "forecast times:", tags, flush=True)
    ds = Path(a.dataset); mm = np.load(a.marsh_model); site = list(mm["site"]); surf = mm["marsh_surface"]; slat, slon = mm["lat"], mm["lon"]
    st = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s, i) in enumerate(zip(st.source, st.station_id)) if s == "CRMS"}; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); rs = np.array([row[i] for i in site])
    near = None; area_rows, g_rows = [], []; peak = None; F = {}

    def at_gauges(f):
        with np.errstate(all="ignore"):
            return np.array([np.nanmedian(f[j, i]) if np.isfinite(f[j, i]).any() else np.nan for j, i in near])

    for tag in tags:
        D = []
        for n in names:
            nc = netCDF4.Dataset(Path(mem[n]) / tag / "floodmap.nc"); D.append(np.ma.filled(nc["depth"][1:7], np.nan).astype(np.float32)); lat, lon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); cycle = pd.Timestamp(nc.forecast_time_utc); nc.close()
        R_ = {}
        for n, d in ref.items():
            if (Path(d) / tag / "floodmap.nc").exists():
                nc = netCDF4.Dataset(Path(d) / tag / "floodmap.nc"); R_[n] = np.ma.filled(nc["depth"][1:7], np.nan).astype(np.float32); nc.close()
        if near is None:
            R = a.radius; oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); k = np.hypot(oj, oi) <= R + 0.5; oj, oi = oj[k], oi[k]
            near = [(np.clip(int(np.abs(lat - y).argmin()) + oj, 0, len(lat) - 1), np.clip(int(np.abs(lon - x).argmin()) + oi, 0, len(lon) - 1)) for y, x in zip(slat, slon)]
            cell = (abs(lat[1] - lat[0]) * 111.195) * (abs(lon[1] - lon[0]) * 111.195 * np.cos(np.deg2rad(lat)))[:, None] * np.ones((1, len(lon)), np.float32)      # km2
            peak = [np.full((len(lat), len(lon)), np.nan, np.float32) for _ in names]
        for m in range(M):
            with np.errstate(all="ignore"):
                peak[m] = np.fmax(peak[m], np.nanmax(D[m], 0))
        for L in range(1, 7):
            x = np.stack([d[L - 1] for d in D]); ok = np.isfinite(x)
            with np.errstate(all="ignore"):
                mean = np.where(ok.any(0), np.where(ok, x, 0).sum(0) / np.maximum(ok.sum(0), 1), np.nan); hi = np.nanmax(x, 0); lo = np.nanmin(x, 0)
            r = {"forecast_time_utc": cycle, "lead_h": L, "valid_utc": cycle + pd.Timedelta(hours=L)}
            for thr in a.thresholds:
                c = np.where(ok, x >= thr, False); cnt = c.sum(0)
                for m, n in enumerate(names):
                    r[f"area_km2_at_least_{thr}m | {n}"] = float(cell[c[m]].sum())
                r[f"area_km2_at_least_{thr}m | mean of the members"] = float(cell[np.nan_to_num(mean, nan=-1) >= thr].sum()); r[f"area_km2_at_least_{thr}m | all members"] = float(cell[cnt == M].sum()); r[f"area_km2_at_least_{thr}m | at least one member"] = float(cell[cnt >= 1].sum())
            wet = np.nan_to_num(hi, nan=-1) >= 0.1; sp = (hi - lo)[wet]; r["spread_m_mean_over_cells_with_0.1m_in_a_member"] = float(sp.mean()) if wet.any() else np.nan; r["spread_m_95th_percentile"] = float(np.percentile(sp, 95)) if wet.any() else np.nan
            r["area_km2_spread_above_0.25m"] = float(cell[wet & ((hi - lo) > 0.25)].sum()); area_rows.append(r)
            ti = tm.get_indexer([cycle + pd.Timedelta(hours=L)])[0]
            if ti >= 0:
                obs = np.maximum(np.asarray(vals[rs, ti], np.float64) - surf, 0); G = {n: at_gauges(D[m][L - 1]) for m, n in enumerate(names)}; G["mean of the members"] = at_gauges(mean)
                for n in R_:
                    G[n] = at_gauges(R_[n][L - 1])
                for k_, s in enumerate(site):
                    g_rows.append({"forecast_time_utc": cycle, "lead_h": L, "site": s, "observed_depth_m": obs[k_], **{f"depth_m | {n}": v[k_] for n, v in G.items()}})
            if L == 6:
                F[f"lead6_mean_{tag}"] = coarse(mean); F[f"lead6_spread_{tag}"] = coarse(np.where(wet, hi - lo, np.nan)); F[f"lead6_share_at_least_0.5m_{tag}"] = coarse(np.where(ok.any(0), (np.where(ok, x >= 0.5, False).sum(0) / M), np.nan))
        print(tag, "done", flush=True)
    A = pd.DataFrame(area_rows); A.to_csv(out / "area_by_time.csv", index=False); G = pd.DataFrame(g_rows); G.to_csv(out / "marsh_gauges.csv", index=False)
    cols = [c for c in G.columns if c.startswith("depth_m | ")]; rr = []
    if not len(G):
        print("no observations at the marsh gauges in the dataset for these forecast times: the maps are not scored there", flush=True)
    for L in (sorted(G.lead_h.unique()) if len(G) else []):
        g = G[G.lead_h == L]; q = g[["observed_depth_m"] + [c for c in cols if c.split("| ")[1] in names + ["mean of the members"]]].notna().all(1)
        for c in cols:
            qq = q & g[c].notna(); e = (g[c] - g.observed_depth_m)[qq]; rr.append({"lead_h": L, "depth_from": c.split("| ")[1], "pairs": int(qq.sum()), "forecast_times": int(g.forecast_time_utc[qq].nunique()), "observed_mean_depth_m": float(g.observed_depth_m[qq].mean()), "mean_error_m": float(e.mean()), "rmse_m": float(np.sqrt((e ** 2).mean()))})
    Rm = pd.DataFrame(rr); Rm.to_csv(out / "marsh_gauges_rmse.csv", index=False); pd.set_option("display.width", 250)
    if len(Rm):
        print(Rm[Rm.lead_h.isin([1, 3, 6])].round(3).to_string(index=False))
    P = np.stack(peak); ok = np.isfinite(P)
    with np.errstate(all="ignore"):
        pm = np.where(ok.any(0), np.where(ok, P, 0).sum(0) / np.maximum(ok.sum(0), 1), np.nan).astype(np.float32); sp = (np.nanmax(P, 0) - np.nanmin(P, 0)).astype(np.float32)
    o = netCDF4.Dataset(out / "ensemble_peak.nc", "w"); o.createDimension("lat", len(lat)); o.createDimension("lon", len(lon)); o.createDimension("member", M)
    o.createVariable("lat", "f8", ("lat",))[:] = lat; o.createVariable("lon", "f8", ("lon",))[:] = lon
    v = o.createVariable("peak_depth_mean_of_members", "f4", ("lat", "lon"), zlib=True, complevel=4, fill_value=np.nan); v[:] = pm; v.long_name = "mean over the members of the largest depth on land over the forecast times and leads 1 to 6 h (m)"
    v = o.createVariable("peak_depth_spread", "f4", ("lat", "lon"), zlib=True, complevel=4, fill_value=np.nan); v[:] = sp; v.long_name = "largest minus smallest member peak depth (m)"
    v = o.createVariable("peak_depth_member", "f4", ("member", "lat", "lon"), zlib=True, complevel=4, fill_value=np.nan); v[:] = P; v.long_name = "peak depth of every member (m)"
    for thr in a.thresholds:
        c = np.where(ok, P >= thr, False).sum(0).astype(np.int8); c[~ok.any(0)] = -1; v = o.createVariable(f"members_with_peak_at_least_{str(thr).replace('.', 'p')}m", "i1", ("lat", "lon"), zlib=True, complevel=4); v[:] = c; v.long_name = f"number of members whose peak depth reaches {thr} m (-1: no map)"
        F[f"peak_share_at_least_{thr}m"] = coarse(np.where(ok.any(0), np.where(ok, P >= thr, False).sum(0) / M, np.nan)); print(f"peak depth at least {thr} m: " + ", ".join(f"{n} {cell[np.where(ok[m], P[m] >= thr, False)].sum():.0f}" for m, n in enumerate(names)) + f"; all members {cell[c == M].sum():.0f}, at least one {cell[c >= 1].sum():.0f} km2")
    o.members = ", ".join(names); o.forecast_times = ", ".join(tags); o.title = "Flood map of the ensemble (trial): peak depth on land of the members and of their mean"; o.close()
    F["peak_mean"] = coarse(pm); F["peak_spread"] = coarse(np.where(np.nan_to_num(np.nanmax(P, 0), nan=-1) >= 0.1, sp, np.nan))
    for m, n in enumerate(names):
        F[f"peak_{n}"] = coarse(P[m])
    ny, nx = (len(lat) // 4) * 4, (len(lon) // 4) * 4; np.savez_compressed(out / "fields_400m.npz", lat=lat[:ny].reshape(-1, 4).mean(1), lon=lon[:nx].reshape(-1, 4).mean(1), members=np.array(names), tags=np.array(tags), **F)
    q = A[A.lead_h == 6]; print(q[["forecast_time_utc"] + [c for c in A.columns if c.startswith("area_km2_at_least_0.5m")] + ["spread_m_mean_over_cells_with_0.1m_in_a_member", "area_km2_spread_above_0.25m"]].round(2).to_string(index=False)); print("->", out)


if __name__ == "__main__":
    main()
