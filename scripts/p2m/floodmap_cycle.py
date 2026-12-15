"""Flood map of one forecast cycle: from the forecast of the water-level model (forecast.py) to maps of the depth on land for the
last observation and for 1 to 6 h ahead. Trial product; nothing is sent anywhere, everything is written to --out/<cycle>/.

Chain (as checked on Hurricane Francine, deliverables/35_floodmap.md):
  1. levels at the control points: last observation and the forecasts for +1 .. +6 h of forecast.csv, to NAVD88 (station table);
  2. guard: a control point without a forecast, with a status other than ok or with a level outside --bounds counts as missing;
     a missing control point takes its expectation given the others (covariance of the training runs); with fewer than
     --min-points control points no map is made;
  3. moved to the level of the numerical model with the offset of each station (observed_inputs.py), then --add m added back at
     every control point (the sea level the numerical model lacks in the training runs; 0.35 m);
  4. the mapping model after Bao et al. (2025) (p2m_paper.py): depth of every land cell that has a model. The area of the map is
     that of the cells of --model (the area the control points surround, or the whole grid); --map-box is what floodmap.png shows.
  5. with --water-tie: the water of the land model. The grid has its own division into the ocean model and the land model
     (domain_mask); the Mississippi River, the lakes and the channels inland are on the side of the land model. Their cells hold
     water without a storm, so step 4 leaves them out. Here every such cell of the land model that has a mapping model and no
     map yet gets a water level: the depth of the mapping model minus the depth of the bed, plus the fixed amount of its 400 m
     block that ties the level to the gauges (floodmap_click_data.py --save-tie). Written as water_level, source 4; the depth
     stays missing there. A cell whose level falls below --water-floor at any lead gets none (a few cells in deep pits of the
     bed). With --water-ocean the water on the side of the ocean model that has a mapping model (bays, sounds, the sea
     near the coast) gets its level in the same way (source 5); without it that side stays without a map.
  6. with --floodway: the Atchafalaya floodway south of 30.0 N. The grid has no inflow on the Atchafalaya, so the numerical model
     and the mapping model carry no river stage there. The cells of the zone (floodway_zone.py) take the water level from the
     forecasts of the water-level model at the 8 gauges of the floodway with a NAVD88 datum: mean of the gauges, weight
     1 / distance^2. Land: depth = level - ground of the grid (source 6, in the place of steps 4 and of the marsh half there);
     water: the level itself in water_level (source 7, in the place of step 5 there). A gauge without a forecast, with a status
     other than ok or outside its bounds counts as missing; at a lead with fewer than --floodway-min-gauges gauges the zone
     keeps what steps 1 to 5 give. Checked by leaving a gauge out (floodway_trial.py); the depth itself is not checked.
  7. with --marsh-ground-below M: the marsh level (--marsh-model, --marsh-cells) is used only on the cells near the marsh gauges
     whose ground of the grid lies below M (m, NAVD88). The other cells within reach of a marsh gauge (river valleys, ridges,
     high ground) keep the depth of the mapping model, or no map where there is no mapping model. Without the option every
     cell of --marsh-cells takes the marsh level, whatever its ground (deliverables/35_floodmap.md, trial of 2026-12-15).
For a test on a past time, --replay takes the forecasts from a file of forecast_inputs.py instead of forecast.csv.
What the map is and is not: checked against observations on the marsh only (deliverables/35_floodmap.md); where the surge is
highest it is too low; land that floods by rainfall is mapped from two storms and not checked.
Input : --forecast forecast.csv of forecast.py (or --replay NPZ --issue TIME), --sums DIR (controls_used.csv, xref.npy, sums_<run>.npz of
        the eleven Ida runs), --offsets stations.csv of observed_inputs.py, --table config/operational_stations_grid_datum.csv,
        --model model.npz of p2m_paper.py, --ida DIR (grid), --land eval_<run>.npz (dmax_no_storm)
Output: --out/<cycle>/ floodmap.nc (depth [lead, lat, lon], m), inputs.csv (one row per control point and lead), summary.json, floodmap.png,
        with --floodway floodway_gauges.csv (one row per gauge of the floodway and lead)
Usage : python floodmap_cycle.py --forecast DIR/20261114T15/forecast.csv --sums DIR --offsets FILE --table FILE --model FILE --ida DIR --land FILE --out DIR
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapping_fit import grid  # noqa: E402
from p2m_paper import predict  # noqa: E402

RUNS = ["Exp2_no_wind", "Exp3_no_precipitation", "Exp4_river_only", "Exp5_Ida_base", "Exp6_absolute_base", "Exp7_wind_base", "Exp8_precipitation_base", "drought_river_storm", "drought_river_no_storm", "flood_river_storm", "flood_river_no_storm"]
LEADS = list(range(7)); THR = (0.1, 0.3, 0.5, 1.0, 2.0)
DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0, 20]; DRY, WATER, INK = "#f5f4f0", "#dfe6ee", "#1a1a1a"
LEVEL = ["#eef7f4", "#d3ebe5", "#aedbd1", "#82c6b9", "#55ad9f", "#2f9082", "#177164", "#0b4f47"]; LEVEL_B = [-20, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.5, 20]


def expectation(C, xm, lam, x, have, s) -> float:
    """Expectation of control point s given the control points `have` of the vector x (covariance C, mean xm of the training runs)."""
    w = np.linalg.solve(C[np.ix_(have, have)] + lam * np.eye(int(have.sum())), C[have, s]); return float(xm[s] + (x[have] - xm[have]) @ w)


def read_forecast(a, keys, replay=None):
    """Level [lead, control point] in the datum of the station, status per control point, cycle time."""
    L = np.full((7, len(keys)), np.nan); status = ["not in the forecast"] * len(keys)
    if replay:
        z = np.load(replay); t0 = pd.DatetimeIndex(z["t0"]); k = t0.get_indexer([pd.Timestamp(a.issue)])[0]; assert k >= 0, f"{a.issue} is not an issue time of {replay}"; col = {(s, i): n for n, (s, i) in enumerate(zip(z["source"], z["station_id"]))}
        v0 = pd.DatetimeIndex(z["valid"]).get_indexer([t0[k]])[0]
        for n, key in enumerate(keys):
            if key in col:
                L[0, n] = z["observed"][v0, col[key]]; L[1:, n] = z["forecast"][k, :, col[key]]; status[n] = "ok" if np.isfinite(L[1:, n]).all() else "no forecast"
        return L, status, t0[k]
    f = pd.read_csv(a.forecast, dtype={"station_id": str}); row = {(r.source, r.station_id): r for r in f.itertuples()}; cycle = pd.Timestamp(f.cycle_utc.iloc[0])
    for n, key in enumerate(keys):
        if key in row:
            r = row[key]; L[0, n] = r.last_obs_m if pd.notna(r.last_obs_utc) and pd.Timestamp(r.last_obs_utc) == cycle else np.nan; L[1:, n] = [getattr(r, f"fcst_{h}h_m") for h in range(1, 7)]; status[n] = str(r.status)
    return L, status, cycle


def marsh_levels(a, cycle, warn):
    """Water level at the marsh gauges [lead, site] from the coefficients of marsh_obs_variants.py --save-model (NaN where no level could be made), and the model."""
    m = np.load(a.marsh_model); keys = list(zip(m["input_source"], m["input_station"])); P = len(keys); mu, cov, lam = m["input_mean"], m["input_cov"], float(m["fill_lam"]); S = len(m["site"])
    lev, status, cyc = read_forecast(a, keys, a.replay_gauges or a.replay); assert cyc == cycle; sd = np.sqrt(np.diag(cov)); ok = np.array([x == "ok" for x in status])
    x = lev.copy(); x[:, ~ok] = np.nan; odd = np.isfinite(x) & (np.abs(x - mu[None, :]) > np.maximum(8 * sd, 3.0)[None, :]); x[odd] = np.nan
    warn += [f"marsh half, gauge {keys[g][1]}: level {lev[l, g]:.2f} m is far from anything in the training years at lead {l} h, not used" for l, g in zip(*np.where(odd))]
    hours = pd.date_range(cycle - pd.Timedelta(hours=11), cycle + pd.Timedelta(hours=6), freq="h"); st = pd.DataFrame({"source": "CRMS", "station_id": m["site"], "lat": m["lat"], "lon": m["lon"]}); u = v = None
    try:
        if a.replay_dataset:                                             # a past time: the wind of the dataset, as in the fit
            ds = Path(a.replay_dataset); sd_ = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s_, i) in enumerate(zip(sd_.source, sd_.station_id)) if s_ == "CRMS"}; ti = pd.DatetimeIndex(np.load(ds / "time.npy")).get_indexer(hours); assert (ti >= 0).all()
            rs = [row[i] for i in m["site"]]; u = np.asarray(np.load(ds / "wind_u.npy", mmap_mode="r")[rs][:, ti], np.float64); v = np.asarray(np.load(ds / "wind_v.npy", mmap_mode="r")[rs][:, ti], np.float64)
        else:                                                            # now: HRRR, analyses for the past hours and the newest forecast for the coming ones
            sys.path.insert(0, str(a.wind_module)); from hrrr_wind import station_wind  # noqa: E402
            up, vp, uf, vf, _ = station_wind(st, hours[:12], hours[12:], Path(a.wind_cache), now=cycle); u = np.concatenate([up, uf], 1).astype(np.float64); v = np.concatenate([vp, vf], 1).astype(np.float64)
    except Exception as e:  # noqa: BLE001
        warn.append(f"marsh half: no wind ({type(e).__name__}: {e}); the wind terms take their mean of the training years")
    if u is not None and np.isfinite(u).mean() < 0.5:
        warn.append(f"marsh half: wind for only {100 * np.isfinite(u).mean():.0f}% of the site hours; the wind terms take their mean of the training years"); u = None
    out = np.full((7, S), np.nan); n_in = np.zeros(7, int)
    for l in LEADS:
        have = np.isfinite(x[l]); n_in[l] = int(have.sum())
        if have.sum() < a.marsh_min_gauges:
            warn.append(f"lead {l} h: only {int(have.sum())} of {P} gauges for the marsh half, it is left out (the mapping model stands there)"); continue
        xf = x[l].copy()
        if not have.all():
            A, M = np.where(have)[0], np.where(~have)[0]; xf[M] = mu[M] + (x[l][A] - mu[A]) @ np.linalg.solve(cov[np.ix_(A, A)] + lam * np.eye(len(A)), cov[np.ix_(A, M)])
        hg = np.concatenate([np.maximum(xf - m["hinge_q95"], 0), np.maximum(xf - m["hinge_q99"], 0)]) / m["hinge_scale"]
        if u is not None:
            tx, ty = np.nan_to_num(u * np.hypot(u, v)), np.nan_to_num(v * np.hypot(u, v)); e = 11 + l                                    # column of the valid hour
            W = np.stack([tx[:, e - 2:e + 1].mean(1), ty[:, e - 2:e + 1].mean(1), tx[:, e - 11:e + 1].mean(1), ty[:, e - 11:e + 1].mean(1)], 1) / m["wind_scale"]
        else:
            W = m["wind_mean"]
        B, c0 = (m["coef_observed_inputs"], m["const_observed_inputs"]) if l == 0 else (m["coef_forecast_inputs"], m["const_forecast_inputs"]); nn = m["hinge_nearest"]
        F = np.concatenate([np.broadcast_to(xf, (S, P)), hg[nn], hg[P + nn], W], 1); out[l] = c0 + (F * B).sum(1); out[l, ~m["fitted"]] = np.nan
    return out, n_in, P, m


def floodway_levels(a, cycle, fz, add, warn):
    """Water level (NAVD88) at the gauges of the floodway [lead, gauge], NaN where the gauge has no value that can be used, and the rows of floodway_gauges.csv."""
    keys = [(str(s_), str(i_)) for s_, i_ in zip(fz["gauge_source"], fz["gauge_id"])]; names = [str(n_) for n_ in fz["gauge_name"]]; lo, hi = fz["gauge_lower_m"], fz["gauge_upper_m"]
    lev, status, cyc = read_forecast(a, keys, a.replay_floodway if a.replay else None); assert cyc == cycle
    if not a.replay:                                                      # the floodway rises and falls slowly: a last observation up to --floodway-old hours old stands for the level at the forecast time
        f = pd.read_csv(a.forecast, dtype={"station_id": str}); row = {(r.source, r.station_id): r for r in f.itertuples()}
        for n, k in enumerate(keys):
            if k in row and not np.isfinite(lev[0, n]) and pd.notna(row[k].last_obs_utc) and pd.Timedelta(0) <= cycle - pd.Timestamp(row[k].last_obs_utc) <= pd.Timedelta(hours=a.floodway_old):
                lev[0, n] = row[k].last_obs_m
    nav = lev + np.array([add.get(k, 0.0) for k in keys])[None, :]; x = nav.copy(); x[:, [s_ != "ok" for s_ in status]] = np.nan; bad = np.isfinite(x) & ((x < lo[None, :]) | (x > hi[None, :])); x[bad] = np.nan
    warn += [f"floodway, {names[g]}: level {nav[l, g]:.2f} m outside {lo[g]:.1f} to {hi[g]:.1f} m at lead {l} h, not used" for l, g in zip(*np.where(bad))]
    rows = [{"lead_h": L, "valid_utc": cycle + pd.Timedelta(hours=L), "source": keys[g][0], "station_id": keys[g][1], "name": names[g], "lat": float(fz["gauge_lat"][g]), "lon": float(fz["gauge_lon"][g]), "status_in_the_forecast": status[g], "level_navd88_m": nav[L, g], "used": bool(np.isfinite(x[L, g]))} for L in LEADS for g in range(len(keys))]
    return x, rows


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("sums", "offsets", "table", "model", "ida", "land", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--marsh-model", help="model.npz of marsh_obs_variants.py --save-model: with it and --marsh-cells the cells near the marsh gauges take the water level fitted on observations minus the ground of the grid")
    ap.add_argument("--marsh-cells", help="cells.npz of marsh_map.py --save-cells"); ap.add_argument("--marsh-min-gauges", type=int, default=40); ap.add_argument("--marsh-ground-below", type=float, help="m (NAVD88): the marsh level is used only on cells whose ground of the grid is below this; the other cells of --marsh-cells keep the mapping model"); ap.add_argument("--wind-cache", help="folder for the HRRR wind at the marsh gauges"); ap.add_argument("--wind-module", help="folder with hrrr_wind.py (scripts/operational)")
    ap.add_argument("--replay-gauges", help="file of forecast_inputs.py with the gauges of the marsh fit (default: --replay)"); ap.add_argument("--replay-dataset", help="dataset folder (wind_u.npy, wind_v.npy) for the wind of a replay")
    ap.add_argument("--floodway", help="NPZ of floodway_zone.py: the cells of the Atchafalaya floodway that take the water level from the forecasts at the gauges of the floodway"); ap.add_argument("--replay-floodway", help="file of forecast_inputs.py with the gauges of the floodway, for a replay"); ap.add_argument("--floodway-min-gauges", type=int, default=7, help="with fewer gauges of the floodway at a lead the zone keeps the map of the other steps"); ap.add_argument("--floodway-old", type=float, default=3.0, help="hours: a last observation of a floodway gauge up to this old stands for the level at the forecast time")
    ap.add_argument("--forecast"); ap.add_argument("--replay"); ap.add_argument("--issue"); ap.add_argument("--add", type=float, default=0.35); ap.add_argument("--noise", type=float, default=0.12)
    ap.add_argument("--bounds", type=float, nargs=2, default=[-3.0, 8.0], help="a level (m, NAVD88) outside these counts as a bad reading"); ap.add_argument("--water-ocean", action="store_true", help="with --water-tie: the water on the side of the ocean model gets a water level too (source 5)"); ap.add_argument("--water-floor", type=float, default=-2.0, help="a water level below this (m) is taken as a fault of the cell and left out"); ap.add_argument("--water-tie", help="NPZ of floodmap_click_data.py --save-tie: with it the water of the land model (river, lakes, channels) gets a water level tied to the gauges"); ap.add_argument("--leveed", help="leveed_area_mask.npz of leveed_mask.py: no map inside the leveed areas (the water there comes from rainfall and pumps, which the gauges do not see)"); ap.add_argument("--trench-cells", help="NPZ of floodmap_trench_cells.py: these cells take the median depth of the land cells around them"); ap.add_argument("--bounds-table", help="CSV of floodmap_control_point_bounds.py: the range of every control point from its own record; the range used is the wider of this and --bounds (a river gauge may stand above 8 m in a flood)"); ap.add_argument("--map-box", type=float, nargs=4, default=[-94.1, -88.4, 28.85, 30.75], help="lon0 lon1 lat0 lat1 of floodmap.png (the file floodmap.nc always holds the whole grid)"); ap.add_argument("--min-points", type=int, default=5); ap.add_argument("--warn-points", type=int, default=24); ap.add_argument("--chunk", type=int, default=400000)
    a = ap.parse_args(); assert bool(a.forecast) != bool(a.replay and a.issue), "give --forecast, or --replay with --issue"; t00 = time.time(); assert bool(a.marsh_model) == bool(a.marsh_cells), "--marsh-model and --marsh-cells go together"
    assert not a.marsh_model or a.replay_dataset or (a.wind_cache and a.wind_module), "the marsh half needs the wind: --wind-cache and --wind-module, or --replay-dataset"
    assert not a.floodway or (a.marsh_model and (not a.replay or a.replay_floodway)), "--floodway goes with the marsh half, and with --replay-floodway in a replay"
    sums = Path(a.sums); c = pd.read_csv(sums / "controls_used.csv", dtype={"station_id": str}); P = len(c); used = c.used.to_numpy(bool); xref = np.load(sums / "xref.npy"); keys = [(r.source, r.station_id) for r in c.itertuples()]
    tab = pd.read_csv(a.table, dtype=str, keep_default_na=False); tab = tab[tab.domain == "Louisiana100m_full"]; add = {(r.source, r.station_id): float(r.to_navd88_add_m) for r in tab.itertuples() if r.to_navd88_add_m != ""}
    of = pd.read_csv(a.offsets, dtype={"station_id": str}); off_of = {(r.source, r.station_id): float(r.offset_m) for r in of.itertuples()}; off = np.array([off_of.get(k, np.nan) for k in keys]); assert np.isfinite(off[used]).all()
    n = 0; Sx = np.zeros(P); Sxx = np.zeros((P, P))
    for r in RUNS:
        s_ = np.load(sums / f"sums_{r}.npz"); n += int(s_["n"]); Sx += s_["Sx"]; Sxx += s_["Sxx"]
    xm = Sx / n; C = Sxx - n * np.outer(xm, xm); lam = n * a.noise ** 2

    lev, status, cycle = read_forecast(a, keys, a.replay); tag = cycle.strftime("%Y%m%dT%H"); out = Path(a.out) / tag; assert not (out / "floodmap.nc").exists(), f"{out} holds a map already"; out.mkdir(parents=True, exist_ok=True)
    lo, hi = np.full(P, a.bounds[0]), np.full(P, a.bounds[1])
    if a.bounds_table:
        bt = pd.read_csv(a.bounds_table, dtype={"station_id": str}); bl = {(r.source, r.station_id): (r.lower_bound_navd88_m, r.upper_bound_navd88_m) for r in bt.itertuples()}
        lo = np.array([min(lo[n_], bl[k][0]) if k in bl else lo[n_] for n_, k in enumerate(keys)]); hi = np.array([max(hi[n_], bl[k][1]) if k in bl else hi[n_] for n_, k in enumerate(keys)])
    nav = lev + np.array([add.get(k, 0.0) for k in keys])[None, :]; bad = np.isfinite(nav) & ((nav < lo[None, :]) | (nav > hi[None, :])); ok_st = np.array([s == "ok" for s in status])
    x = nav + off[None, :] - xref[None, :]; x[:, ~ok_st] = np.nan; x[bad] = np.nan; x[:, ~used] = np.nan; rows = []; X = np.full((7, P), np.nan); made = np.zeros(7, bool)
    for L in LEADS:
        have = np.isfinite(x[L]) & used; xf = x[L].copy()
        if have.sum() >= a.min_points:
            for s in np.where(used & ~have)[0]:
                xf[s] = expectation(C, xm, lam, x[L], have, s)
            xf[~used] = xm[~used]; X[L] = xf; X[L, used] += a.add; made[L] = True
        for s in np.where(used)[0]:
            rows.append({"lead_h": L, "valid_utc": cycle + pd.Timedelta(hours=L), "source": keys[s][0], "station_id": keys[s][1], "name": c.name[s], "lat": c.lat[s], "lon": c.lon[s], "status_in_the_forecast": status[s],
                         "level_station_datum_m": lev[L, s], "level_navd88_m": nav[L, s], "lower_bound_navd88_m": lo[s], "upper_bound_navd88_m": hi[s], "outside_bounds": bool(bad[L, s]), "filled_from_the_other_control_points": bool(made[L] and not have[s]),
                         "input_of_the_mapping_model_m": X[L, s] if made[L] else np.nan, "input_minus_training_mean_m": (X[L, s] - a.add - xm[s]) if made[L] else np.nan})
    I = pd.DataFrame(rows); I.to_csv(out / "inputs.csv", index=False); npts = I.groupby("lead_h").apply(lambda g: int((~g.filled_from_the_other_control_points & g.level_navd88_m.notna() & ~g.outside_bounds & (g.status_in_the_forecast == "ok")).sum()))
    print(f"cycle {cycle}: control points with a value per lead {npts.to_dict()} of {int(used.sum())}; maps made for leads {[L for L in LEADS if made[L]]}", flush=True)

    m = np.load(a.model); model = {k: m[k] for k in m.files}; jj, ii = model["jj"], model["ii"]; h, roms, lat, lon = grid(Path(a.ida)); NY, NX = h.shape; land = np.load(a.land)["dmax_no_storm"] <= 0.1; wet = float(model["wet"])
    sel = np.where((model["model"] > 0) & land[jj, ii])[0]; dep = np.full((7, len(sel)), np.nan, np.float32); Xin = np.where(made[:, None], X, 0.0)[:, model["used"]]
    for s0 in range(0, len(sel), a.chunk):
        p = predict(model, Xin, sel[s0:s0 + a.chunk]); dep[:, s0:s0 + a.chunk] = np.where(p > wet, p, 0)
    dep[~made] = np.nan; cell_km2 = 0.01; warn = []; G = np.full((7, NY, NX), np.nan, np.float32); src = np.zeros((NY, NX), np.int8); src[jj[sel], ii[sel]] = 2; G[:, jj[sel], ii[sel]] = dep; marsh_made = np.zeros(7, bool); n_gauges = None; n_left = 0
    if a.marsh_model:
        lv, n_gauges, n_all, mm = marsh_levels(a, cycle, warn); cz = np.load(a.marsh_cells); pos = {s_: k for k, s_ in enumerate(mm["site"])}; col = np.array([pos[s_] for s_ in cz["site"]]); cj, ci, nb, wt, gr = cz["jj"], cz["ii"], col[cz["neighbour"]], cz["weight"], cz["ground"]; rows_m = []
        if a.marsh_ground_below is not None:                              # the marsh level only on ground that can be marsh; the other cells near the marsh gauges keep the mapping model
            km = -h[cj, ci] < a.marsh_ground_below; n_left = int((~km).sum()); cj, ci, nb, wt, gr = cj[km], ci[km], nb[km], wt[km], gr[km]
        Gm = G.copy(); src[cj, ci] = 1; need = np.unique(nb)
        for L in LEADS:
            if np.isfinite(lv[L][need]).all():
                G[L, cj, ci] = np.maximum((lv[L][nb] * wt).sum(1) - gr, 0); marsh_made[L] = True
            for k in np.where(mm["fitted"])[0]:
                rows_m.append({"lead_h": L, "valid_utc": cycle + pd.Timedelta(hours=L), "site": mm["site"][k], "lat": mm["lat"][k], "lon": mm["lon"][k], "level_m": lv[L, k], "marsh_surface_m": mm["marsh_surface"][k], "depth_on_the_marsh_m": max(lv[L, k] - mm["marsh_surface"][k], 0) if np.isfinite(lv[L, k]) else np.nan})
        pd.DataFrame(rows_m).to_csv(out / "marsh_sites.csv", index=False); print(f"marsh half: gauges with a value per lead {n_gauges.tolist()} of {n_all}; made for leads {[L for L in LEADS if marsh_made[L]]}; {len(cj) * cell_km2:.0f} km2" + (f"; ground of {a.marsh_ground_below} m or more near the marsh gauges, left to the mapping model: {n_left * cell_km2:.0f} km2" if a.marsh_ground_below is not None else ""), flush=True)
    n_leveed = 0
    if a.leveed:                                                          # no map inside the leveed areas
        lm = np.load(a.leveed)["mask"].astype(bool); n_leveed = int((lm & (src > 0)).sum()); G[:, lm] = np.nan; src[lm & (src > 0)] = 3
        if a.marsh_model:
            Gm[:, lm] = np.nan
    fw_made = np.zeros(7, bool); n_fw = None; fw_land = fw_water = 0; fw_range = {}
    if a.floodway:                                                        # the Atchafalaya floodway: the level from the forecasts at its gauges
        fz = np.load(a.floodway); fj, fi, fw_w = fz["jj"], fz["ii"], fz["weight"].astype(np.float64)
        if a.leveed:
            keep = ~lm[fj, fi]; fj, fi, fw_w = fj[keep], fi[keep], fw_w[keep]
        fl, rows_f = floodway_levels(a, cycle, fz, add, warn); pd.DataFrame(rows_f).to_csv(out / "floodway_gauges.csv", index=False); n_fw = np.isfinite(fl).sum(1); FL = np.full((7, len(fj)), np.nan, np.float32); fland = land[fj, fi]
        for L in LEADS:
            okg = np.isfinite(fl[L])
            if okg.sum() >= a.floodway_min_gauges:
                FL[L] = (fw_w[:, okg] * fl[L][okg][None, :]).sum(1) / fw_w[:, okg].sum(1); fw_made[L] = True; G[L, fj[fland], fi[fland]] = np.maximum(FL[L][fland] + h[fj[fland], fi[fland]], 0); fw_range[int(L)] = [round(float(FL[L].min()), 2), round(float(FL[L].max()), 2)]
            else:
                warn.append(f"lead {L} h: only {int(okg.sum())} of {fl.shape[1]} gauges of the floodway, the zone keeps the map of the other steps"); fw_range[int(L)] = None
        if fw_made.any():
            src[fj[fland], fi[fland]] = 6; fw_land = int(fland.sum()); fw_water = int((~fland).sum())
        print(f"floodway: gauges with a value per lead {n_fw.tolist()} of {fl.shape[1]}; made for leads {[L for L in LEADS if fw_made[L]]}; land {fw_land * cell_km2:.0f} km2, water {fw_water * cell_km2:.0f} km2; level 6 h ahead {fw_range.get(6)} m", flush=True)
    trench = np.zeros((NY, NX), bool); n_trench = 0
    if a.trench_cells:                                                    # a cell in a trench of the terrain takes the depth of the land around it
        tz = np.load(a.trench_cells); tj, ti = tz["jj"], tz["ii"]; R = int(tz["radius_cells"]); trench[tj, ti] = True; keep = np.isfinite(G).any(0)[tj, ti]; tj, ti = tj[keep], ti[keep]; n_trench = int(len(tj))
        oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); NJ = np.clip(tj[:, None] + oj.ravel()[None, :], 0, NY - 1); NI = np.clip(ti[:, None] + oi.ravel()[None, :], 0, NX - 1); other = ~trench[NJ, NI]
        for F in [G] + ([Gm] if a.marsh_model else []):
            for L in LEADS:
                with np.errstate(all="ignore"), warnings.catch_warnings():
                    warnings.simplefilter("ignore"); F[L, tj, ti] = np.where(np.isfinite(F[L, tj, ti]), np.nanmedian(np.where(other, F[L][NJ, NI], np.nan), 1), np.nan)
        trench[:] = False; trench[tj, ti] = True
    WL = None; n_water = n_ocean = 0; wl_range = {}
    if a.water_tie:                                                       # the water of the land model: cells with water without a storm that have a mapping model and no map yet
        wz = np.load(a.water_tie); WBc = int(wz["cols"]); fld = np.full(int(wz["rows"]) * WBc, np.nan, np.float32); fld[wz["block"]] = wz["added_m"]
        selw = np.where((model["model"] > 0) & ~land[jj, ii] & (a.water_ocean | ~roms[jj, ii]) & (src[jj, ii] == 0))[0]
        if a.leveed:
            selw = selw[~np.load(a.leveed)["mask"].astype(bool)[jj[selw], ii[selw]]]
        tied = fld[np.minimum(jj[selw] // 4, int(wz["rows"]) - 1) * WBc + np.minimum(ii[selw] // 4, WBc - 1)]; selw, tied = selw[np.isfinite(tied)], tied[np.isfinite(tied)]; WL = np.full((7, NY, NX), np.nan, np.float32)
        for s0 in range(0, len(selw), a.chunk):
            q = selw[s0:s0 + a.chunk]; p = predict(model, Xin, q); WL[:, jj[q], ii[q]] = np.where(p > wet, p - h[jj[q], ii[q]][None, :] + tied[s0:s0 + a.chunk][None, :], np.nan)
        odd = np.isfinite(WL).any(0) & ((np.nan_to_num(WL, nan=0.0) < a.water_floor).any(0)); n_odd = int(odd.sum()); WL[:, odd] = np.nan        # a level far below any the coast has seen (a few cells in deep pits of the bed): no level
        keepw = np.isfinite(WL[:, jj[selw], ii[selw]]).any(0) | ~made.any(); selw = selw[keepw] if made.any() else selw
        WL[~made] = np.nan; src[jj[selw], ii[selw]] = np.where(roms[jj[selw], ii[selw]], 5, 4); n_water = int((src == 4).sum()); n_ocean = int((src == 5).sum())
        if n_odd:
            print(f"water of the land model: {n_odd} cells with a level below {a.water_floor} m left out", flush=True)
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore"); wl_range = {int(L): [round(float(np.nanmin(WL[L])), 2), round(float(np.nanmax(WL[L])), 2)] if made[L] and n_water + n_ocean else None for L in LEADS}
        print(f"water with a level: land model {n_water * cell_km2:.0f} km2, ocean model {n_ocean * cell_km2:.0f} km2; 6 h ahead {wl_range.get(6)} m", flush=True)
    tie_water = WL is not None
    if fw_made.any():                                                     # the water of the floodway takes the level of the gauges too
        WL = np.full((7, NY, NX), np.nan, np.float32) if WL is None else WL; wj, wi = fj[~fland], fi[~fland]
        for L in np.where(fw_made)[0]:
            WL[L, wj, wi] = FL[L][~fland]
        src[wj, wi] = 7; n_water = int((src == 4).sum()); n_ocean = int((src == 5).sum())
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore"); wl_range = {int(L): [round(float(np.nanmin(WL[L])), 2), round(float(np.nanmax(WL[L])), 2)] if np.isfinite(WL[L]).any() else None for L in LEADS}
    areas = {int(L): {f"above_{t}_m_km2": float((G[L] > t).sum() * cell_km2) if (made[L] or marsh_made[L] or fw_made[L]) else None for t in THR} for L in LEADS}

    o = netCDF4.Dataset(out / "floodmap.nc", "w", format="NETCDF4"); o.createDimension("lead", 7); o.createDimension("lat", NY); o.createDimension("lon", NX)
    v = o.createVariable("lead", "i4", ("lead",)); v.units = "hours after the forecast time"; v.long_name = "0 = the last observation, 1 to 6 = forecast"; v[:] = LEADS
    v = o.createVariable("valid_time", "f8", ("lead",)); v.units = "hours since 1970-01-01 00:00:00"; v.calendar = "gregorian"; v[:] = [(cycle + pd.Timedelta(hours=L) - pd.Timestamp("1970-01-01")) / pd.Timedelta("1h") for L in LEADS]
    for name, arr, u in (("lat", lat, "degrees_north"), ("lon", lon, "degrees_east")):
        v = o.createVariable(name, "f8", (name,)); v.units = u; v[:] = arr
    d = o.createVariable("depth", "f4", ("lead", "lat", "lon"), zlib=True, complevel=4, shuffle=True, chunksizes=(1, 335, 551), least_significant_digit=2, fill_value=np.float32(np.nan)); d.units = "m"; d.long_name = "water depth above the ground of the grid, land cells with a mapping model; missing elsewhere and where no map could be made"
    d[:] = G
    if a.trench_cells:
        tv = o.createVariable("terrain_trench", "i1", ("lat", "lon"), zlib=True, complevel=4, chunksizes=(335, 551)); tv.long_name = "1 = cell in a narrow trench of the terrain file (beside a levee): its depth is the median depth of the land cells around it"; tv[:] = trench.astype(np.int8); o.trench_cells = str(a.trench_cells)
    if a.marsh_model:
        d.long_name = "water depth above the ground of the grid: near the marsh gauges" + (f" on ground of the grid below {a.marsh_ground_below} m" if a.marsh_ground_below is not None else "") + " and outside the leveed areas from the water level fitted on observations, elsewhere from the mapping model (land cells with a model); missing where neither gives a depth"
        d2 = o.createVariable("depth_mapping_model", "f4", ("lead", "lat", "lon"), zlib=True, complevel=4, shuffle=True, chunksizes=(1, 335, 551), least_significant_digit=2, fill_value=np.float32(np.nan)); d2.units = "m"; d2.long_name = "the depth of the mapping model alone, also where the marsh level is used"; d2[:] = Gm
        sv = o.createVariable("source", "i1", ("lat", "lon"), zlib=True, complevel=4, chunksizes=(335, 551)); sv.long_name = "where the depth comes from"; sv.flag_values = np.array([0, 1, 2, 3, 4, 5][:(6 if a.water_ocean else 5) if tie_water else 4] + ([6, 7] if fw_made.any() else []), np.int8); sv.flag_meanings = "no_map marsh_level_fitted_on_observations mapping_model no_map_inside_a_leveed_area" + (" water_of_the_land_model_level_in_water_level" if tie_water else "") + (" water_of_the_ocean_model_level_in_water_level" if tie_water and a.water_ocean else "") + (" floodway_land_depth_from_the_level_at_the_gauges_of_the_floodway floodway_water_level_from_the_gauges_of_the_floodway" if fw_made.any() else ""); sv[:] = src
        o.marsh_model = str(a.marsh_model)
        if a.marsh_ground_below is not None:
            o.marsh_level_only_on_ground_below_m = a.marsh_ground_below
        o.marsh_half_made_for_leads = json.dumps([int(L) for L in LEADS if marsh_made[L]])
    if a.floodway:
        o.floodway = str(a.floodway); o.floodway_made_for_leads = json.dumps([int(L) for L in LEADS if fw_made[L]]); o.floodway_gauges_with_a_value = json.dumps([int(q) for q in n_fw])
        if fw_made.any():
            d.long_name = d.long_name + "; in the Atchafalaya floodway south of 30.0 N (source 6) from the water level of the gauges of the floodway (mean of the gauges, weight 1 / distance^2)"
    if WL is not None:
        wv = o.createVariable("water_level", "f4", ("lead", "lat", "lon"), zlib=True, complevel=4, shuffle=True, chunksizes=(1, 335, 551), least_significant_digit=2, fill_value=np.float32(np.nan)); wv.units = "m"
        wv.long_name = "water level (NAVD88) of the water: of the land model (river, lakes, channels; source 4)" + (" and of the ocean model (bays, sounds, sea near the coast; source 5)" if a.water_ocean else "") + ": mapping model, depth minus the depth of the bed, tied to the gauges by a fixed amount per 400 m block" + ("; water of the Atchafalaya floodway south of 30.0 N (source 7): the level of the gauges of the floodway" if fw_made.any() else "") + "; missing elsewhere"; wv[:] = WL
        if a.water_tie:
            o.water_tie = str(a.water_tie)
    buf = np.full((NY, NX), np.nan, np.float32)
    o.title = "Flood map from the water-level forecast, Louisiana100m grid - trial product, not for operational use"; o.forecast_time_utc = str(cycle); o.source = ("replay of " + str(a.replay)) if a.replay else str(a.forecast); o.mapping_model = str(a.model); o.added_to_the_inputs_m = a.add
    o.limits = "checked against observations on the marsh only; too low where the surge is highest; land that floods by rainfall is not checked" + ("; no map inside the leveed areas" if a.leveed else ""); o.control_points_with_a_value = json.dumps({int(k): int(v_) for k, v_ in npts.items()}); o.close()
    warn += [f"lead {L} h: only {int(npts[L])} of {int(used.sum())} control points have a value" for L in LEADS if npts[L] < a.warn_points] + [f"lead {L} h: no map (fewer than {a.min_points} control points)" for L in LEADS if not made[L]]
    warn += [f"{r.name}: level {r.level_navd88_m:.2f} m outside {r.lower_bound_navd88_m:.1f} to {r.upper_bound_navd88_m:.1f} m at lead {r.lead_h} h, not used" for r in I[I.outside_bounds].itertuples()]
    S = {"forecast_time_utc": str(cycle), "trial_product": True, "added_to_the_inputs_m": a.add, "control_points_used": int(used.sum()), "control_points_every_cell_of_the_mapping_model_uses": int(model["k"]), "control_points_with_a_value_per_lead": {int(k): int(v_) for k, v_ in npts.items()},
         "land_cells_with_a_model_km2": float(len(sel) * cell_km2), "cells_in_a_trench_of_the_terrain_given_the_depth_around_km2": float(n_trench * cell_km2), "inside_a_leveed_area_no_map_km2": float(n_leveed * cell_km2), "water_of_the_land_model_with_a_level_km2": float(n_water * cell_km2), "water_of_the_ocean_model_with_a_level_km2": float(n_ocean * cell_km2), "water_level_lowest_and_highest_per_lead_m": wl_range, "marsh_half": bool(a.marsh_model), "marsh_half_km2": float((src == 1).sum() * cell_km2), "marsh_level_only_on_ground_below_m": a.marsh_ground_below, "near_the_marsh_gauges_left_to_the_mapping_model_km2": float(n_left * cell_km2), "marsh_half_made_for_leads": [int(L) for L in LEADS if marsh_made[L]], "gauges_of_the_marsh_half_with_a_value_per_lead": None if n_gauges is None else [int(q) for q in n_gauges], "floodway": bool(a.floodway), "floodway_land_km2": float(fw_land * cell_km2), "floodway_water_km2": float(fw_water * cell_km2), "floodway_made_for_leads": [int(L) for L in LEADS if fw_made[L]], "gauges_of_the_floodway_with_a_value_per_lead": None if n_fw is None else [int(q) for q in n_fw], "floodway_level_lowest_and_highest_per_lead_m": fw_range, "flooded_area_per_lead": areas, "warnings": warn, "seconds": round(time.time() - t00, 1)}; (out / "summary.json").write_text(json.dumps(S, indent=1))

    plt.rcParams.update({"font.family": ["Times New Roman", "Nimbus Roman", "STIXGeneral"], "font.size": 10.5, "mathtext.fontset": "stix"}); st = 4; ny, nx = NY // st, NX // st; blk = lambda q, fn: fn(fn(q[:ny * st, :nx * st].reshape(ny, st, nx, st), 3), 1)
    water = blk((~land).astype(np.float32), np.mean) >= 0.5; ext = [lon[0], lon[nx * st - 1], lat[0], lat[ny * st - 1]]; dcm = ListedColormap(DEPTH); dn = BoundaryNorm(DEPTH_B, dcm.N); bcm = ListedColormap([DRY, WATER]); cols = [1, 3, 6]; lcm = ListedColormap(LEVEL); ln = BoundaryNorm(LEVEL_B, lcm.N); imw = None
    fig, axs = plt.subplots(1, 3, figsize=(17.0, 4.6))
    for ax, L in zip(axs, cols):
        ax.imshow(np.where(water, 1.0, 0.0), extent=ext, origin="lower", cmap=bcm, vmin=0, vmax=1, aspect="auto", interpolation="nearest")
        if made[L] or marsh_made[L] or fw_made[L]:
            buf[:] = np.nan_to_num(G[L]); f = blk(buf, np.max); im = ax.imshow(np.where(~water & (f > DEPTH_B[0]), f, np.nan), extent=ext, origin="lower", cmap=dcm, norm=dn, aspect="auto", interpolation="nearest")
        if WL is not None and (made[L] or fw_made[L]):                                    # the water of the land model by its level, mean of each block
            with np.errstate(all="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore"); wl = np.nanmean(WL[L][:ny * st, :nx * st].reshape(ny, st, nx, st), (1, 3))
            imw = ax.imshow(np.where(water, wl, np.nan), extent=ext, origin="lower", cmap=lcm, norm=ln, aspect="auto", interpolation="nearest")
        g = I[I.lead_h == L]; real = ~g.filled_from_the_other_control_points; ax.scatter(g.lon[real], g.lat[real], s=14, color="#111111", marker="^", zorder=5, label="control point with a forecast"); ax.scatter(g.lon[~real], g.lat[~real], s=22, facecolor="none", edgecolor="#c2410c", marker="^", linewidth=1.0, zorder=5, label="control point filled from the others")
        ax.set_xlim(a.map_box[0], a.map_box[1]); ax.set_ylim(a.map_box[2], a.map_box[3]); ax.set_aspect(1 / np.cos(np.deg2rad(29.7))); ax.tick_params(labelsize=8.5, length=2.5); ax.xaxis.set_major_formatter(lambda q, p: f"{-q:.0f}°W"); ax.yaxis.set_major_formatter(lambda q, p: f"{q:.1f}°N")
        a3 = areas[L]["above_0.3_m_km2"]; ax.set_title(f"{L} h ahead, valid {cycle + pd.Timedelta(hours=L):%d %b %Y %H:%M} UTC" + ("" if made[L] else "  -  no map") + (f"\ndeeper than 0.3 m: {a3:,.0f} km$^2$; control points with a forecast: {int(npts[L])} of {int(used.sum())}" if made[L] else ""), loc="left", fontsize=10.5, linespacing=1.25)
    axs[0].legend(frameon=False, fontsize=8.5, loc="lower left", handletextpad=0.2); fig.subplots_adjust(left=0.035, right=0.995, top=0.74, bottom=0.2, wspace=0.12)
    if (made | marsh_made | fw_made)[cols].any():
        cax = fig.add_axes([0.2 if imw is not None else 0.37, 0.085, 0.26, 0.025]); cb = fig.colorbar(im, cax=cax, ticks=DEPTH_B[:-1], spacing="uniform", orientation="horizontal"); cb.ax.tick_params(labelsize=8.5, length=2); cb.outline.set_linewidth(0.5); cb.set_label("depth on land (m), largest of each 400 m block", fontsize=9, labelpad=2)
    if imw is not None:
        cax = fig.add_axes([0.56, 0.085, 0.26, 0.025]); cb = fig.colorbar(imw, cax=cax, ticks=LEVEL_B[1:-1], spacing="uniform", orientation="horizontal"); cb.ax.tick_params(labelsize=8.5, length=2); cb.outline.set_linewidth(0.5); cb.set_label(("water level on the water (m NAVD88), mean of each 400 m block" if a.water_ocean or not tie_water else "water level of the river, lakes and channels of the land model (m NAVD88), mean of each 400 m block"), fontsize=9, labelpad=2)
    fig.suptitle(f"Flood map from the water-level forecast issued {cycle:%d %b %Y %H:%M} UTC - trial product" + "\n" + (f"Near the marsh gauges{'' if a.marsh_ground_below is None else f' on ground below {a.marsh_ground_below:g} m'}: water level fitted on observations. Elsewhere: mapping model after Bao et al. (2025), {a.add} m added back to the inputs." if a.marsh_model else f"Mapping model after Bao et al. (2025), {a.add} m added back to the inputs.") + ((" On the water: water level, tied to the gauges." if a.water_ocean else " River, lakes and channels of the land model: water level, tied to the gauges.") if tie_water else "") + (" Atchafalaya floodway south of 30.0°N: level of its gauges." if fw_made.any() else "") + "\n" + "Checked on the marsh only; too low where the surge is highest; rain-flooded land not checked" + ("; no map inside the leveed areas" if a.leveed else ""),
                 x=0.012, ha="left", fontsize=11.5, y=0.985, linespacing=1.3); fig.savefig(out / "floodmap.png", dpi=150); plt.close(fig)
    print(json.dumps({k: S[k] for k in ("flooded_area_per_lead", "warnings", "seconds")}, indent=1)); print("->", out)


if __name__ == "__main__":
    main()
