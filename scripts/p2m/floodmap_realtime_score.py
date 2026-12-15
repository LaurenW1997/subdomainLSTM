"""Flood map trial in real time, from a forecast and a map of every hour: against the readings that came in afterwards (read only).

--maps holds <forecast time>/floodmap.nc of floodmap_cycle.py and --forecasts <forecast time>/forecast.csv of forecast.py, one
forecast time per hour (floodmap_realtime_hourly.sh). For every valid hour v and lead L (0 = the map of the readings, 1 .. 6 h)
the forecast and the map are those issued at v - L. The observations are the readings of --levels (fetch_levels_span.py, fetched
after the last valid hour), as hourly values on the hour like the forecast uses them.

Two things are compared with the observations:
  the forecast of the water-level model   at every station with a forecast, all three domains, on the datum of the station
                                          (this is the input of the map)
  the water level of the map              at the gauges in the water of Louisiana100m with a NAVD88 datum: the variable
                                          water_level at the nearest cell with a level within --radius cells of the gauge, against
                                          the observed level in NAVD88; a gauge with no such cell is not compared. Control points of
                                          the mapping model are marked: the forecast at these gauges is what drives the map.
The depth on land cannot be compared in real time: the marsh gauges (CRMS) are not real-time.
Per gauge and lead: hours, RMSE, mean difference. Summaries over the gauges give the mean of the RMSE of the gauges next to the
median, the RMSE of all gauges and hours together and the largest gauge. A gauge needs --min-hours hours with both values.
--drop SOURCE:ID ... leaves gauges out of every number (gauges the map does not use).
Input : --maps DIR, --forecasts DIR, --levels PKL, --table CSV (to_navd88_add_m), --types CSV, --controls CSV, --marsh-model NPZ,
        --ida DIR (grid), --code DIR (mapping_fit.py), --common DIR (common.py with to_hourly)
Output: --out DIR (new): forecast_by_gauge.csv, forecast_summary.csv, forecast_by_forecast_time.csv, gauges.csv (the map, per gauge
        and lead), summary_by_type.csv, series.npz (as floodmap_storm_score.py writes it, for floodmap_storm_score_fig.py
        --only-stations), forecast_series.npz (observed and forecast at chosen stations of all domains, --keep)
Usage (sv7): python floodmap_realtime_score.py --maps DIR --forecasts DIR --levels PKL ... --out DIR --workers 12
"""
from __future__ import annotations

import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

G = {}


def work(tags):
    cj, ci = G["cj"], G["ci"]; NG = cj.shape[0]; out = []
    for tag in tags:
        d = netCDF4.Dataset(Path(G["maps"]) / tag / "floodmap.nc"); t0 = pd.Timestamp(d.forecast_time_utc); src = np.asarray(d["source"][:]); WL = np.ma.filled(d["water_level"][:].astype(np.float32), np.nan); d.close()
        lev = np.full((7, NG), np.nan, np.float32); dist = np.full(NG, -1, np.int16); csrc = np.full(NG, -1, np.int8); ok = np.isfinite(WL[0][cj, ci]); first = np.where(ok.any(1), ok.argmax(1), -1)
        has = first >= 0; rows = np.arange(NG)[has]; fj, fi = cj[rows, first[has]], ci[rows, first[has]]; dist[has] = first[has]; csrc[has] = src[fj, fi]
        for L in range(7):
            lev[L, has] = WL[L][fj, fi]
        out.append((tag, t0, lev, dist, csrc))
    return out


def score(x, y, need):
    ok = np.isfinite(x) & np.isfinite(y); n = int(ok.sum())
    if n < need:
        return {"hours": n}
    e = (x - y)[ok]
    return {"hours": n, "rmse_m": float(np.sqrt((e ** 2).mean())), "mean_difference_m": float(e.mean()), "rmse_without_the_mean_difference_m": float(e.std()), "largest_difference_m": float(np.abs(e).max()), "sum_sq": float((e ** 2).sum())}


