"""Flood map: the mapping model against the numerical model, reported as in Bao et al. (2025, npj Natural Hazards 2, 71).

The paper compares, for one hurricane, the peak flood depth of the numerical model with that of P2M (water-level model, then
mapping model) for the lead times 1 to 6 h: maps of the peak (its Fig. 3), maps of the difference (Fig. 4) and a table over the
entire prediction area with NSE, RMSE, averaged flood peak and the flooded area above 0.1, 0.5, 1.0, 1.5, 2.0 and 3.0 m (Table 1).
This program computes the same for one run of the numerical model and any number of input series of the mapping model
(--inputs, one per column of the table: the forecasts of lead 1 ... 6 h, the observed levels, the levels of the run itself).
Nothing is fitted and no numerical model is run.
  peak        largest depth of a cell within --window hours of --landfall (only hours every input series has)
  NSE, RMSE   of the peak depth, cell by cell (100 m); the paper does not say whether its values are of the peak or of every
              hour, so both are written (nse, rmse_m: peak; nse_every_hour, rmse_every_hour_m: every hour of the window)
  area        the cells of the mapping model; with --isobath the ocean-model cells deeper than that are left out
  groups      entire area (land and water, as the paper, whose area holds the channels and bays), land, water, and with --hull
              each of them inside / outside the area the control points surround. 'Land' = dry in the run without a hurricane.
  cells       'all cells': a cell without a mapping model (low flood risk in the paper) counts as dry in the mapping model;
              'cells with a mapping model': those cells are left out of both.
  --groups    further groups of cells for the table, NAME=FILE[:key] (boolean [lat, lon]), e.g. the cells that got a model later.
Depths up to the 'wet' depth of the model (0.05 m) count as 0 in both, as in the fit.
Input : --ida DIR (grid, water_level_<run>.nc), --run, --model model.npz, --inputs FILE[:key] ... with --names NAME ...,
        --input-times NPZ:key (hours of the input series, if they are not the hours of the run), --add M (added to the inputs),
        --land eval_<run>.npz (dmax_no_storm), --hull NPZ (area), --isobath M, --landfall
Output: --out DIR (new): metrics.csv (one row per group, cells and input series), fields.npz (blocks of --step x --step cells:
        'depth | <name>' largest peak depth of the land cells, 'level | <name>' mean peak level of the water cells,
        'difference | <name>' mean of mapping model minus numerical model over the cells with a model; <name> = 'numerical model',
        'numerical model, all land', 'numerical model, all water' (level only: every water cell, with a mapping model or not)
        or an input name)
Usage : python p2m_paper_format.py --ida DIR --run Francine_landfall_10_days --model FILE --inputs in.npz:lead1 in.npz:lead2 --names 1-h 2-h
            --input-times in.npz:times --land FILE --hull FILE --isobath 200 --landfall 2024-09-11T22 --out DIR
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

THR = (0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0)
INSIDE, OUTSIDE = "inside the area the control points surround", "outside the area the control points surround"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--ida", required=True); ap.add_argument("--run", required=True); ap.add_argument("--model", required=True)
    ap.add_argument("--inputs", nargs="+", required=True); ap.add_argument("--names", nargs="+", required=True); ap.add_argument("--input-times"); ap.add_argument("--add", type=float, default=0.0)
    ap.add_argument("--land", required=True); ap.add_argument("--hull"); ap.add_argument("--isobath", type=float, default=0.0); ap.add_argument("--landfall", required=True)
    ap.add_argument("--window", type=int, default=120); ap.add_argument("--step", type=int, default=4); ap.add_argument("--chunk", type=int, default=200000); ap.add_argument("--out", required=True)
    ap.add_argument("--groups", nargs="*", default=[], help="NAME=FILE[:key] ...: further groups of cells for the table")
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; assert len(a.inputs) == len(a.names); out.mkdir(parents=True); t00 = time.time()
    z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); ida = Path(a.ida); h, roms, lat, lon = grid(ida); NY, NX = h.shape
    d = netCDF4.Dataset(ida / f"water_level_{a.run}.nc"); tv = d["time"]; when = pd.to_datetime([str(x) for x in netCDF4.num2date(tv[:], tv.units)]); d.close()
    lf = pd.Timestamp(a.landfall); keep = np.asarray(abs((when - lf) / pd.Timedelta(hours=1)) <= a.window); pos = None
    if a.input_times:
        f, _, key = a.input_times.partition(":"); ti = pd.DatetimeIndex(pd.to_datetime(np.load(f)[key])); pos = ti.get_indexer(when); keep &= pos >= 0
    X = []
    for s in a.inputs:
        f, _, key = s.partition(":"); x = np.asarray(np.load(f)[key] if key else np.load(f), np.float64); x = x[pos[keep]] if pos is not None else x[keep]; x = x[:, model["used"]] + a.add; assert np.isfinite(x).all(), s; X.append(x)
    when = when[keep]; T = len(when); L = len(X)
    jj, ii = model["jj"], model["ii"]; N = len(jj); has = model["model"] > 0; land = (np.load(a.land)["dmax_no_storm"] <= 0.1)[jj, ii]; hc = h[jj, ii]; rm = roms[jj, ii]
    area = ~(rm & (hc > a.isobath)) if a.isobath > 0 else np.ones(N, bool); hull = np.load(a.hull)["area"][jj, ii] if a.hull else None
    print(f"{a.run}: {T} hours {when[0]} .. {when[-1]}; cells of the mapping model {N}, in the area {area.sum()}, with a model {(area & has).sum()}; land {(area & land).sum()}, of it with a model {(area & land & has).sum()}", flush=True)
    Y = load_depth(ida, a.run, h, roms, jj, ii)[keep]; Y[Y <= wet] = 0; print(f"numerical model read, {time.time() - t00:.0f} s", flush=True)
    yp = Y.max(0); sy = np.zeros(N); sy2 = np.zeros(N); sse = np.zeros((L, N)); pp = np.full((L, N), np.nan, np.float32)
    for s0 in range(0, N, a.chunk):
        sl = slice(s0, min(s0 + a.chunk, N)); y = Y[:, sl].astype(np.float64); sy[sl] = y.sum(0); sy2[sl] = (y ** 2).sum(0); idx = np.arange(sl.start, sl.stop); hm = has[sl]
        for k in range(L):
            p = predict(model, X[k], idx); p[p <= wet] = 0; p[:, ~hm] = 0; pp[k, sl] = np.where(hm, p.max(0), np.nan); sse[k, sl] = ((p - y) ** 2).sum(0)        # a cell without a model: dry
        if s0 % (a.chunk * 10) == 0:
            print(f"  cells {sl.stop} of {N}, {time.time() - t00:.0f} s", flush=True)
    del Y; print(f"mapping model applied, {time.time() - t00:.0f} s", flush=True)
    G = {"entire area (land and water)": area, "land": area & land, "water": area & ~land}
    if hull is not None:
        G.update({f"land {INSIDE}": area & land & hull, f"land {OUTSIDE}": area & land & ~hull, f"water {INSIDE}": area & ~land & hull, f"water {OUTSIDE}": area & ~land & ~hull})
    for s in a.groups:
        name, _, src = s.partition("="); f, _, key = src.partition(":"); G[name] = area & np.load(f)[key or "area"].astype(bool)[jj, ii]
    rows = []
    for g, m0 in G.items():
        for cells, m in (("all cells", m0), ("cells with a mapping model", m0 & has)):
            n = int(m.sum())
            if n == 0:
                continue
            y = yp[m].astype(np.float64); den = float(((y - y.mean()) ** 2).sum()); denh = float(sy2[m].sum() - sy[m].sum() ** 2 / (n * T))
            for k, name in enumerate(a.names):
                p = np.nan_to_num(pp[k, m]).astype(np.float64); dl = p - y; s = float(sse[k, m].sum())
                r = {"group": g, "cells": cells, "area_km2": n / 100, "hours": T, "input": name, "nse": 1 - float((dl ** 2).sum()) / den if den > 0 else np.nan, "rmse_m": float(np.sqrt((dl ** 2).mean())),
                     "mean_difference_m": float(dl.mean()), "averaged_flood_peak_numerical_model_m": float(y.mean()), "averaged_flood_peak_mapping_model_m": float(p.mean()),
                     "nse_every_hour": 1 - s / denh if denh > 0 else np.nan, "rmse_every_hour_m": float(np.sqrt(s / (n * T)))}
                for th in THR:
                    A, B = y > th, p > th; r[f"above_{th}m_numerical_model_km2"] = A.sum() / 100; r[f"above_{th}m_mapping_model_km2"] = B.sum() / 100; r[f"above_{th}m_both_km2"] = (A & B).sum() / 100
                rows.append(r)
    R = pd.DataFrame(rows); R.to_csv(out / "metrics.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    print(R[["group", "cells", "area_km2", "input", "nse", "rmse_m", "averaged_flood_peak_numerical_model_m", "averaged_flood_peak_mapping_model_m", "nse_every_hour", "rmse_every_hour_m"]].round(3).to_string())
    s = a.step; ny, nx = NY // s, NX // s

    def blocks(v, m, how):
        g = np.full((NY, NX), np.nan, np.float32); g[jj[m], ii[m]] = v[m]; b = g[:ny * s, :nx * s].reshape(ny, s, nx, s)
        with np.errstate(all="ignore"):
            return np.nanmax(np.nanmax(b, 3), 1) if how == "max" else np.nanmean(b, (1, 3)).astype(np.float32)

    def share(m):
        g = np.zeros((NY, NX), np.float32); g[jj[m], ii[m]] = 1; return g[:ny * s, :nx * s].reshape(ny, s, nx, s).mean((1, 3))

    o = {"lat": lat[:ny * s].reshape(ny, s).mean(1), "lon": lon[:nx * s].reshape(nx, s).mean(1), "names": np.array(a.names), "cell_share": share(np.ones(N, bool)), "area_share": share(area), "land_share": share(land), "water_share": share(~land),
         "land_model_share": share(land & has), "water_model_share": share(~land & has), "hull_share": share(hull) if hull is not None else share(np.ones(N, bool))}
    o["depth | numerical model, all land"] = blocks(yp, land, "max"); o["depth | numerical model"] = blocks(yp, land & has, "max"); o["level | numerical model"] = blocks(yp - hc, ~land & has & (yp > wet), "mean")
    o["level | numerical model, all water"] = blocks(yp - hc, ~land & (yp > wet), "mean")
    for k, name in enumerate(a.names):
        p = pp[k]; o[f"depth | {name}"] = blocks(p, land & has, "max"); o[f"level | {name}"] = blocks(p - hc, ~land & has & (np.nan_to_num(p) > wet), "mean"); o[f"difference | {name}"] = blocks(p - yp, has, "mean")
    np.savez_compressed(out / "fields.npz", **o); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
