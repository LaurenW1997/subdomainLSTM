"""Flood map of the trial product over a storm, from a map of every hourly forecast: against observations at the gauges and against
the numerical model on land (read only).

--maps holds <forecast time>/floodmap.nc, marsh_sites.csv of floodmap_cycle.py, one forecast time per hour. For every valid hour v
and lead L (0 = the map of the readings, 1 .. 6 h) the map is that of the forecast issued at v - L.

At the gauges (observations):
  marsh gauges (CRMS, with a fitted level)   the fitted marsh level of marsh_sites.csv against the observed level, and the depth on
                                            the surveyed marsh surface against observed level minus that surface (not below zero)
  gauges in the water with a NAVD88 datum    the water level of the map (variable water_level) at the nearest cell with a level
                                            within --radius cells of the gauge, against the observed level in NAVD88; a gauge with
                                            no such cell is not compared. Control points of the mapping model are marked: the
                                            forecast at these gauges is what drives the map.
  for reference                              the forecast of the water-level model at the gauge itself (--forecasts, member --member),
                                            on the same hours
  Per gauge and lead: RMSE, mean difference, RMSE after the mean difference of the gauge is taken off, peak of the map minus
  observed peak. Summaries by type of station (--types) and over all gauges: median over the gauges and all hours together.
On land (numerical model, not an observation): depth of the map against the depth of the hindcast (--run; the archive holds the
depth on cells of the land model and the level on cells of the ocean model) on the cells where the map has a depth: per
forecast time and lead by where the depth comes from; and the peak depth over the storm per lead (as Table 1 of Bao et al., 2025).
Input : --maps DIR, --dataset DIR, --table CSV, --types CSV, --controls CSV, --marsh-model NPZ, --marsh-cells NPZ, --forecasts NPZ and
        --forecast-stations CSV of ensemble_products.py, --run NC, --ida DIR (grid), --code DIR (mapping_fit.py)
Output: --out DIR (new): gauges.csv, summary_by_type.csv, series.npz, land_by_time.csv, land_summary.csv, peak_table.csv,
        fields_400m.npz (peak depth of the map per lead and of the numerical model, largest of each 400 m block)
Usage (sv7): python floodmap_storm_score.py --maps DIR ... --out DIR --workers 12
"""
from __future__ import annotations

import argparse
import sys
import warnings
from multiprocessing import Pool
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

THR = (0.3, 0.5, 1.0); G = {}


def filled(v):
    return np.ma.filled(v.astype(np.float32), np.nan)


def numerical_depth(k):
    """Depth of the hindcast at hour index k: the archive holds the depth on land-model cells and the level on ocean-model cells."""
    r = netCDF4.Dataset(G["run"]); wl = filled(r["water_level"][k]); r.close(); return np.maximum(np.nan_to_num(np.where(G["roms"], wl + G["h"], wl)), 0), np.isfinite(wl)