def summ(g):
    return pd.Series({"gauges": len(g), "rmse_m | mean of the gauges": g.rmse_m.mean(), "rmse_m | median of the gauges": g.rmse_m.median(), "rmse_m | all gauges and hours together": float(np.sqrt(g.sum_sq.sum() / g.hours.sum())),
                      "rmse_m | largest gauge": g.rmse_m.max(), "mean_difference_m | mean of the gauges": g.mean_difference_m.mean(), "mean_difference_m | median of the gauges": g.mean_difference_m.median()})


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("maps", "forecasts", "levels", "table", "types", "controls", "marsh-model", "ida", "code", "common", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--drop", nargs="*", default=[]); ap.add_argument("--keep", nargs="*", default=[], help="station ids whose forecast series are saved for the figures")
    ap.add_argument("--radius", type=int, default=5); ap.add_argument("--min-hours", type=int, default=12); ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; sys.path.insert(0, a.code); sys.path.insert(0, a.common)
    from common import to_hourly  # noqa: E402
    from mapping_fit import grid  # noqa: E402
    h, roms, lat, lon = grid(Path(a.ida)); NY, NX = h.shape; drop = {tuple(x.split(":", 1)) for x in a.drop}
    tags = sorted(p.name for p in Path(a.maps).iterdir() if (p / "floodmap.nc").exists() and (Path(a.forecasts) / p.name / "forecast.csv").exists()); t0s = pd.DatetimeIndex([pd.Timestamp(t) for t in tags])
    assert len(tags) > 6 and (np.diff(t0s) == np.timedelta64(1, "h")).all(), "one forecast time per hour is needed"
    V = pd.date_range(t0s[0], t0s[-1] + pd.Timedelta(hours=6), freq="h"); T = len(V); print(f"{len(tags)} forecast times {t0s[0]} .. {t0s[-1]}; valid hours {V[0]} .. {V[-1]}", flush=True)
    series = pd.read_pickle(a.levels); obs = {k: to_hourly(s).reindex(V).to_numpy(np.float32) for k, s in series.items() if len(s)}; print(f"readings: {len(obs)} stations, to {max(s.index.max() for s in series.values() if len(s))}", flush=True)
    ty = pd.read_csv(a.types, dtype=str); typ = {(s, i): t for s, i, t in zip(ty.source, ty.station_id, ty.type)}
    c = pd.read_csv(a.controls, dtype={"station_id": str}); ctrl = {(s, i) for s, i, u in zip(c.source, c.station_id, c.used) if u}; mm = np.load(a.marsh_model); inp = set(zip(mm["input_source"].astype(str), mm["input_station"].astype(str)))

    # ---- the forecast of the water-level model at every station with a forecast
    F = {}; meta = {}
    for tag, t0 in zip(tags, t0s):
        f = pd.read_csv(Path(a.forecasts) / tag / "forecast.csv", dtype={"station_id": str}); f = f[f.status == "ok"]; k0 = V.get_indexer([t0])[0]
        for q in f.itertuples():
            key = (q.source, q.station_id)
            if key in drop:
                continue
            if key not in F:
                F[key] = np.full((6, T), np.nan, np.float32); meta[key] = (q.name, q.domains, float(q.lat), float(q.lon))
            for L in range(1, 7):
                F[key][L - 1, k0 + L] = getattr(q, f"fcst_{L}h_m")
    keys = sorted(F); rows = []; nan = np.full(T, np.nan, np.float32)
    for key in keys:
        base = {"source": key[0], "station_id": key[1], "name": meta[key][0], "domains": meta[key][1], "type": typ.get(key, "not in the table of types"), "control_point_of_the_mapping_model": key in ctrl, "input_of_the_marsh_level": key in inp}
        for L in range(1, 7):
            rows.append({**base, "lead_h": L, **score(F[key][L - 1], obs.get(key, nan), a.min_hours)})
    Fg = pd.DataFrame(rows); out.mkdir(parents=True); Fg.to_csv(out / "forecast_by_gauge.csv", index=False); ok = Fg[Fg.rmse_m.notna()]
    groups = {"all stations with a forecast": ok.index == ok.index, "30 control points of the mapping model": ok.control_point_of_the_mapping_model.to_numpy(), "gauges behind the marsh level": ok.input_of_the_marsh_level.to_numpy()}
    for dom in ("Louisiana100m", "Galveston100m", "Texas100m"):
        groups[f"domain: {dom}"] = ok.domains.astype(str).str.contains(dom).to_numpy()
    for t in sorted(ok.type.unique()):
        groups[f"type: {t}"] = (ok.type == t).to_numpy()
    Sm = pd.concat([ok[m].groupby("lead_h").apply(summ).assign(group=n).reset_index() for n, m in groups.items() if m.any()], ignore_index=True); Sm = Sm[["group", "lead_h"] + [c_ for c_ in Sm.columns if c_ not in ("group", "lead_h")]]; Sm.to_csv(out / "forecast_summary.csv", index=False)
    pd.set_option("display.width", 320); pd.set_option("display.max_rows", 400); pd.set_option("display.max_columns", 30)
    short = {"rmse_m | mean of the gauges": "rmse_mean", "rmse_m | median of the gauges": "rmse_median", "rmse_m | all gauges and hours together": "rmse_together", "rmse_m | largest gauge": "rmse_largest", "mean_difference_m | mean of the gauges": "diff_mean", "mean_difference_m | median of the gauges": "diff_median"}
    print("\nforecast of the water-level model (m)"); print(Sm[Sm.lead_h.isin([1, 3, 6])].rename(columns=short).round(3).to_string(index=False), flush=True)
    bt = []                                            # per forecast time: RMSE over the stations (the score of the runs on a schedule)
    for gname, sel in (("all stations with a forecast", keys), ("30 control points of the mapping model", [k for k in keys if k in ctrl]), ("gauges behind the marsh level", [k for k in keys if k in inp])):
        FA = np.stack([F[k] for k in sel], 2); OA = np.stack([obs.get(k, nan) for k in sel], 1)
        for n_, t0 in enumerate(t0s):
            k0 = V.get_indexer([t0])[0]
            for L in range(1, 7):
                e = FA[L - 1, k0 + L] - OA[k0 + L]; e = e[np.isfinite(e)]
                if len(e):
                    bt.append({"forecast_time_utc": str(t0), "lead_h": L, "stations": gname, "n": len(e), "rmse_cm": 100 * float(np.sqrt((e ** 2).mean())), "mean_error_cm": 100 * float(e.mean()), "largest_abs_error_cm": 100 * float(np.abs(e).max())})
    Bt = pd.DataFrame(bt); Bt.to_csv(out / "forecast_by_forecast_time.csv", index=False)
    print("\nper forecast time, RMSE over the stations (cm): mean / median / largest of the forecast times"); print(Bt.groupby(["stations", "lead_h"]).rmse_cm.agg(["count", "mean", "median", "max"]).round(1).to_string(), flush=True)
    kp = [k for k in keys if k[1] in set(a.keep)]
    np.savez_compressed(out / "forecast_series.npz", valid=np.array(V.strftime("%Y-%m-%d %H:%M")), source=np.array([k[0] for k in kp]), station_id=np.array([k[1] for k in kp]), name=np.array([meta[k][0] for k in kp]), domains=np.array([str(meta[k][1]) for k in kp]),
                        observed=np.stack([obs.get(k, nan) for k in kp], 1) if kp else np.zeros((T, 0)), forecast=np.stack([F[k] for k in kp], 2) if kp else np.zeros((6, T, 0)))

    # ---- the water level of the map at the gauges in the water
    tab = pd.read_csv(a.table, dtype=str, keep_default_na=False); tab = tab[(tab.domain == "Louisiana100m_full") & (tab.to_navd88_add_m != "") & (tab.source != "CRMS")].reset_index(drop=True)
    W = [{"source": q.source, "station_id": q.station_id, "name": q.name, "lat": float(q.lat), "lon": float(q.lon), "add": float(q.to_navd88_add_m)} for q in tab.itertuples() if (q.source, q.station_id) in obs and (q.source, q.station_id) not in drop]
    W = [w for w in W if lat[0] <= w["lat"] <= lat[-1] and lon[0] <= w["lon"] <= lon[-1]]; NG = len(W); gj = np.array([int(np.abs(lat - w["lat"]).argmin()) for w in W]); gi = np.array([int(np.abs(lon - w["lon"]).argmin()) for w in W])
    oj, oi = np.meshgrid(np.arange(-a.radius, a.radius + 1), np.arange(-a.radius, a.radius + 1), indexing="ij"); o = np.argsort(np.hypot(oj, oi).ravel(), kind="stable"); oj, oi = oj.ravel()[o], oi.ravel()[o]; near = np.hypot(oj, oi) <= a.radius; oj, oi = oj[near], oi[near]
    cj = np.clip(gj[:, None] + oj[None, :], 0, NY - 1); ci = np.clip(gi[:, None] + oi[None, :], 0, NX - 1); cell_dist = np.hypot(oj, oi) * 0.1; G.update(maps=a.maps, cj=cj, ci=ci)
    print(f"\ngauges in the water of Louisiana100m with a NAVD88 datum and readings: {NG}", flush=True); chunks = [tags[k::a.workers] for k in range(a.workers)]
    with Pool(a.workers) as pool:
        res = pool.map(work, [ch for ch in chunks if ch])
    LV = np.full((7, T, NG), np.nan, np.float32); dist = np.full(NG, -1); csrc = np.full(NG, -1)
    for o_ in res:
        for tag, t0, lev, dd, cs in o_:
            k0 = V.get_indexer([t0])[0]; dist = np.where(dist < 0, dd, dist); csrc = np.where(csrc < 0, cs, csrc)
            for L in range(7):
                LV[L, k0 + L] = lev[L]
    OB = np.stack([obs[(w["source"], w["station_id"])] + w["add"] for w in W], 1); FC = np.full((6, T, NG), np.nan, np.float32)
    for g, w in enumerate(W):
        if (w["source"], w["station_id"]) in F:
            FC[:, :, g] = F[(w["source"], w["station_id"])] + w["add"]
    rows = []
    for g, w in enumerate(W):
        key = (w["source"], w["station_id"]); base = {"source": w["source"], "station_id": w["station_id"], "name": w["name"], "lat": w["lat"], "lon": w["lon"], "type": typ.get(key, "not in the table of types"), "control_point_of_the_mapping_model": key in ctrl, "input_of_the_marsh_level": key in inp,
                                                      "distance_of_the_cell_km": float(cell_dist[dist[g]]) if dist[g] >= 0 else np.nan, "source_of_the_cell": int(csrc[g])}
        for L in range(7):
            r = score(LV[L, :, g], OB[:, g], a.min_hours)
            if L and "rmse_m" in r:
                both = np.where(np.isfinite(LV[L, :, g]), FC[L - 1, :, g], np.nan); f = score(both, OB[:, g], a.min_hours); r["rmse_m | forecast of the water-level model at the gauge, same hours"] = f.get("rmse_m", np.nan)
            rows.append({**base, "lead_h": L, **r})
    Gz = pd.DataFrame(rows); Gz.to_csv(out / "gauges.csv", index=False); ok = Gz[Gz.rmse_m.notna()]
    print(f"compared: {ok[ok.lead_h == 6].shape[0]} of {NG} (no water of the map within {a.radius * 0.1:.1f} km at {int((dist < 0).sum())})", flush=True)

    def summ_map(g):
        s = summ(g); f = g["rmse_m | forecast of the water-level model at the gauge, same hours"] if "rmse_m | forecast of the water-level model at the gauge, same hours" in g else pd.Series(dtype=float); f = f.dropna()
        s["gauges with a forecast of the water-level model"] = len(f); s["forecast at the gauge, same hours | mean of the gauges"] = f.mean(); s["forecast at the gauge, same hours | median of the gauges"] = f.median()
        return s

    groups = {"all gauges in the water": ok.index == ok.index, "control points of the mapping model": ok.control_point_of_the_mapping_model.to_numpy(), "not control points": ~ok.control_point_of_the_mapping_model.to_numpy()}
    for t in sorted(ok.type.unique()):
        groups[f"type: {t}"] = (ok.type == t).to_numpy()
        if ((ok.type == t) & ~ok.control_point_of_the_mapping_model).any() and ((ok.type == t) & ok.control_point_of_the_mapping_model).any():
            groups[f"type: {t}, not control points"] = ((ok.type == t) & ~ok.control_point_of_the_mapping_model).to_numpy()
    Sm = pd.concat([ok[m].groupby("lead_h").apply(summ_map).assign(group=n).reset_index() for n, m in groups.items() if m.any()], ignore_index=True); Sm = Sm[["group", "lead_h"] + [c_ for c_ in Sm.columns if c_ not in ("group", "lead_h")]]; Sm.to_csv(out / "summary_by_type.csv", index=False)
    short.update({"gauges with a forecast of the water-level model": "n_fc", "forecast at the gauge, same hours | mean of the gauges": "fc_mean", "forecast at the gauge, same hours | median of the gauges": "fc_median"})
    print("\nwater level of the map at the gauges (m)"); print(Sm[Sm.lead_h.isin([0, 1, 3, 6])].rename(columns=short).round(3).to_string(index=False), flush=True)
    print("\nthe ten largest gauges at 6 h"); print(ok[ok.lead_h == 6].nlargest(10, "rmse_m")[["station_id", "name", "type", "control_point_of_the_mapping_model", "hours", "rmse_m", "mean_difference_m", "rmse_m | forecast of the water-level model at the gauge, same hours"]].round(3).to_string(index=False))
    e = np.zeros((7, T, 0), np.float32)
    np.savez_compressed(out / "series.npz", valid=np.array(V.strftime("%Y-%m-%d %H:%M")), water_source=np.array([w["source"] for w in W]), water_station_id=np.array([w["station_id"] for w in W]), water_name=np.array([w["name"] for w in W]), water_observed_navd88=OB, water_level_of_the_map=LV, water_forecast_at_the_gauge=FC,
                        marsh_site=np.array([], dtype=str), marsh_observed=e[0], marsh_level_of_the_map=e, marsh_surface=np.zeros(0, np.float32), marsh_depth_of_the_map_around_the_gauge=e)
    print("->", out)


if __name__ == "__main__":
    main()
