"""Flood map of a domain in the packed layout (Texas100m, Galveston100m): the water level tied to the gauges, as in Louisiana100m.

The two steps of the product of Louisiana100m, with its rules and settings (floodmap_click_data.py --tie --tie-scale 20 --save-tie,
p2m_paper.py apply --add):
  1. a fixed level added back to the inputs of the mapping model (--add, at the control points --add-at: tide = the NOAA tide gauges
     among them, every = all of them), because the sea of the training run lies below the observed sea;
  2. the water level (depth of the mapping model minus the depth of the bed, on the cells that are water without a storm) gets a
     fixed amount per 400 m block: the difference of a gauge (median of observed in NAVD88 minus the level of the map in the block
     of the gauge, over the hours of --fit-storm within --window h of the landfall, map fed with observed levels) is carried over the
     water to every block (the three gauges nearest through the water, weight 1 / (distance + 1 km)^2; straight distance where no
     gauge is joined by water) and fades with the distance towards the median of all gauges (--tie-scale km). A gauge is a tie point
     if it has a known datum, stands in a water block (--min-cells water cells with a mapping model; or its own cell is water and
     a water block lies within two blocks) and its difference is steady (middle half of the hours within --steady m).
Louisiana100m took the differences from replayed forecast times of the trial; here they come from the storm of the training.
Check, without a numerical model run: --check-storm (not in the fit of the tie nor of the mapping model) and a real-time forecast
time; the level of the map in the block of a gauge against the observed level in NAVD88, for the first version (nothing added, not
tied), with the level added back, tied as the product gives it, and tied with the difference carried from the other gauges only
(what a block between gauges gets).
Input : --model, --land, --grid, --controls DIR (controls_used.csv in the order of the model), --gauges CSV (gauges with a cell:
        source, station_id, name, lat, lon, datum_known, to_navd88_add_m, j, i, own_always_water), --observed NPZ (source,
        station_id, obs_<storm> [gauge, hour] in the datum of the gauge, time_<storm>), --fit-inputs NPZ (times, observed [hour,
        control point], station_id), --check-inputs NPZ (times, series, input [series, hour, control point], station_id),
        --realtime inputs.csv of floodmap_cycle_packed.py made with nothing added, --forecast forecast.csv
Output: --out DIR (new): added_to_the_water_blocks.npz (as that of Louisiana100m: block, added_m, rows, cols, gauge_*; and block_lat, block_lon),
        tie_gauges.csv, check_<storm>_gauges.csv, check_<storm>_summary.csv, check_realtime_gauges.csv, gauge_levels.npz, summary.txt
Usage : python water_tie_packed.py --domain Texas100m --add 0.35 --add-at tide --fit-storm Harvey --fit-landfall "2017-08-26 03:00"
            --check-storm Beryl ... --out DIR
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
for k in ("domain", "model", "land", "grid", "controls", "gauges", "observed", "fit-inputs", "fit-storm", "fit-landfall", "check-inputs", "check-storm", "realtime", "forecast", "out"):
    ap.add_argument(f"--{k}", required=True)
ap.add_argument("--add", type=float, default=0.35); ap.add_argument("--add-at", choices=["tide", "every"], default="tide"); ap.add_argument("--window", type=int, default=120); ap.add_argument("--steady", type=float, default=0.3)
ap.add_argument("--min-cells", type=int, default=4); ap.add_argument("--tie-scale", type=float, default=20.0); ap.add_argument("--min-hours", type=int, default=24); a = ap.parse_args()
out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time(); LOG = []


def say(s=""):
    print(s, flush=True); LOG.append(s)


z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); g = np.load(a.grid); h = g["h"]; NY, NX = h.shape; land = np.load(a.land)["land"]; lat2, lon2 = g["lat"], g["lon"]
U = pd.read_csv(Path(a.controls) / "controls_used.csv", dtype={"station_id": str}); P = len(U); assert P == len(model["xmean"]); tideC = (U.source == "NOAA_COOPS").to_numpy(); addv = np.where(tideC | (a.add_at == "every"), a.add, 0.0)
jj, ii = model["jj"].astype(np.int64), model["ii"].astype(np.int64); has = model["model"] > 0; HB, WB = -(-NY // 4), -(-NX // 4)
wsel = np.flatnonzero(has & ~land[jj, ii]); blk = (jj[wsel] // 4) * WB + ii[wsel] // 4; wb = np.flatnonzero(np.bincount(blk, minlength=HB * WB) >= a.min_cells); wpos = np.full(HB * WB, -1, np.int64); wpos[wb] = np.arange(len(wb))
keep = wpos[blk] >= 0; wsel, wblk = wsel[keep], wpos[blk[keep]]; hw = h[jj[wsel], ii[wsel]].astype(np.float64); rr, qq = wb // WB, wb % WB
KY = float(np.hypot((lat2[4:, :] - lat2[:-4, :]).mean() * 111.2, (lon2[4:, :] - lon2[:-4, :]).mean() * 111.2 * np.cos(np.deg2rad(float(lat2.mean()))))); KX = float(np.hypot((lat2[:, 4:] - lat2[:, :-4]).mean() * 111.2, (lon2[:, 4:] - lon2[:, :-4]).mean() * 111.2 * np.cos(np.deg2rad(float(lat2.mean())))))
say(f"{a.domain}: " + (f"{a.add} m added back at {'the tide gauges among the control points' if a.add_at == 'tide' else 'every control point'} ({int((addv > 0).sum())} of {P})" if a.add else "nothing added back to the inputs") + f"; water cells with a mapping model {int((has & ~land[jj, ii]).sum()) / 100:,.0f} km2, "
    f"water blocks (4 x 4 cells, {KY:.3f} x {KX:.3f} km, {a.min_cells} water cells or more) {len(wb):,}")

# gauges with a known datum that stand in a water block
G = pd.read_csv(a.gauges, dtype={"station_id": str}); O = np.load(a.observed); orow = {(str(s), str(i)): k for k, (s, i) in enumerate(zip(O["source"], O["station_id"]))}; tie = []
for r in G.itertuples():
    if not (bool(r.datum_known) and (r.source, r.station_id) in orow):
        continue
    near = sorted((abs(dr) + abs(dq), (r.j // 4 + dr) * WB + r.i // 4 + dq) for dr in range(-2, 3) for dq in range(-2, 3) if 0 <= r.j // 4 + dr < HB and 0 <= r.i // 4 + dq < WB and wpos[(r.j // 4 + dr) * WB + r.i // 4 + dq] >= 0)
    if near and (near[0][0] == 0 or bool(r.own_always_water)):
        tie.append({"source": r.source, "station_id": r.station_id, "name": r.name, "lat": r.lat, "lon": r.lon, "block": int(near[0][1]), "blocks_away": int(near[0][0]), "row": orow[(r.source, r.station_id)], "add": float(0 if pd.isna(r.to_navd88_add_m) else r.to_navd88_add_m),
                    "control_point": (r.source, r.station_id) in set(zip(U.source, U.station_id))})
TG = pd.DataFrame(tie); tb = wpos[TG["block"].to_numpy()]; NT = len(TG); isn = (TG.source == "NOAA_COOPS").to_numpy(); cm_ = np.isin(wblk, np.unique(tb)); csel, cblk, chw = wsel[cm_], wblk[cm_], hw[cm_]
say(f"gauges with a known datum: {int(G.datum_known.sum())} of {len(G)}; standing in a water block: {NT} (tide gauges {int(isn.sum())}, river and canal gauges {int((~isn).sum())})")


def block_level(X):                                                         # X [T, P] -> mean level of the wet water cells of the block of every tie gauge [T, NT]
    p = np.nan_to_num(np.asarray(predict(model, X, csel), np.float64)); ok = p > wet; L = np.full((len(X), NT), np.nan)
    for t in range(len(X)):
        sm = np.bincount(cblk, weights=np.where(ok[t], p[t] - chw, 0.0), minlength=len(wb))[tb]; nn = np.bincount(cblk, weights=ok[t].astype(np.float64), minlength=len(wb))[tb]; L[t] = np.where(nn >= a.min_cells, sm / np.maximum(nn, 1), np.nan)
    return L


def filled(X):                                                              # hours without a value at a control point: from the hours around
    X = np.array(X, np.float64); t = np.arange(len(X))
    for k in range(X.shape[1]):
        ok = np.isfinite(X[:, k]); assert ok.sum() >= 24; X[:, k] = np.interp(t, t[ok], X[ok, k])
    return X


# 1. the difference of every gauge in the storm of the fit
F = np.load(a.fit_inputs); assert [str(s) for s in F["station_id"]] == list(U.station_id); tf = pd.DatetimeIndex(F["times"]); assert (tf == pd.DatetimeIndex(O[f"time_{a.fit_storm}"])).all()
wf = np.asarray(abs((tf - pd.Timestamp(a.fit_landfall)) / pd.Timedelta(hours=1)) <= a.window); VOf = (O[f"obs_{a.fit_storm}"][TG["row"].to_numpy()].astype(np.float64) + TG["add"].to_numpy()[:, None]).T[wf]
Lf = block_level(filled(F["observed"])[wf] + addv[None, :]); DIFF = VOf - Lf
with np.errstate(all="ignore"):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore"); nh = np.isfinite(DIFF).sum(0); off = np.where(nh >= a.min_hours, np.nanmedian(DIFF, 0), np.nan); spread = np.nanquantile(DIFF, 0.75, 0) - np.nanquantile(DIFF, 0.25, 0)
used = np.isfinite(off) & (spread <= a.steady); TG["hours_in_the_fit"] = nh; TG["difference_m"] = off; TG["spread_m"] = spread; TG["tie_point"] = used
say(f"\n{a.fit_storm}, {int(wf.sum())} hours within {a.window} h of the landfall: tie points (steady difference, middle half within {a.steady} m) {int(used.sum())} of {NT}: tide gauges {int((used & isn).sum())} of {int(isn.sum())}, river and canal gauges {int((used & ~isn).sum())} of {int((~isn).sum())}")
say(f"  difference (observed minus map) of the tie points: tide gauges median {np.nanmedian(off[used & isn]):+.2f} m ({np.nanmin(off[used & isn]):+.2f} to {np.nanmax(off[used & isn]):+.2f}); " + (f"river and canal gauges median {np.nanmedian(off[used & ~isn]):+.2f} m ({np.nanmin(off[used & ~isn]):+.2f} to {np.nanmax(off[used & ~isn]):+.2f}); " if (used & ~isn).any() else "") + f"all {np.nanmedian(off[used]):+.2f} m")
say("  not tie points: " + "; ".join(f"{r.name} ({r.station_id}): " + ("no level in the block" if not np.isfinite(r.difference_m) else f"difference {r.difference_m:+.2f} m, spread {r.spread_m:.2f} m") for r in TG[~used].itertuples()))

# 2. carried over the water
nbr = np.stack([np.where((rr + dr >= 0) & (rr + dr < HB) & (qq + dq >= 0) & (qq + dq < WB), wpos[np.clip(rr + dr, 0, HB - 1) * WB + np.clip(qq + dq, 0, WB - 1)], -1) for dr, dq in ((1, 0), (-1, 0), (0, 1), (0, -1))], 1); STEP = 0.5 * (KY + KX)


def through_water(src):                                                     # km through the water blocks from one block (four neighbours)
    dist = np.full(len(wb), np.inf, np.float32); dist[src] = 0; f = np.array([src]); lev = 0
    while len(f):
        lev += 1; c = nbr[f].ravel(); c = c[c >= 0]; c = np.unique(c[np.isinf(dist[c])]); dist[c] = lev * STEP; f = c
    return dist


DW = np.full((NT, len(wb)), np.inf, np.float32)
for k in np.flatnonzero(used):
    DW[k] = through_water(tb[k])
DS = np.hypot((rr[None, :] - rr[tb][:, None]) * KY, (qq[None, :] - qq[tb][:, None]) * KX).astype(np.float32)


def carried(use, cols=slice(None)):                                         # the differences of the gauges in use carried to the blocks (cols)
    S = np.flatnonzero(use); d = DW[S][:, cols].astype(np.float64); none = ~np.isfinite(d).any(0); d[:, none] = DS[S][:, cols][:, none]; kk = min(3, len(S)); ix = np.argpartition(d, kk - 1, 0)[:kk]; dk = np.take_along_axis(d, ix, 0)
    w = np.where(np.isfinite(dk), 1.0 / (dk + 1.0) ** 2, 0.0)
    if a.tie_scale > 0:
        bg = float(np.nanmedian(off[S])); return bg + (w * (off[S][ix] - bg)).sum(0) / (w.sum(0) + 1.0 / (a.tie_scale + 1.0) ** 2)
    return (w * off[S][ix]).sum(0) / w.sum(0)


Fall = carried(used); reach = np.isfinite(DW[used]).any(0)
np.savez_compressed(out / "added_to_the_water_blocks.npz", block=wb.astype(np.int64), added_m=Fall.astype(np.float32), rows=HB, cols=WB, gauge_id=TG.station_id.to_numpy(str), gauge_block=wb[tb], gauge_difference_m=off, gauge_spread_m=spread, gauge_used=used,
                    steady_m=a.steady, min_cells=a.min_cells, tie_scale_km=a.tie_scale, add_m=a.add, add_at=a.add_at, fit_storm=a.fit_storm, fit_hours=int(wf.sum()), domain=a.domain,
                    block_lat=np.pad(lat2, ((0, HB * 4 - NY), (0, WB * 4 - NX)), mode="edge").reshape(HB, 4, WB, 4).mean((1, 3)).astype(np.float32), block_lon=np.pad(lon2, ((0, HB * 4 - NY), (0, WB * 4 - NX)), mode="edge").reshape(HB, 4, WB, 4).mean((1, 3)).astype(np.float32))
say(f"\nfixed amount of the {len(wb):,} water blocks: {np.nanmin(Fall):+.2f} to {np.nanmax(Fall):+.2f} m, median {np.nanmedian(Fall):+.2f} m, 5th to 95th percentile {np.nanquantile(Fall, 0.05):+.2f} to {np.nanquantile(Fall, 0.95):+.2f} m; blocks joined to a tie point by water {int(reach.sum()):,}, by the straight distance {int((~reach).sum()):,}")
own = Fall[tb]; loo = np.array([carried(used & (np.arange(NT) != k), np.array([tb[k]]))[0] for k in range(NT)]); TG["amount_of_the_product_m"] = own; TG["amount_from_the_other_gauges_m"] = loo; TG.drop(columns=["row"]).round(4).to_csv(out / "tie_gauges.csv", index=False)
VER = ["first version (nothing added, not tied)", "level added back, not tied", "level added back and tied (the product)", "level added back and tied, difference from the other gauges only"]
GRP = [("tide gauges, tie points", isn & used), ("tide gauges, not tie points", isn & ~used), ("river and canal gauges, tie points", ~isn & used), ("river and canal gauges, not tie points", ~isn & ~used)]


def versions(L0, L1):                                                       # [version, ..., NT]
    return np.stack([L0, L1, L1 + own, L1 + loo])


# 3. the storm of the check
C = np.load(a.check_inputs); assert [str(s) for s in C["station_id"]] == list(U.station_id); names = [str(s) for s in C["series"]]; tc = pd.DatetimeIndex(C["times"]); assert (tc == pd.DatetimeIndex(O[f"time_{a.check_storm}"])).all()
VOc = (O[f"obs_{a.check_storm}"][TG["row"].to_numpy()].astype(np.float64) + TG["add"].to_numpy()[:, None]).T; LV = np.stack([versions(block_level(C["input"][s]), block_level(C["input"][s] + addv[None, :])) for s in range(len(names))], 1)   # [version, series, T, NT]
rows = []
for k in range(NT):
    m = np.isfinite(VOc[:, k])
    for v in range(4):
        for s, sn in enumerate(names):
            e = LV[v, s][m, k] - VOc[m, k]; e = e[np.isfinite(e)]
            if len(e) >= a.min_hours:
                rows.append({"source": TG.source[k], "station_id": TG.station_id[k], "name": TG.name[k], "control_point": bool(TG.control_point[k]), "tie_point": bool(used[k]), "version": VER[v], "map fed with": sn, "hours": len(e), "mean_difference_m": e.mean(), "rmse_m": np.sqrt((e ** 2).mean()),
                             "peak_map_minus_observed_m": np.nanmax(LV[v, s][:, k]) - np.nanmax(VOc[:, k])})
R = pd.DataFrame(rows); R.round(4).to_csv(out / f"check_{a.check_storm}_gauges.csv", index=False); S = []; say(f"\n{a.check_storm} ({len(tc)} hours; not in the fit of the tie nor of the mapping model): hourly level of the map in the block of the gauge against the observed level (NAVD88); mean / median over the gauges")
for gname, gm in GRP:
    ids = set(TG.station_id[gm])
    for sn in ("observed", "lead_1h", "lead_3h", "lead_6h"):
        for v in VER:
            x = R[R.station_id.isin(ids) & (R["map fed with"] == sn) & (R.version == v)]
            if len(x):
                S.append({"gauges": gname, "n": len(x), "map fed with": sn, "version": v, **{f"{c} | {f}": getattr(x[c], f)() for c in ("mean_difference_m", "rmse_m", "peak_map_minus_observed_m") for f in ("mean", "median")}})
                if sn in ("observed", "lead_6h"):
                    say(f"  {gname:38s} ({len(x):2d})  fed with {sn:8s}  {v:66s}  mean difference {x.mean_difference_m.mean():+.2f} / {x.mean_difference_m.median():+.2f} m   RMSE {x.rmse_m.mean():.2f} / {x.rmse_m.median():.2f} m   peak {x.peak_map_minus_observed_m.mean():+.2f} / {x.peak_map_minus_observed_m.median():+.2f} m")
pd.DataFrame(S).round(4).to_csv(out / f"check_{a.check_storm}_summary.csv", index=False)
np.savez_compressed(out / "gauge_levels.npz", times=C["times"], series=np.array(names), versions=np.array(VER), station_id=TG.station_id.to_numpy(str), name=TG.name.to_numpy(str), source=TG.source.to_numpy(str), level=LV.astype(np.float32), observed_navd88=VOc.astype(np.float32),
                    control_point=TG.control_point.to_numpy(bool), tie_point=used, add=a.add, storm=a.check_storm)

# 4. a real-time forecast time: against the last observation (lead 0) and the forecast of the water-level model at the gauge itself (leads 1 to 6)
I = pd.read_csv(a.realtime, dtype={"station_id": str}); Xr = np.stack([I[I.lead_h == Ld].set_index("station_id").loc[list(U.station_id), "input_of_the_mapping_model_m"].to_numpy(float) for Ld in range(7)]); cyc = pd.Timestamp(I.valid_utc[I.lead_h == 0].iloc[0])
Fc = pd.read_csv(a.forecast, dtype={"station_id": str}).set_index(["source", "station_id"]); LR = versions(block_level(Xr), block_level(Xr + addv[None, :])); rows = []
for k in range(NT):
    key = (TG.source[k], TG.station_id[k])
    if key in Fc.index and Fc.loc[key, "status"] == "ok" and pd.notna(Fc.loc[key, "last_obs_utc"]) and pd.Timestamp(Fc.loc[key, "last_obs_utc"]) == cyc:
        ref = np.array([Fc.loc[key, "last_obs_m"]] + [Fc.loc[key, f"fcst_{h_}h_m"] for h_ in range(1, 7)], float) + TG["add"][k]
        for v in range(4):
            e = LR[v][:, k] - ref
            if np.isfinite(e).all():
                rows.append({"source": key[0], "station_id": key[1], "name": TG.name[k], "tide_gauge": bool(isn[k]), "tie_point": bool(used[k]), "version": VER[v], "observed_at_the_forecast_time_m": ref[0], "map_at_the_forecast_time_m": LR[v][0, k], "map_minus_observed_m": e[0],
                             "rmse_against_the_forecast_at_the_gauge_leads_1_to_6_m": np.sqrt((e[1:] ** 2).mean())})
RT = pd.DataFrame(rows); RT.round(4).to_csv(out / "check_realtime_gauges.csv", index=False); say(f"\nReal time, forecast of {cyc} UTC: level of the map in the block of the gauge at the forecast time against the last observation (NAVD88); and against the forecast at the gauge itself 1 to 6 h ahead; mean / median over the gauges")
for gname, tide_, tp in (("tide gauges, tie points", True, True), ("tide gauges, not tie points", True, False), ("river and canal gauges, tie points", False, True), ("river and canal gauges, not tie points", False, False)):
    for v in VER:
        x = RT[(RT.tide_gauge == tide_) & (RT.tie_point == tp) & (RT.version == v)]
        if len(x):
            say(f"  {gname:38s} ({len(x):2d})  {v:66s}  map minus observed {x.map_minus_observed_m.mean():+.2f} / {x.map_minus_observed_m.median():+.2f} m (largest {x.map_minus_observed_m.abs().max():.2f})   RMSE against the forecast {x.rmse_against_the_forecast_at_the_gauge_leads_1_to_6_m.mean():.2f} / {x.rmse_against_the_forecast_at_the_gauge_leads_1_to_6_m.median():.2f} m")
say(f"\n{time.time() - t00:.0f} s"); (out / "summary.txt").write_text("\n".join(LOG), encoding="utf-8"); print("->", out)
