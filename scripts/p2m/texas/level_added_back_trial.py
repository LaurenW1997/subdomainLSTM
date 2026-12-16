"""Flood map, Texas100m: trial of a fixed level added back to the inputs of the mapping model (offline; not in the demo).

The sea of the Harvey run the mapping model was trained on lies below the observed sea (NAVD88): at the 10 tide gauges among the
control points 0.35 m in the 48 h before the storm, 0.33 m in the last 72 h, 0.37 m over the whole run. The inputs are moved to
the level of the numerical model by the offset of every control point, so the map comes out at that level. As in Louisiana100m
(0.35 m there, for the same reason) the trial adds a fixed amount back to the inputs, without a new fit:
  as it is                   nothing added (the first version)
  every control point        --add at all control points (what the product of Louisiana100m does)
  tide gauges only           --add at the NOAA tide gauges among the control points, the river gauges as they are
Checked without a numerical model run:
  Beryl (not in any training)  map from the observed levels and from the 6 h forecasts (inputs of forecast_inputs_for_the_map.py):
     tide gauges   hourly level of the map at the cell of the gauge against the observed level in NAVD88 (mean difference, RMSE)
     river gauges  how much the level of the map at the cell of the gauge moves
     land          peak depth of every land cell with a model: area above 0.3 / 0.5 / 1.0 m; flooded land in the first 48 h
  a real-time forecast time    --realtime inputs.csv of floodmap_cycle_packed.py and --forecast forecast.csv: level of the map at the
     tide gauges against the last observation; land above 0.3 m 6 h ahead
Input : --model, --land, --grid (Texas100m), --controls DIR (controls_used.csv of the control points, in the order of the model),
        --gauges CSV (controls_used.csv of all gauges with a cell), --beryl NPZ, --realtime CSV, --forecast CSV
Output: --out DIR (new): tide_gauges_beryl.csv, summary.csv, land.csv, realtime_tide_gauges.csv, peaks_400m.npz (peak depth of Beryl
        from the observed levels per variant, largest of each 4 x 4 cells), gauge_levels.npz (hourly level of the map at the cell of
        every gauge [variant, series, hour, gauge] and the observed levels), summary.txt
Usage : python level_added_back_trial.py --add 0.35 --model FILE --land FILE --grid FILE --controls DIR --gauges FILE --beryl FILE --realtime FILE --forecast FILE --out DIR
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p2m_paper_v3 import predict  # noqa: E402

ap = argparse.ArgumentParser()
for k in ("model", "land", "grid", "controls", "gauges", "beryl", "realtime", "forecast", "out"):
    ap.add_argument(f"--{k}", required=True)
ap.add_argument("--add", type=float, default=0.35); ap.add_argument("--chunk", type=int, default=100000); a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time(); L = []


def say(s=""):
    print(s, flush=True); L.append(s)


z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); g = np.load(a.grid); h = g["h"]; NY, NX = h.shape; land = np.load(a.land)["land"]
U = pd.read_csv(Path(a.controls) / "controls_used.csv", dtype={"station_id": str}); P = len(U); tideC = (U.source == "NOAA_COOPS").to_numpy(); assert P == len(model["xmean"])
VAR = {"as it is": np.zeros(P), "every control point": np.full(P, a.add), "tide gauges only": np.where(tideC, a.add, 0.0)}
jj, ii = model["jj"].astype(np.int64), model["ii"].astype(np.int64); has = model["model"] > 0; where = np.full(NY * NX, -1, np.int64); where[jj * NX + ii] = np.arange(len(jj)); ld = land[jj, ii] & has; selL = np.where(ld)[0]
say(f"Texas100m, amount added back {a.add} m; control points {P} ({int(tideC.sum())} tide gauges); land cells with a model {len(selL) / 100:,.0f} km2")

# Beryl
q = np.load(a.beryl); names = [str(s) for s in q["series"]]; X = q["input"].astype(np.float64); T = X.shape[1]; assert [str(s) for s in q["station_id"]] == list(U.station_id) and names[0] == "observed" and names[6] == "lead_6h"
Gz = pd.read_csv(a.gauges, dtype={"station_id": str}); assert list(Gz.station_id) == [str(s) for s in q["gauge_station_id"]]; gj, gi = q["gauge_best_j"].astype(int), q["gauge_best_i"].astype(int); isc = q["gauge_is_control_point"].astype(bool)
idx = where[gj * NX + gi]; okg = (idx >= 0) & has[np.maximum(idx, 0)]; bed = -h[gj, gi].astype(np.float64); offg = (Gz.to_navd88_add_m.fillna(0) + Gz.best_bias_m).to_numpy(float)
obs_frame = q["gauge_observed"].astype(np.float64); obs_navd = obs_frame - Gz.best_bias_m.to_numpy(float)[None, :]; tide = (Gz.source == "NOAA_COOPS").to_numpy() & Gz.datum_known.to_numpy(bool) & okg; river = (Gz.source == "USGS").to_numpy() & okg
lev = {}
for v, add in VAR.items():
    for s in range(7):
        p = np.zeros((T, len(Gz)), np.float32); d = np.nan_to_num(predict(model, X[s] + add[None, :], idx[okg])); d[d <= wet] = 0; p[:, okg] = d; lev[v, names[s]] = np.where(p > 0, p + bed[None, :], bed[None, :])
rows = []
for n in np.where(tide)[0]:
    m = np.isfinite(obs_navd[:, n])
    if m.sum() < 24:
        continue
    for (v, s), lv in ((k, x) for k, x in lev.items() if k[1] in ("observed", "lead_6h")):
        e = lv[m, n] - obs_navd[m, n]; rows.append({"station_id": Gz.station_id[n], "name": Gz.name[n], "control_point": bool(isc[n]), "offset_in_harvey_m": Gz.best_bias_m[n], "variant": v, "series": s, "hours": int(m.sum()), "mean_difference_m": e.mean(), "rmse_m": np.sqrt((e ** 2).mean()),
                                            "rmse_without_the_mean_m": e.std(), "peak_map_minus_observed_m": lv[:, n].max() - np.nanmax(obs_navd[:, n])})
TG = pd.DataFrame(rows); TG.to_csv(out / "tide_gauges_beryl.csv", index=False); S = []
np.savez_compressed(out / "gauge_levels.npz", times=q["times"], series=np.array(names), variants=np.array(list(VAR)), station_id=Gz.station_id.to_numpy(str), name=Gz.name.to_numpy(str), source=Gz.source.to_numpy(str),
                    level=np.stack([np.stack([lev[v, n] for n in names]) for v in VAR]).astype(np.float32), observed_navd88=np.where(Gz.datum_known.to_numpy(bool)[None, :], obs_navd, np.nan), observed_moved_by_the_offset_of_the_gauge=obs_frame,
                    control_point=isc, cell_has_a_model=okg, tide_gauge_with_a_datum=tide, river_gauge=river, add=a.add)
say("\nBeryl, tide gauges: hourly level of the map at the cell of the gauge against the observed level (NAVD88); mean / median over the gauges")
for cp, gname in ((True, "control points"), (False, "not control points")):
    for s in ("observed", "lead_6h"):
        for v in VAR:
            x = TG[(TG.control_point == cp) & (TG.series == s) & (TG.variant == v)]; r = {"storm": "Beryl", "gauges": f"tide gauges, {gname}", "n": len(x), "map fed with": s, "variant": v}
            for c in ("mean_difference_m", "rmse_m", "rmse_without_the_mean_m", "peak_map_minus_observed_m"):
                r[c + " | mean"] = x[c].mean(); r[c + " | median"] = x[c].median()
            S.append(r); say(f"  {gname:18s} ({len(x):2d})  fed with {s:8s}  {v:20s}  mean difference {x.mean_difference_m.mean():+.2f} / {x.mean_difference_m.median():+.2f} m   RMSE {x.rmse_m.mean():.2f} / {x.rmse_m.median():.2f} m   peak {x.peak_map_minus_observed_m.mean():+.2f} / {x.peak_map_minus_observed_m.median():+.2f} m")
say("\nBeryl, river and canal gauges: level of the map at the cell of the gauge, change against 'as it is' (map fed with observed levels); RMSE against observed + offset of the gauge, mean / median")
for v in VAR:
    ch = (lev[v, "observed"] - lev["as it is", "observed"])[:, river].mean(0); e = []
    for n in np.where(river)[0]:
        m = np.isfinite(obs_frame[:, n])
        if m.sum() >= 24:
            e.append(np.sqrt(np.mean((lev[v, "observed"][m, n] - obs_frame[m, n]) ** 2)))
    S.append({"storm": "Beryl", "gauges": "river and canal gauges", "n": len(e), "map fed with": "observed", "variant": v, "rmse_m | mean": np.mean(e), "rmse_m | median": np.median(e), "change_of_the_level_m | mean": ch.mean(), "change_of_the_level_m | largest": ch.max()})
    say(f"  {v:20s}  change of the level: mean {ch.mean():+.2f} m, median {np.median(ch):+.2f} m, largest {ch.max():+.2f} m ({int((ch > 0.05).sum())} of {len(ch)} gauges move by more than 0.05 m)   RMSE {np.mean(e):.2f} / {np.median(e):.2f} m ({len(e)} gauges)")

# land: peak of Beryl from the observed levels, and the first 48 h
pk = {v: np.zeros(len(selL), np.float32) for v in VAR}; q48 = {v: np.zeros((48, 3)) for v in VAR}; THR = (0.3, 0.5, 1.0)
for s0 in range(0, len(selL), a.chunk):
    ix = selL[s0:s0 + a.chunk]
    for v, add in VAR.items():
        p = np.nan_to_num(predict(model, X[0] + add[None, :], ix)); p[p <= wet] = 0; pk[v][s0:s0 + a.chunk] = p.max(0); q48[v] += np.stack([(p[:48] > th).sum(1) / 100 for th in THR], 1)
say(f"\nBeryl, land (map fed with observed levels, {len(selL) / 100:,.0f} km2 with a model): area with a peak depth above 0.3 / 0.5 / 1.0 m; mean over the first 48 h (before the storm) of the land above 0.3 m; mean peak depth")
Lr = []
for v in VAR:
    r = {"case": "Beryl, fed with observed levels", "variant": v, **{f"peak_above_{th}m_km2": float((pk[v] > th).sum()) / 100 for th in THR}, "first_48h_mean_above_0.3m_km2": float(q48[v][:, 0].mean()), "mean_peak_depth_m": float(pk[v].mean()), "peak_rmse_against_as_it_is_m": float(np.sqrt(np.mean((pk[v] - pk["as it is"]) ** 2)))}
    Lr.append(r); say(f"  {v:20s}  {r['peak_above_0.3m_km2']:8,.0f} / {r['peak_above_0.5m_km2']:6,.0f} / {r['peak_above_1.0m_km2']:6,.0f} km2   first 48 h {r['first_48h_mean_above_0.3m_km2']:6,.0f} km2   mean peak {r['mean_peak_depth_m']:.3f} m")
B = 4; ny, nx = NY // B, NX // B; pm = {}
for v in VAR:
    A = np.full(NY * NX, np.nan, np.float32); A[jj[selL] * NX + ii[selL]] = pk[v]; A = A.reshape(NY, NX)[:ny * B, :nx * B].reshape(ny, B, nx, B)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore"); pm[v] = np.nanmax(A.transpose(0, 2, 1, 3).reshape(ny, nx, B * B), 2).astype(np.float16)
lat1 = g["lat_1d"] if "lat_1d" in g.files else g["lat"][:, 0]; lon1 = g["lon_1d"] if "lon_1d" in g.files else g["lon"][0]
np.savez_compressed(out / "peaks_400m.npz", variants=np.array(list(VAR)), peak=np.stack([pm[v] for v in VAR]), lat=lat1[:ny * B].reshape(ny, B).mean(1), lon=lon1[:nx * B].reshape(nx, B).mean(1), water=(~land)[:ny * B, :nx * B].reshape(ny, B, nx, B).mean((1, 3)) >= 0.5,
                    control_lon=U.lon.to_numpy(float), control_lat=U.lat.to_numpy(float), control_tide=tideC, add=a.add)

# a real-time forecast time
I = pd.read_csv(a.realtime, dtype={"station_id": str}); F = pd.read_csv(a.forecast, dtype={"station_id": str}).set_index(["source", "station_id"]); cyc = pd.Timestamp(I.valid_utc[I.lead_h == 0].iloc[0]); Xr = np.stack([I[I.lead_h == Ld].set_index("station_id").loc[list(U.station_id), "input_of_the_mapping_model_m"].to_numpy(float) for Ld in range(7)])
say(f"\nReal time, forecast of {cyc} UTC: level of the map at the tide gauges at the forecast time against the last observation (NAVD88); land above 0.3 / 0.5 m 6 h ahead")
rows = []
for v, add in VAR.items():
    d = np.nan_to_num(predict(model, Xr + add[None, :], idx[okg])); d[d <= wet] = 0; p = np.zeros((7, len(Gz)), np.float32); p[:, okg] = d; lv = np.where(p > 0, p + bed[None, :], bed[None, :]); e = []
    for n in np.where(tide)[0]:
        key = (Gz.source[n], Gz.station_id[n])
        if key in F.index and F.loc[key, "status"] == "ok" and pd.notna(F.loc[key, "last_obs_utc"]) and pd.Timestamp(F.loc[key, "last_obs_utc"]) == cyc:
            ob = float(F.loc[key, "last_obs_m"]); rows.append({"station_id": key[1], "name": Gz.name[n], "control_point": bool(isc[n]), "variant": v, "observed_m": ob, "map_m": float(lv[0, n]), "map_minus_observed_m": float(lv[0, n]) - ob, "forecast_6h_m": float(F.loc[key, "fcst_6h_m"]), "map_6h_m": float(lv[6, n])}); e.append((bool(isc[n]), float(lv[0, n]) - ob))
    ar = np.zeros(2)
    for s0 in range(0, len(selL), a.chunk):
        p6 = np.nan_to_num(predict(model, Xr[6:7] + add[None, :], selL[s0:s0 + a.chunk])); ar += [(p6 > 0.3).sum() / 100, (p6 > 0.5).sum() / 100]
    ec = np.array([x for c, x in e if c]); en = np.array([x for c, x in e if not c]); Lr.append({"case": f"real time {cyc}", "variant": v, "land_above_0.3m_6h_km2": ar[0], "land_above_0.5m_6h_km2": ar[1]})
    say(f"  {v:20s}  map minus observed, mean / median: control points ({len(ec)}) {ec.mean():+.2f} / {np.median(ec):+.2f} m, not control points ({len(en)}) {en.mean():+.2f} / {np.median(en):+.2f} m   land {ar[0]:6,.0f} / {ar[1]:6,.0f} km2")
pd.DataFrame(rows).to_csv(out / "realtime_tide_gauges.csv", index=False); pd.DataFrame(S).to_csv(out / "summary.csv", index=False); pd.DataFrame(Lr).to_csv(out / "land.csv", index=False)
say(f"\n{time.time() - t00:.0f} s"); (out / "summary.txt").write_text("\n".join(L), encoding="utf-8"); print("->", out)
