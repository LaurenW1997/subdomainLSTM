"""Flood map, Galveston100m: the mapping model against the numerical model, reported as in Bao et al. (2025), for a packed run.

The same numbers and fields as p2m_paper_format.py (the Louisiana report): peak flood depth of the numerical model and of the
mapping model within --window hours of --landfall, for any number of input series (--inputs, one per column of the table).
  groups   entire area (land and water), land, water; 'land' from land.npz of fit_packed.py
  cells    'all cells': every cell of the grid (with --isobath the ocean-model cells deeper than that are left out); a cell
           without a mapping model counts as dry in the mapping model. 'cells with a mapping model': the others are left out.
Depths up to the 'wet' depth of the model count as 0 in both, as in the fit. Nothing is fitted and no numerical model is run.
Input : --runs DIR (depth_<run>.npy, info_<run>.npz, grid.npz), --run, --model model.npz, --land land.npz,
        --inputs FILE:key ... [hours of the run, control points] with --names NAME ..., --landfall
Output: --out DIR (new): metrics.csv, fields.npz (blocks of --step x --step cells; lat2d, lon2d of the block centres, and lat, lon as one value per row / column;
        keys as p2m_paper_format.py), hourly.csv (RMSE and flooded area of every hour)
Usage : python paper_format_packed.py --runs DIR --run Nicholas --model FILE --land FILE --inputs in.npz:observed --names "observed levels"
            --landfall "2021-09-14 05:00" --out DIR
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

THR = (0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--run", required=True); ap.add_argument("--model", required=True); ap.add_argument("--land", required=True)
    ap.add_argument("--inputs", nargs="+", required=True); ap.add_argument("--names", nargs="+", required=True); ap.add_argument("--landfall", required=True); ap.add_argument("--isobath", type=float, default=0.0)
    ap.add_argument("--area-file", help="NPZ:key, boolean [y, x]: only these cells count (e.g. the prediction area of the paper)"); ap.add_argument("--window", type=int, default=120); ap.add_argument("--step", type=int, default=4); ap.add_argument("--chunk", type=int, default=200000); ap.add_argument("--out", required=True)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; assert len(a.inputs) == len(a.names); out.mkdir(parents=True); t00 = time.time(); R = Path(a.runs)
    z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); g = np.load(R / "grid.npz"); h = g["h"]; roms = g["mask_rho"] == 1; lat, lon = g["lat"], g["lon"]; NY, NX = h.shape; NA = NY * NX
    when = pd.DatetimeIndex(pd.to_datetime(np.load(R / f"info_{a.run}.npz")["times"])); keep = np.where(np.asarray(abs((when - pd.Timestamp(a.landfall)) / pd.Timedelta(hours=1)) <= a.window))[0]; T = len(keep); L = len(a.inputs)
    X = []
    for s in a.inputs:
        f, _, key = s.rpartition(":"); x = np.asarray(np.load(f)[key], np.float64)[keep]; assert x.shape[1] == len(model["xmean"]) and np.isfinite(x).all(), s; X.append(x)
    jj, ii = model["jj"].astype(np.int64), model["ii"].astype(np.int64); N = len(jj); flat = jj * NX + ii; has = model["model"] > 0; land = np.load(a.land)["land"].ravel(); hf = h.ravel()
    area = ~(roms.ravel() & (hf > a.isobath)) if a.isobath > 0 else np.ones(NA, bool); hasA = np.zeros(NA, bool); hasA[flat] = has
    if a.area_file:
        f_, _, key_ = a.area_file.rpartition(":"); area &= np.load(f_)[key_].astype(bool).ravel()
    print(f"{a.run}: {T} hours {when[keep[0]]} .. {when[keep[-1]]}; grid {NA} cells, in the area {area.sum()}, with a model {(area & hasA).sum()}; land {(area & land).sum()}, of it with a model {(area & land & hasA).sum()}", flush=True)
    mm = np.load(R / f"depth_{a.run}.npy", mmap_mode="r"); Y = np.empty((T, N), np.float32); yp = np.zeros(NA, np.float32); sy = np.zeros(NA); sy2 = np.zeros(NA); areaH = np.zeros((T, len(THR)))
    for n, k in enumerate(keep):
        x = np.array(mm[k]).ravel(); x[x <= wet] = 0; np.maximum(yp, x, out=yp); sy += x; sy2 += x.astype(np.float64) ** 2; Y[n] = x[flat]; areaH[n] = [(x[area & land] > th).sum() / 100 for th in THR]
    print(f"numerical model read, {time.time() - t00:.0f} s", flush=True)
    sse = np.tile(sy2, (L, 1)); pp = np.full((L, NA), np.nan, np.float32); seh = np.zeros((L, T, 3)); arP = np.zeros((L, T, len(THR)))      # hourly: squared error of the cells with a model (entire, land, water); flooded land
    landM = land[flat]; areaM = area[flat]
    for s0 in range(0, N, a.chunk):
        sl = slice(s0, min(s0 + a.chunk, N)); y = Y[:, sl].astype(np.float64); idx = np.arange(sl.start, sl.stop); hm = has[sl]; am = areaM[sl] & hm; lm = landM[sl]
        for k in range(L):
            p = predict(model, X[k], idx); p[p <= wet] = 0; p[:, ~hm] = 0; pp[k, flat[sl]] = np.where(hm, p.max(0), np.nan); e2 = (p - y) ** 2; sse[k, flat[sl]] = e2.sum(0)
            seh[k, :, 0] += e2[:, am].sum(1); seh[k, :, 1] += e2[:, am & lm].sum(1); seh[k, :, 2] += e2[:, am & ~lm].sum(1); arP[k] += np.stack([(p[:, areaM[sl] & lm] > th).sum(1) / 100 for th in THR], 1)
        if s0 % (a.chunk * 5) == 0:
            print(f"  cells {sl.stop} of {N}, {time.time() - t00:.0f} s", flush=True)
    del Y; print(f"mapping model applied, {time.time() - t00:.0f} s", flush=True)
    G = {"entire area (land and water)": area, "land": area & land, "water": area & ~land}; rows = []
    for gname, m0 in G.items():
        for cells, m in (("all cells", m0), ("cells with a mapping model", m0 & hasA)):
            n = int(m.sum())
            if n == 0:
                continue
            y = yp[m].astype(np.float64); den = float(((y - y.mean()) ** 2).sum()); denh = float(sy2[m].sum() - sy[m].sum() ** 2 / (n * T))
            for k, name in enumerate(a.names):
                p = np.nan_to_num(pp[k, m]).astype(np.float64); dl = p - y; s = float(sse[k, m].sum())
                r = {"group": gname, "cells": cells, "area_km2": n / 100, "hours": T, "input": name, "nse": 1 - float((dl ** 2).sum()) / den if den > 0 else np.nan, "rmse_m": float(np.sqrt((dl ** 2).mean())),
                     "mean_difference_m": float(dl.mean()), "averaged_flood_peak_numerical_model_m": float(y.mean()), "averaged_flood_peak_mapping_model_m": float(p.mean()),
                     "nse_every_hour": 1 - s / denh if denh > 0 else np.nan, "rmse_every_hour_m": float(np.sqrt(s / (n * T)))}
                for th in THR:
                    A, B = y > th, p > th; r[f"above_{th}m_numerical_model_km2"] = A.sum() / 100; r[f"above_{th}m_mapping_model_km2"] = B.sum() / 100; r[f"above_{th}m_both_km2"] = (A & B).sum() / 100
                rows.append(r)
    M = pd.DataFrame(rows); M.to_csv(out / "metrics.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    print(M[["group", "cells", "area_km2", "input", "nse", "rmse_m", "averaged_flood_peak_numerical_model_m", "averaged_flood_peak_mapping_model_m", "nse_every_hour", "rmse_every_hour_m"]].round(3).to_string())
    nm = [int((area & hasA).sum()), int((area & hasA & land).sum()), int((area & hasA & ~land).sum())]; H = pd.DataFrame({"time": when[keep]})
    for i_, th in enumerate(THR):
        H[f"land_above_{th}m_numerical_model_km2"] = areaH[:, i_]
    for k, name in enumerate(a.names):
        for c_, gname in enumerate(("entire", "land", "water")):
            H[f"rmse_m | {gname} | {name}"] = np.sqrt(seh[k, :, c_] / max(nm[c_], 1))
        for i_, th in enumerate(THR):
            H[f"land_above_{th}m_km2 | {name}"] = arP[k, :, i_]
    H.to_csv(out / "hourly.csv", index=False); s = a.step; ny, nx = NY // s, NX // s

    def blocks(v, m, how):
        gq = np.where(m, v, np.nan).astype(np.float32).reshape(NY, NX)[:ny * s, :nx * s].reshape(ny, s, nx, s)
        with np.errstate(all="ignore"):
            return np.nanmax(np.nanmax(gq, 3), 1) if how == "max" else np.nanmean(gq, (1, 3)).astype(np.float32)

    def share(m):
        return m.reshape(NY, NX)[:ny * s, :nx * s].reshape(ny, s, nx, s).mean((1, 3)).astype(np.float32)

    lat2 = lat[:ny * s, :nx * s].reshape(ny, s, nx, s).mean((1, 3)); lon2 = lon[:ny * s, :nx * s].reshape(ny, s, nx, s).mean((1, 3))     # lat, lon: one value per row / column (means), for programs that take a regular grid
    o = {"lat": lat2.mean(1), "lon": lon2.mean(0), "lat2d": lat2, "lon2d": lon2, "names": np.array(a.names), "cell_share": share(np.ones(NA, bool)), "area_share": share(area),
         "land_share": share(land), "water_share": share(~land), "land_model_share": share(land & hasA), "water_model_share": share(~land & hasA), "hull_share": share(np.ones(NA, bool))}
    o["depth | numerical model, all land"] = blocks(yp, land, "max"); o["depth | numerical model"] = blocks(yp, land & hasA, "max"); o["level | numerical model"] = blocks(yp - hf, ~land & hasA & (yp > wet), "mean")
    o["level | numerical model, all water"] = blocks(yp - hf, ~land & (yp > wet), "mean")
    for k, name in enumerate(a.names):
        p = pp[k]; o[f"depth | {name}"] = blocks(p, land & hasA, "max"); o[f"level | {name}"] = blocks(p - hf, ~land & hasA & (np.nan_to_num(p) > wet), "mean"); o[f"difference | {name}"] = blocks(p - yp, hasA, "mean")
    np.savez_compressed(out / "fields.npz", **o); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