def work(tags):
    cj, ci, gj, gi, mj, mi = G["cj"], G["ci"], G["gj"], G["gi"], G["mj"], G["mi"]; NG, K = cj.shape; out = []; peak = None; changed_cells = G["changed"]
    for tag in tags:
        d = netCDF4.Dataset(Path(G["maps"]) / tag / "floodmap.nc"); t0 = pd.Timestamp(d.forecast_time_utc); src = np.asarray(d["source"][:]); WL = filled(d["water_level"][:]); DP = filled(d["depth"][:]); d.close()
        peak = np.full((6,) + src.shape, np.nan, np.float16) if peak is None else peak
        lev = np.full((7, NG), np.nan, np.float32); dist = np.full(NG, -1, np.int16); csrc = np.full(NG, -1, np.int8); v0 = WL[0][cj, ci]; ok = np.isfinite(v0); first = np.where(ok.any(1), ok.argmax(1), -1)
        has = first >= 0; rows = np.arange(NG)[has]; fj, fi = cj[rows, first[has]], ci[rows, first[has]]; dist[has] = first[has]; csrc[has] = src[fj, fi]
        for L in range(7):
            lev[L, has] = WL[L][fj, fi]
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore"); dmap = np.stack([np.nanmedian(DP[L][mj, mi], 1) for L in range(7)])                # depth of the map around every marsh gauge
        st = []; cls = {"land with a depth": None, "marsh level fitted on observations": src == 1, "mapping model": src == 2, "near the marsh gauges on ground of 1 m or more (mapping model since the change)": changed_cells & (src == 2), "Atchafalaya floodway from its gauges": src == 6}
        for L in range(7):
            v = t0 + pd.Timedelta(hours=L); k = G["rt"].get_indexer([v])[0]
            if L >= 1:
                peak[L - 1] = np.fmax(peak[L - 1], DP[L].astype(np.float16))
            if k < 0:
                continue
            N, okn = numerical_depth(k); base = np.isfinite(DP[L]) & okn
            for cn, cm in cls.items():
                m = base if cm is None else base & cm; n_ = int(m.sum())
                if n_ == 0:
                    continue
                x, y = DP[L][m].astype(np.float64), N[m].astype(np.float64); e = x - y; r = {"forecast_time": tag, "lead_h": L, "valid_time": str(v), "cells_of": cn, "km2": n_ / 100, "sum_sq": float((e ** 2).sum()), "sum_diff": float(e.sum())}
                for th in THR:
                    r[f"map_deeper_than_{th}m_km2"] = float((x > th).sum() / 100); r[f"numerical_model_deeper_than_{th}m_km2"] = float((y > th).sum() / 100); r[f"both_deeper_than_{th}m_km2"] = float(((x > th) & (y > th)).sum() / 100)
                st.append(r)
        out.append((tag, t0, lev, dist, csrc, dmap, st))
    return out, peak


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("maps", "dataset", "table", "types", "controls", "marsh-model", "marsh-cells", "forecasts", "forecast-stations", "run", "ida", "code", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--member", default="HRRR"); ap.add_argument("--storm", default="Francine"); ap.add_argument("--radius", type=int, default=5); ap.add_argument("--marsh-radius", type=int, default=3); ap.add_argument("--below", type=float, default=1.0); ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; sys.path.insert(0, a.code)
    from mapping_fit import grid  # noqa: E402
    h, roms, lat, lon = grid(Path(a.ida)); NY, NX = h.shape; tags = sorted(p.name for p in Path(a.maps).iterdir() if (p / "floodmap.nc").exists()); t0s = pd.DatetimeIndex([pd.Timestamp(t) for t in tags]); assert len(tags) > 6 and (np.diff(t0s) == np.timedelta64(1, "h")).all(), "one forecast time per hour is needed"
    V = pd.date_range(t0s[0], t0s[-1] + pd.Timedelta(hours=6), freq="h"); r = netCDF4.Dataset(a.run); rt = pd.DatetimeIndex(pd.to_datetime(np.asarray(r["time"][:]), unit="h")); r.close(); print(f"{len(tags)} forecast times {t0s[0]} .. {t0s[-1]}; valid hours {V[0]} .. {V[-1]}; hindcast {rt[0]} .. {rt[-1]}", flush=True)
    # the gauges
    tab = pd.read_csv(a.table, dtype=str, keep_default_na=False); tab = tab[(tab.domain == "Louisiana100m_full") & (tab.to_navd88_add_m != "") & (tab.source != "CRMS")].reset_index(drop=True); ty = pd.read_csv(a.types, dtype=str); typ = {(s, i): t for s, i, t in zip(ty.source, ty.station_id, ty.type)}
    c = pd.read_csv(a.controls, dtype={"station_id": str}); ctrl = {(s, i) for s, i, u in zip(c.source, c.station_id, c.used) if u}; mm = np.load(a.marsh_model); inp = set(zip(mm["input_source"].astype(str), mm["input_station"].astype(str)))
    ds = pd.read_csv(Path(a.dataset) / "stations.csv", dtype={"station_id": str}); drow = {(s, i): k for s, i, k in zip(ds.source, ds.station_id, ds.row)}; tm = pd.DatetimeIndex(np.load(Path(a.dataset) / "time.npy")); vals = np.load(Path(a.dataset) / "values.npy", mmap_mode="r"); kv = tm.get_indexer(V); assert (kv >= 0).all()
    W = [{"source": q.source, "station_id": q.station_id, "name": q.name, "lat": float(q.lat), "lon": float(q.lon), "add": float(q.to_navd88_add_m)} for q in tab.itertuples() if (q.source, q.station_id) in drow]
    W = [w for w in W if lat[0] <= w["lat"] <= lat[-1] and lon[0] <= w["lon"] <= lon[-1]]; NG = len(W); gj = np.array([int(np.abs(lat - w["lat"]).argmin()) for w in W]); gi = np.array([int(np.abs(lon - w["lon"]).argmin()) for w in W])
    oj, oi = np.meshgrid(np.arange(-a.radius, a.radius + 1), np.arange(-a.radius, a.radius + 1), indexing="ij"); o = np.argsort(np.hypot(oj, oi).ravel(), kind="stable"); oj, oi = oj.ravel()[o], oi.ravel()[o]; near = np.hypot(oj, oi) <= a.radius; oj, oi = oj[near], oi[near]
    cj = np.clip(gj[:, None] + oj[None, :], 0, NY - 1); ci = np.clip(gi[:, None] + oi[None, :], 0, NX - 1); cell_dist = np.hypot(oj, oi) * 0.1
    fit = mm["fitted"].astype(bool); sites = [str(s) for s in mm["site"]]; ms = [k for k in np.where(fit)[0] if ("CRMS", sites[k]) in drow and np.isfinite(mm["marsh_surface"][k])]; sj = np.array([int(np.abs(lat - mm["lat"][k]).argmin()) for k in ms]); si = np.array([int(np.abs(lon - mm["lon"][k]).argmin()) for k in ms])
    pj, pi = np.meshgrid(np.arange(-a.marsh_radius, a.marsh_radius + 1), np.arange(-a.marsh_radius, a.marsh_radius + 1), indexing="ij"); mj = np.clip(sj[:, None] + pj.ravel()[None, :], 0, NY - 1); mi = np.clip(si[:, None] + pi.ravel()[None, :], 0, NX - 1)
    cz = np.load(a.marsh_cells); changed = np.zeros((NY, NX), bool); hi = -h[cz["jj"], cz["ii"]] >= a.below; changed[cz["jj"][hi], cz["ii"][hi]] = True
    G.update(maps=a.maps, run=a.run, roms=roms, h=h, rt=rt, cj=cj, ci=ci, gj=gj, gi=gi, mj=mj, mi=mi, changed=changed); print(f"gauges in the water with a NAVD88 datum: {NG}; marsh gauges with a fitted level: {len(ms)}", flush=True)
    chunks = [tags[k::a.workers] for k in range(a.workers)]
    with Pool(a.workers) as pool:
        res = pool.map(work, [ch for ch in chunks if ch])
    out.mkdir(parents=True); peak = np.full((6, NY, NX), np.nan, np.float16); per = {}
    for o_, pk in res:
        peak = np.fmax(peak, pk)
        for x in o_:
            per[x[0]] = x
    print("maps read", flush=True); T = len(V); LV = np.full((7, T, NG), np.nan, np.float32); DM = np.full((7, T, len(ms)), np.nan, np.float32); LM = np.full((7, T, len(ms)), np.nan, np.float32); land = []; dist = np.full(NG, -1); csrc = np.full(NG, -1)
    for tag in tags:
        _, t0, lev, dd, cs, dmap, st = per[tag]; k0 = V.get_indexer([t0])[0]; land += st; dist = np.where(dist < 0, dd, dist); csrc = np.where(csrc < 0, cs, csrc)
        S = pd.read_csv(Path(a.maps) / tag / "marsh_sites.csv").pivot(index="lead_h", columns="site", values="level_m")
        for L in range(7):
            LV[L, k0 + L] = lev[L]; DM[L, k0 + L] = dmap[L]; LM[L, k0 + L] = S.loc[L].reindex([sites[k] for k in ms]).to_numpy()
    OB = np.stack([np.asarray(vals[drow[(w["source"], w["station_id"])], kv], np.float32) + w["add"] for w in W], 1); OM = np.stack([np.asarray(vals[drow[("CRMS", sites[k])], kv], np.float32) for k in ms], 1); surf = mm["marsh_surface"][ms].astype(np.float32)
    # the forecast of the water-level model at the gauge itself
    z = np.load(a.forecasts, allow_pickle=True); fs = pd.read_csv(a.forecast_stations, dtype={"station_id": str}); mem = [str(x) for x in z["members"]].index(a.member); keep = np.array([str(x) == a.storm for x in z["storm"]]); zs = z["station"][keep]; zo = pd.DatetimeIndex(z["origin"][keep]); zf = z["forecast"][mem][keep]
    frow = {(s, i): k for s, i, k in zip(fs.source, fs.station_id, fs.row)} if "row" in fs.columns else {(s, i): k for k, (s, i) in enumerate(zip(fs.source, fs.station_id))}; FC = np.full((6, T, NG), np.nan, np.float32)
    for g, w in enumerate(W):
        k = frow.get((w["source"], w["station_id"]))
        if k is None:
            continue
        m = zs == k; ko = V.get_indexer(zo[m])
        for L in range(1, 7):
            q = (ko >= 0) & (ko + L < T); FC[L - 1, ko[q] + L, g] = zf[m][q, L - 1] + w["add"]

    def score(x, y, ref=None):
        ok = np.isfinite(x) & np.isfinite(y); n = int(ok.sum())
        if n < 12:
            return {"hours": n}
        e = (x - y)[ok]; r = {"hours": n, "rmse_m": float(np.sqrt((e ** 2).mean())), "mean_difference_m": float(e.mean()), "rmse_without_the_mean_difference_m": float(e.std()), "peak_minus_observed_peak_m": float(x[ok].max() - y[ok].max()), "sum_sq": float((e ** 2).sum())}
        if ref is not None:
            okr = ok & np.isfinite(ref); r["hours_with_the_forecast_at_the_gauge"] = int(okr.sum())
            if okr.sum() >= 12:
                r["rmse_m | forecast of the water-level model at the gauge"] = float(np.sqrt(((ref - y)[okr] ** 2).mean())); r["rmse_m | map, same hours"] = float(np.sqrt(((x - y)[okr] ** 2).mean()))
        return r

    rows = []
    for g, w in enumerate(W):
        key = (w["source"], w["station_id"]); base = {"source": w["source"], "station_id": w["station_id"], "name": w["name"], "lat": w["lat"], "lon": w["lon"], "type": typ.get(key, "not in the table of types"), "control_point_of_the_mapping_model": key in ctrl, "input_of_the_marsh_level": key in inp, "compared": "water level of the map", "distance_of_the_cell_km": float(cell_dist[dist[g]]) if dist[g] >= 0 else np.nan, "source_of_the_cell": int(csrc[g])}
        for L in range(7):
            rows.append({**base, "lead_h": L, **score(LV[L, :, g], OB[:, g], FC[L - 1, :, g] if L else None)})
    for n_, k in enumerate(ms):
        base = {"source": "CRMS", "station_id": sites[k], "name": sites[k], "lat": float(mm["lat"][k]), "lon": float(mm["lon"][k]), "type": typ.get(("CRMS", sites[k]), "marsh"), "control_point_of_the_mapping_model": False, "input_of_the_marsh_level": False, "compared": "marsh level fitted on observations", "distance_of_the_cell_km": 0.0, "source_of_the_cell": 1}
        od = np.maximum(OM[:, n_] - surf[n_], 0)
        for L in range(7):
            r = score(LM[L, :, n_], OM[:, n_]); d1 = score(np.maximum(LM[L, :, n_] - surf[n_], 0), od); d2 = score(DM[L, :, n_], od)
            rows.append({**base, "lead_h": L, **r, "rmse_m | depth on the surveyed marsh surface": d1.get("rmse_m"), "rmse_m | depth of the map around the gauge": d2.get("rmse_m")})
    Gz = pd.DataFrame(rows)
    for col in ("rmse_m", "sum_sq", "mean_difference_m", "rmse_without_the_mean_difference_m", "peak_minus_observed_peak_m", "rmse_m | forecast of the water-level model at the gauge", "rmse_m | map, same hours", "rmse_m | depth on the surveyed marsh surface", "rmse_m | depth of the map around the gauge"):
        Gz[col] = Gz[col].astype(float) if col in Gz else np.nan
    Gz.to_csv(out / "gauges.csv", index=False); ok = Gz[Gz.rmse_m.notna()]
    print(f"gauges in the water compared: {ok[(ok.lead_h == 6) & (ok.compared == 'water level of the map')].shape[0]} of {NG} (no water of the map within {a.radius * 0.1:.1f} km at {int((dist < 0).sum())}); marsh gauges compared: {ok[(ok.lead_h == 6) & (ok.source == 'CRMS')].shape[0]}", flush=True)

    def summ(g):
        r = {"gauges": len(g), "rmse_m | median of the gauges": g.rmse_m.median(), "rmse_m | all hours together": float(np.sqrt(g.sum_sq.sum() / g.hours.sum())), "mean_difference_m | median of the gauges": g.mean_difference_m.median(), "rmse_without_the_mean_difference_m | median of the gauges": g.rmse_without_the_mean_difference_m.median(), "peak_minus_observed_peak_m | median of the gauges": g.peak_minus_observed_peak_m.median()}
        f = g[g["rmse_m | forecast of the water-level model at the gauge"].notna()]
        r["gauges_with_a_forecast_of_the_water_level_model"] = len(f); r["rmse_m | forecast of the water-level model at the gauge, median"] = f["rmse_m | forecast of the water-level model at the gauge"].median(); r["rmse_m | map at the same gauges and hours, median"] = f["rmse_m | map, same hours"].median()
        r["rmse_m | depth on the surveyed marsh surface, median"] = g["rmse_m | depth on the surveyed marsh surface"].median(); r["rmse_m | depth of the map around the gauge, median"] = g["rmse_m | depth of the map around the gauge"].median()
        return pd.Series(r)

    groups = {"all gauges": ok.index == ok.index, "gauges in the water, control points of the mapping model": (ok.compared == "water level of the map") & ok.control_point_of_the_mapping_model, "gauges in the water, not control points": (ok.compared == "water level of the map") & ~ok.control_point_of_the_mapping_model}
    for t in sorted(ok.type.unique()):
        groups[f"type: {t}"] = ok.type == t
        if ((ok.type == t) & (ok.compared == "water level of the map") & ~ok.control_point_of_the_mapping_model).any() and ((ok.type == t) & ok.control_point_of_the_mapping_model).any():
            groups[f"type: {t}, not control points"] = (ok.type == t) & ~ok.control_point_of_the_mapping_model
    Sm = pd.concat([ok[m].groupby("lead_h").apply(summ).assign(group=n).reset_index() for n, m in groups.items()], ignore_index=True); Sm = Sm[["group", "lead_h"] + [c_ for c_ in Sm.columns if c_ not in ("group", "lead_h")]]; Sm.to_csv(out / "summary_by_type.csv", index=False)
    pd.set_option("display.width", 320); pd.set_option("display.max_rows", 400); pd.set_option("display.max_columns", 30); short = {"rmse_m | median of the gauges": "rmse_med", "rmse_m | all hours together": "rmse_all", "mean_difference_m | median of the gauges": "mean_diff", "rmse_without_the_mean_difference_m | median of the gauges": "rmse_no_mean", "peak_minus_observed_peak_m | median of the gauges": "peak_diff", "gauges_with_a_forecast_of_the_water_level_model": "n_fc", "rmse_m | forecast of the water-level model at the gauge, median": "rmse_lstm", "rmse_m | map at the same gauges and hours, median": "rmse_map_same"}
    print(Sm[Sm.lead_h.isin([0, 1, 3, 6])].rename(columns=short)[["group", "lead_h", "gauges"] + list(short.values())].round(3).to_string(index=False), flush=True)
    np.savez_compressed(out / "series.npz", valid=np.array(V.strftime("%Y-%m-%d %H:%M")), water_source=np.array([w["source"] for w in W]), water_station_id=np.array([w["station_id"] for w in W]), water_name=np.array([w["name"] for w in W]), water_observed_navd88=OB, water_level_of_the_map=LV, water_forecast_at_the_gauge=FC,
                        marsh_site=np.array([sites[k] for k in ms]), marsh_observed=OM, marsh_level_of_the_map=LM, marsh_surface=surf, marsh_depth_of_the_map_around_the_gauge=DM)
    # land against the numerical model
    Ld = pd.DataFrame(land); Ld["rmse_m"] = np.sqrt(Ld.sum_sq / (Ld.km2 * 100)); Ld["mean_difference_m"] = Ld.sum_diff / (Ld.km2 * 100); Ld.to_csv(out / "land_by_time.csv", index=False)
    agg = Ld.groupby(["cells_of", "lead_h"]).agg(forecast_times=("km2", "size"), km2=("km2", "mean"), sum_sq=("sum_sq", "sum"), sum_diff=("sum_diff", "sum"), cells=("km2", lambda x: x.sum() * 100), **{f"{w}_deeper_than_{th}m_km2 | mean of the hours": (f"{w}_deeper_than_{th}m_km2", "mean") for th in THR for w in ("map", "numerical_model", "both")}).reset_index()
    agg["rmse_m"] = np.sqrt(agg.sum_sq / agg.cells); agg["mean_difference_m"] = agg.sum_diff / agg.cells; agg = agg.drop(columns=["sum_sq", "sum_diff", "cells"]); agg.to_csv(out / "land_summary.csv", index=False)
    print(agg[agg.lead_h.isin([0, 1, 3, 6])][["cells_of", "lead_h", "forecast_times", "km2", "rmse_m", "mean_difference_m", "map_deeper_than_0.5m_km2 | mean of the hours", "numerical_model_deeper_than_0.5m_km2 | mean of the hours", "both_deeper_than_0.5m_km2 | mean of the hours"]].round(3).to_string(index=False), flush=True)
    # peak depth over the storm, per lead (cells where the map has a depth)
    G["run"] = a.run; pk_rows = []; ny, nx = NY // 4 * 4, NX // 4 * 4; blk = lambda q: np.nanmax(np.where(np.isfinite(q), q, -1.0)[:ny, :nx].reshape(ny // 4, 4, nx // 4, 4), (1, 3)); F = {"lat": lat[:ny].reshape(-1, 4).mean(1), "lon": lon[:nx].reshape(-1, 4).mean(1)}
    d = netCDF4.Dataset(Path(a.maps) / tags[0] / "floodmap.nc"); src = np.asarray(d["source"][:]); d.close(); F["land_with_a_depth_share"] = np.isin(src, [1, 2, 6])[:ny, :nx].reshape(ny // 4, 4, nx // 4, 4).mean((1, 3)).astype(np.float32); NP = {}
    for L in range(1, 7):
        ks = rt.get_indexer(t0s + pd.Timedelta(hours=L)); ks = ks[ks >= 0]; key = (int(ks[0]), int(ks[-1]))
        if key not in NP:
            pn = np.zeros((NY, NX), np.float32); okn = np.zeros((NY, NX), bool)
            for k in ks:
                n_, o2 = numerical_depth(k); pn = np.maximum(pn, n_); okn |= o2
            NP = {key: (pn, okn)}
        pn, okn = NP[key]; x = peak[L - 1].astype(np.float32); m = np.isfinite(x) & okn; e = (x - pn)[m].astype(np.float64); r = {"lead_h": L, "km2": float(m.sum() / 100), "rmse_of_the_peak_depth_m": float(np.sqrt((e ** 2).mean())), "mean_difference_m": float(e.mean())}
        w = m & ((x > 0.1) | (pn > 0.1)); e2 = (x - pn)[w].astype(np.float64); r["km2_where_either_is_deeper_than_0.1m"] = float(w.sum() / 100); r["rmse_of_the_peak_depth_there_m"] = float(np.sqrt((e2 ** 2).mean()))
        for th in THR:
            r[f"map_peak_deeper_than_{th}m_km2"] = float((x[m] > th).sum() / 100); r[f"numerical_model_peak_deeper_than_{th}m_km2"] = float((pn[m] > th).sum() / 100); r[f"both_deeper_than_{th}m_km2"] = float(((x[m] > th) & (pn[m] > th)).sum() / 100)
        pk_rows.append(r); F[f"peak_of_the_map_lead_{L}h"] = blk(np.where(m, x, np.nan)).astype(np.float32)
        if L in (1, 6):
            F[f"peak_of_the_numerical_model_hours_of_lead_{L}h"] = blk(np.where(m, pn, np.nan)).astype(np.float32)
    Pk = pd.DataFrame(pk_rows); Pk.to_csv(out / "peak_table.csv", index=False); print(Pk.round(3).to_string(index=False)); np.savez_compressed(out / "fields_400m.npz", **F); print("->", out)


if __name__ == "__main__":
    main()
