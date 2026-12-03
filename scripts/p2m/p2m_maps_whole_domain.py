"""Flood map: the mapping model against the numerical model over the whole model grid, land and water, at chosen hours of one run.

As p2m_maps_at_times.py, but for every cell the mapping model holds (not only the land cells) and with the water: on land the
depth of water, on water the water level (depth minus h of the grid, i.e. above the level zero of the numerical model).
'Land' is a cell that stays dry in the run without a hurricane (dmax_no_storm <= 0.1 m); every other cell counts as water.
Nothing is fitted and no numerical model is run: both are read / computed from files.
Fields, in blocks of --step x --step cells, for every hour of --times and for the largest value within --window hours of --landfall:
  depth_numerical_all | <t>   land cells: largest depth of the block (all land cells the mapping model was fitted for)
  depth_numerical | <t>       land cells that have a mapping model
  depth_mapping | <t>         the same cells
  level_numerical | <t>       water cells that have a mapping model and hold water in that hour: mean level of the block
  level_mapping | <t>         the same, of the mapping model
Scores, cell by cell (100 m), over the hours of the window (summary.csv), by region: land and water inside / outside the area the
control points surround (--hull), the ocean-model cells outside it by depth of the grid. For water the difference of the depth is
the difference of the level. hourly.csv: every hour, land cells with a model inside the hull and on the whole grid.
Depths up to the 'wet' depth of the model (0.05 m) count as 0 in both, as in the fit.
Input : --ida DIR (grid, water_level_<run>.nc), --run, --model model.npz, --inputs NPZ:key or NPY [T, control points] (--input-times, --add
        as in p2m_maps_at_times.py), --land eval_<run>.npz (dmax_no_storm), --hull NPZ (area), --landfall, --times
Output: --out DIR (new): fields.npz, hourly.csv, summary.csv
Usage : python p2m_maps_whole_domain.py --ida DIR --run Exp1_fully_coupled --model FILE --inputs sums_Exp1_fully_coupled.npz:X --land FILE --hull FILE
            --landfall 2021-08-29T17 --times 2021-08-29T06 2021-08-29T18 --out DIR
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapping_fit import grid  # noqa: E402
from p2m_paper import load_depth, predict  # noqa: E402

THR = (0.3, 1.0)
BINS = ((-1e9, 10), (10, 20), (20, 50), (50, 100), (100, 200), (200, 1e9))


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--ida", required=True); ap.add_argument("--run", required=True); ap.add_argument("--model", required=True); ap.add_argument("--inputs", required=True)
    ap.add_argument("--input-times"); ap.add_argument("--add", type=float, default=0.0); ap.add_argument("--land", required=True); ap.add_argument("--hull", required=True); ap.add_argument("--landfall", required=True)
    ap.add_argument("--window", type=int, default=120); ap.add_argument("--times", nargs="+", required=True); ap.add_argument("--step", type=int, default=4); ap.add_argument("--chunk", type=int, default=200000); ap.add_argument("--out", required=True)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time()
    z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); ida = Path(a.ida); h, roms, lat, lon = grid(ida); NY, NX = h.shape
    f, _, key = a.inputs.partition(":"); Xin = np.load(f)[key] if key else np.load(f); Xin = np.asarray(Xin, np.float64)[:, model["used"]] + a.add
    d = netCDF4.Dataset(ida / f"water_level_{a.run}.nc"); tv = d["time"]; when = pd.to_datetime([str(x) for x in netCDF4.num2date(tv[:], tv.units)]); d.close(); keep = np.ones(len(when), bool)
    if a.input_times:
        f, _, key = a.input_times.partition(":"); ti = pd.DatetimeIndex(pd.to_datetime(np.load(f)[key])); pos = ti.get_indexer(when); keep = pos >= 0; Xin = Xin[pos[keep]]; when = when[keep]
    assert len(when) == len(Xin) and np.isfinite(Xin).all(), (len(when), Xin.shape)
    jj, ii = model["jj"], model["ii"]; N = len(jj); has = model["model"] > 0; land = (np.load(a.land)["dmax_no_storm"] <= 0.1)[jj, ii]; hull = np.load(a.hull)["area"][jj, ii]; rm = roms[jj, ii]; hc = h[jj, ii]; la, lo = lat[jj], lon[ii]
    print(f"{a.run}: {len(when)} hours {when[0]} .. {when[-1]}; cells of the mapping model {N}, with a model {has.sum()}; land {land.sum()}, of it with a model {(land & has).sum()}", flush=True)
    Y = load_depth(ida, a.run, h, roms, jj, ii)[keep]; Y[Y <= wet] = 0; T = len(when); print(f"numerical model read, {time.time() - t00:.0f} s", flush=True)
    lf = pd.Timestamp(a.landfall); win = np.asarray(abs((when - lf) / pd.Timedelta(hours=1)) <= a.window); ks = [int(np.where(when == pd.Timestamp(t))[0][0]) for t in a.times]
    R = {"land inside the area the control points surround": land & hull, "land outside it, west of 92.5 W": land & ~hull & (lo < -92.5), "land outside it, north of 30.4 N (east of 92.5 W)": land & ~hull & (lo >= -92.5) & (la > 30.4),
         "land outside it, rest": land & ~hull & (lo >= -92.5) & (la <= 30.4), "water inside the area the control points surround": ~land & hull, "water of the land model outside it": ~land & ~hull & ~rm}
    for d0, d1 in BINS:
        R[f"ocean model outside it, grid depth {'above 200' if d0 == 200 else ('up to 10' if d1 == 10 else f'{d0} to {d1}')} m"] = ~land & ~hull & rm & (hc > d0) & (hc <= d1)
    G = {"inside the area the control points surround": land & hull & has, "whole grid": land & has}
    acc = {k: np.zeros(3) for k in R}; hr = {g: {"sse": np.zeros(T), "n": 0, **{f"{w}_{t}": np.zeros(T) for t in THR for w in ("nm", "mm", "both")}} for g in G}
    Ps = np.full((len(ks), N), np.nan, np.float32); pp = np.full(N, np.nan, np.float32)
    for s0 in range(0, N, a.chunk):
        sl = slice(s0, min(s0 + a.chunk, N)); p = predict(model, Xin, np.arange(sl.start, sl.stop)); p[p <= wet] = 0; y = Y[:, sl]; Ps[:, sl] = p[ks]; hm = has[sl]
        with np.errstate(all="ignore"):
            pp[sl] = np.nanmax(p[win], 0)
        dlt = np.where(hm[None, :], p - y, 0).astype(np.float64); d2w = (dlt[win] ** 2).sum(0); dw = dlt[win].sum(0)
        for k, m in R.items():
            mk = m[sl] & hm; acc[k] += (d2w[mk].sum(), dw[mk].sum(), mk.sum() * win.sum())
        for g, m in G.items():
            mk = m[sl]
            if mk.any():
                hr[g]["sse"] += (dlt[:, mk] ** 2).sum(1); hr[g]["n"] += int(mk.sum())
                for t in THR:
                    A, B = y[:, mk] > t, p[:, mk] > t; hr[g][f"nm_{t}"] += A.sum(1); hr[g][f"mm_{t}"] += B.sum(1); hr[g][f"both_{t}"] += (A & B).sum(1)
    print(f"mapping model applied, {time.time() - t00:.0f} s", flush=True); yp = Y[win].max(0)
    rows = []
    for k, t in enumerate(when):
        r = {"time_utc": t.strftime("%Y-%m-%d %H:%M"), "hours_from_landfall": (t - lf) / pd.Timedelta(hours=1), "in_window": bool(win[k])}
        for g in G:
            n = max(hr[g]["n"], 1); r[f"rmse_m | land with a model, {g}"] = np.sqrt(hr[g]["sse"][k] / n)
            for th in THR:
                for w, nm in (("nm", "numerical_model"), ("mm", "mapping_model"), ("both", "both")):
                    r[f"above_{th}m_{nm}_km2 | land with a model, {g}"] = hr[g][f"{w}_{th}"][k] / 100
        rows.append(r)
    pd.DataFrame(rows).to_csv(out / "hourly.csv", index=False); S = []
    for k, m in R.items():
        sse, sd, n = acc[k]; mk = m & has; r = {"region": k, "cells_km2": m.sum() / 100, "with_a_model_km2": mk.sum() / 100, "hours": int(win.sum()), "rmse_m": np.sqrt(sse / n) if n else np.nan, "mean_difference_m": sd / n if n else np.nan}
        if mk.any():
            dl = (pp[mk] - yp[mk]).astype(np.float64); r["largest_rmse_m"] = float(np.sqrt((dl ** 2).mean())); r["largest_mean_difference_m"] = float(dl.mean())
            if k.startswith("land"):
                for th in THR:
                    A, B = yp[mk] > th, pp[mk] > th; r[f"largest_above_{th}m_numerical_model_km2"] = A.sum() / 100; r[f"largest_above_{th}m_mapping_model_km2"] = B.sum() / 100; r[f"largest_above_{th}m_both_km2"] = (A & B).sum() / 100
                    r[f"largest_above_{th}m_numerical_model_all_land_km2"] = float((yp[m] > th).sum()) / 100
        S.append(r)
    pd.DataFrame(S).to_csv(out / "summary.csv", index=False); pd.set_option("display.width", 250); print(pd.DataFrame(S).round(3).to_string())
    s = a.step; ny, nx = NY // s, NX // s

    def blocks(v, m, how):
        g = np.full((NY, NX), np.nan, np.float32); g[jj[m], ii[m]] = v[m]; b = g[:ny * s, :nx * s].reshape(ny, s, nx, s)
        with np.errstate(all="ignore"):
            return np.nanmax(np.nanmax(b, 3), 1) if how == "max" else np.nanmean(b, (1, 3)).astype(np.float32)

    def share(m):
        g = np.zeros((NY, NX), np.float32); g[jj[m], ii[m]] = 1; return g[:ny * s, :nx * s].reshape(ny, s, nx, s).mean((1, 3))

    o = {"lat": lat[:ny * s].reshape(ny, s).mean(1), "lon": lon[:nx * s].reshape(nx, s).mean(1), "land_share": share(land), "water_share": share(~land), "land_model_share": share(land & has), "water_model_share": share(~land & has), "hull_share": share(hull)}
    for tag, yv, pv in [(pd.Timestamp(t).strftime("%Y%m%dT%H"), Y[k], Ps[n]) for n, (t, k) in enumerate(zip(a.times, ks))] + [("largest", yp, pp)]:
        o[f"depth_numerical_all | {tag}"] = blocks(yv, land, "max"); o[f"depth_numerical | {tag}"] = blocks(yv, land & has, "max"); o[f"depth_mapping | {tag}"] = blocks(pv, land & has, "max")
        wy = ~land & has & (yv > wet); wp = ~land & has & (np.nan_to_num(pv) > wet); o[f"level_numerical | {tag}"] = blocks(yv - hc, wy, "mean"); o[f"level_mapping | {tag}"] = blocks(pv - hc, wp, "mean")
    np.savez_compressed(out / "fields.npz", **o); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
