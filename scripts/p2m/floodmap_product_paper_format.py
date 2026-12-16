"""Flood map product against the numerical model, reported as in Bao et al. (2025, npj Natural Hazards 2, 71).

Same output as p2m_paper_format.py (metrics.csv, fields.npz), so that p2m_paper_format_fig.py draws the paper's Fig. 3 (peak
maps, numerical model and lead 1 to 6 h), Fig. 4 (differences) and Table 1 from it. The difference: p2m_paper_format.py applies
the mapping model alone; here the columns are the maps of the product as the map program wrote them (floodmap_cycle.py: mapping
model, marsh level fitted on observations, water tied to the gauges, floodway from its gauges), one map per forecast time.
  column      lead L h: at every hour the map made L hours earlier
  hours       the hours that have a map of every lead and are in the run of the numerical model
  peak        largest depth of a cell over those hours; on water the depth is the water level of the product plus the bed of the
              grid. The water level of the product is tied to the gauges (NAVD88), that of the numerical model is its own.
  cells       the cells of the mapping model file (--model: jj, ii, wet); 'cells with a mapping model' in the output = cells
              where the product has a value (the name is kept so that the figure program reads the file); 'all cells': a cell
              without a value counts as dry. Depths up to the 'wet' depth (0.05 m) count as 0 in both.
  groups      entire area (land and water), land, water; land = dry in the run without a hurricane (--land), as before
Nothing is fitted, no numerical model is run, the maps are only read.
Usage (sv7): python floodmap_product_paper_format.py --maps DIR --ida p2m/more_v1/runs --run Francine_landfall_10_days --model model.npz
                 --land fit_v3/eval_Exp1_fully_coupled.npz --isobath 200 --code p2m/code_v14 --out DIR [--workers 12]
                 [--numerical-add 0.35]   the numerical model raised to the level zero of the observations on the water cells
"""
from __future__ import annotations

import argparse
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

THR = (0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0); S = {}


def filled(v):
    return np.ma.filled(v.astype(np.float32), np.nan)


def value(d, L):
    """Depth of water of the product at the cells, lead L: depth on land, water level plus bed on water."""
    jj, ii = S["jj"], S["ii"]; p = filled(d["depth"][L])[jj, ii]; w = filled(d["water_level"][L])[jj, ii] + S["hc"]; p = np.where(np.isfinite(p), p, w); p[p <= S["wet"]] = 0; return p


def work(tags):
    N = len(S["jj"]); peak = np.full((6, N), np.nan, np.float32); sse = np.zeros((6, len(S["masks"]))); n = 0
    for tag in tags:
        d = netCDF4.Dataset(Path(S["maps"]) / tag / "floodmap.nc"); t0 = pd.Timestamp(d.forecast_time_utc)
        for L in range(1, 7):
            k = S["hour"].get(t0 + pd.Timedelta(hours=L))
            if k is None:
                continue
            p = value(d, L); peak[L - 1] = np.fmax(peak[L - 1], p); e2 = (np.nan_to_num(p) - S["Y"][k]).astype(np.float64) ** 2; sse[L - 1] += [e2[m].sum() for m in S["masks"]]; n += 1
        d.close()
    return peak, sse, n


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--maps", required=True); ap.add_argument("--ida", required=True); ap.add_argument("--run", required=True); ap.add_argument("--model", required=True); ap.add_argument("--land", required=True)
    ap.add_argument("--isobath", type=float, default=0.0); ap.add_argument("--code", required=True, help="folder with mapping_fit.py and p2m_paper.py"); ap.add_argument("--step", type=int, default=4); ap.add_argument("--workers", type=int, default=12); ap.add_argument("--out", required=True)
    ap.add_argument("--numerical-add", type=float, default=0.0, help="metres added to the water level of the numerical model on the water cells, where it has water (0.35: its sea level lies about 0.35 m below the observed one, "
                    "and the product adds the same to its inputs); its depth on land is kept, because the land a higher sea would flood is not known without a new run")
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; t00 = time.time(); sys.path.insert(0, a.code)
    from mapping_fit import grid
    from p2m_paper import load_depth
    z = np.load(a.model, allow_pickle=True); jj, ii, wet = z["jj"], z["ii"], float(z["wet"]); ida = Path(a.ida); h, roms, lat, lon = grid(ida); NY, NX = h.shape; N = len(jj); hc = h[jj, ii].astype(np.float32); rm = roms[jj, ii]
    d = netCDF4.Dataset(ida / f"water_level_{a.run}.nc"); tv = d["time"]; when = pd.to_datetime([str(x) for x in netCDF4.num2date(tv[:], tv.units)]); d.close()
    tags = sorted(p.name for p in Path(a.maps).iterdir() if (p / "floodmap.nc").exists()); t0s = pd.DatetimeIndex(pd.to_datetime(tags)); issue = set(t0s)
    keep = np.array([all((t - pd.Timedelta(hours=L)) in issue for L in range(1, 7)) for t in when]); hours = when[keep]; T = len(hours); assert T > 0
    print(f"{a.run}: {len(tags)} maps {t0s[0]} .. {t0s[-1]}; hours with a map of every lead {T}: {hours[0]} .. {hours[-1]}; cells {N}", flush=True)
    d = netCDF4.Dataset(Path(a.maps) / tags[0] / "floodmap.nc"); src = np.asarray(d["source"][:])[jj, ii]; d.close(); has = np.isin(src, [1, 2, 4, 5, 6, 7])
    land = (np.load(a.land)["dmax_no_storm"] <= 0.1)[jj, ii]; area = ~(rm & (hc > a.isobath)) if a.isobath > 0 else np.ones(N, bool)
    print(f"cells in the area {area.sum()}, with a value of the product {(area & has).sum()}; land {(area & land).sum()}, of it with a value {(area & land & has).sum()}", flush=True)
    Y = load_depth(ida, a.run, h, roms, jj, ii)[keep]; Y[Y <= wet] = 0
    if a.numerical_add:      # the level zero of the observations: the water of the numerical model stands this much higher on the water cells
        w = ~land; Yw = Y[:, w]; Yw[Yw > 0] += np.float32(a.numerical_add); Y[:, w] = Yw; del Yw
        print(f"numerical model: {a.numerical_add} m added to its water level on the {int(w.sum())} water cells, where it has water", flush=True)
    print(f"numerical model read, {time.time() - t00:.0f} s", flush=True)
    G = {"entire area (land and water)": area, "land": area & land, "water": area & ~land}; keys = [(g, c) for g in G for c in ("all cells", "cells with a mapping model")]; masks = [G[g] if c == "all cells" else G[g] & has for g, c in keys]
    S.update(maps=a.maps, jj=jj, ii=ii, hc=hc, wet=wet, Y=Y, hour={t: k for k, t in enumerate(hours)}, masks=masks, has=has)
    with Pool(a.workers) as pool:
        res = pool.map(work, [tags[k::a.workers] for k in range(a.workers)])
    pp = np.full((6, N), np.nan, np.float32); sse = np.zeros((6, len(masks))); n = 0
    for pk, s, m in res:
        pp = np.fmax(pp, pk); sse += s; n += m
    assert n == 6 * T, (n, T); pp[:, ~has] = np.nan; print(f"maps read, {time.time() - t00:.0f} s", flush=True)
    yp = Y.max(0); names = [f"{L}-h" for L in range(1, 7)]; rows = []; out.mkdir(parents=True)
    for q, ((g, cells), m) in enumerate(zip(keys, masks)):
        nc = int(m.sum())
        if nc == 0:
            continue
        y = yp[m].astype(np.float64); den = float(((y - y.mean()) ** 2).sum()); Ym = Y[:, m]; sy, sy2 = float(Ym.sum(dtype=np.float64)), float((Ym.astype(np.float64) ** 2).sum()); denh = sy2 - sy ** 2 / (nc * T); del Ym
        for k, name in enumerate(names):
            p = np.nan_to_num(pp[k, m]).astype(np.float64); dl = p - y; s = float(sse[k, q])
            r = {"group": g, "cells": cells, "area_km2": nc / 100, "hours": T, "input": name, "nse": 1 - float((dl ** 2).sum()) / den if den > 0 else np.nan, "rmse_m": float(np.sqrt((dl ** 2).mean())), "mean_difference_m": float(dl.mean()),
                 "averaged_flood_peak_numerical_model_m": float(y.mean()), "averaged_flood_peak_mapping_model_m": float(p.mean()), "nse_every_hour": 1 - s / denh if denh > 0 else np.nan, "rmse_every_hour_m": float(np.sqrt(s / (nc * T)))}
            for th in THR:
                A, B = y > th, p > th; r[f"above_{th}m_numerical_model_km2"] = A.sum() / 100; r[f"above_{th}m_mapping_model_km2"] = B.sum() / 100; r[f"above_{th}m_both_km2"] = (A & B).sum() / 100
            rows.append(r)
    R = pd.DataFrame(rows); R.to_csv(out / "metrics.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    print(R[["group", "cells", "area_km2", "input", "nse", "rmse_m", "averaged_flood_peak_numerical_model_m", "averaged_flood_peak_mapping_model_m", "nse_every_hour", "rmse_every_hour_m"]].round(3).to_string())
    s = a.step; ny, nx = NY // s, NX // s

    def blocks(v, m, how):
        g = np.full((NY, NX), np.nan, np.float32); g[jj[m], ii[m]] = v[m]; b = g[:ny * s, :nx * s].reshape(ny, s, nx, s)
        with np.errstate(all="ignore"):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore"); return np.nanmax(np.nanmax(b, 3), 1) if how == "max" else np.nanmean(b, (1, 3)).astype(np.float32)

    def share(m):
        g = np.zeros((NY, NX), np.float32); g[jj[m], ii[m]] = 1; return g[:ny * s, :nx * s].reshape(ny, s, nx, s).mean((1, 3))

    o = {"lat": lat[:ny * s].reshape(ny, s).mean(1), "lon": lon[:nx * s].reshape(nx, s).mean(1), "names": np.array(names), "cell_share": share(np.ones(N, bool)), "area_share": share(area), "land_share": share(land), "water_share": share(~land),
         "land_model_share": share(land & has), "water_model_share": share(~land & has), "hull_share": share(np.ones(N, bool)), "hours": np.array([str(t) for t in hours])}
    o["depth | numerical model, all land"] = blocks(yp, land, "max"); o["depth | numerical model"] = blocks(yp, land & has, "max"); o["level | numerical model"] = blocks(yp - hc, ~land & has & (yp > wet), "mean"); o["level | numerical model, all water"] = blocks(yp - hc, ~land & (yp > wet), "mean")
    for k, name in enumerate(names):
        p = pp[k]; o[f"depth | {name}"] = blocks(p, land & has, "max"); o[f"level | {name}"] = blocks(p - hc, ~land & has & (np.nan_to_num(p) > wet), "mean"); o[f"difference | {name}"] = blocks(p - yp, has, "mean")
    np.savez_compressed(out / "fields.npz", **o); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
