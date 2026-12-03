"""Flood map: the mapping model against the numerical model as maps at chosen hours of one run.

The mapping model (after Bao et al. 2025) is fed with the water level at the control points - of the run itself, or observed, or
forecast (--inputs, with --input-times when its hours are not those of the run) - and gives the depth of every land cell that has a model; the numerical model gives the depth of the same cells in the same hours. Nothing is fitted
here and no numerical model is run: both are read.
For every hour of --times and for the largest depth within --window hours of --landfall the fields are stored in blocks of
--step x --step cells (largest value of the block), as the maps are drawn:
  numerical_model_all | <t>     land cells of the prediction area
  numerical_model | <t>         land cells that have a mapping model
  mapping_model | <t>           the same cells
For every hour of the run (hourly.csv) and for the whole window (summary.csv) the two are compared cell by cell (100 m) on the
land cells that have a model: RMSE, mean difference, flooded area above the thresholds in either and in both.
Depths up to the 'wet' depth of the model (0.05 m) count as 0 in both, as in the fit.
Input : --ida DIR (grid, water_level_<run>.nc), --run RUN, --model model.npz of p2m_paper.py, --inputs NPZ:key [T, control points],
        --land eval_<run>.npz of mapping_fit.py (dmax_no_storm), --landfall, --times
Output: --out DIR (new): fields.npz, hourly.csv, summary.csv
Usage : python p2m_maps_at_times.py --ida DIR --run Exp1_fully_coupled --model FILE --inputs sums_Exp1_fully_coupled.npz:X --land FILE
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

THR = (0.1, 0.3, 0.5, 1.0)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--ida", required=True); ap.add_argument("--run", required=True); ap.add_argument("--model", required=True); ap.add_argument("--inputs", required=True)
    ap.add_argument("--land", required=True); ap.add_argument("--landfall", required=True); ap.add_argument("--window", type=int, default=120); ap.add_argument("--times", nargs="+", required=True)
    ap.add_argument("--input-times", help="NPZ:key with the hours (text) of the rows of --inputs, when they are not the hours of the run; the hours both have are used"); ap.add_argument("--add", type=float, default=0.0, help="one amount (m) added to the inputs")
    ap.add_argument("--step", type=int, default=4); ap.add_argument("--chunk", type=int, default=200000); ap.add_argument("--out", required=True)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time()
    z = np.load(a.model); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); ida = Path(a.ida); h, roms, lat, lon = grid(ida); NY, NX = h.shape
    f, _, key = a.inputs.partition(":"); Xin = np.load(f)[key] if key else np.load(f); Xin = np.asarray(Xin, np.float64)[:, model["used"]] + a.add
    d = netCDF4.Dataset(ida / f"water_level_{a.run}.nc"); tv = d["time"]; when = pd.to_datetime([str(x) for x in netCDF4.num2date(tv[:], tv.units)]); d.close(); keep = np.ones(len(when), bool)
    if a.input_times:
        f, _, key = a.input_times.partition(":"); ti = pd.DatetimeIndex(pd.to_datetime(np.load(f)[key])); pos = ti.get_indexer(when); keep = pos >= 0; Xin = Xin[pos[keep]]; when = when[keep]
    assert len(when) == len(Xin) and np.isfinite(Xin).all(), (len(when), Xin.shape)
    land = np.load(a.land)["dmax_no_storm"] <= 0.1; sel = np.where(land[model["jj"], model["ii"]])[0]; jj, ii = model["jj"][sel], model["ii"][sel]; has = model["model"][sel] > 0; N = len(sel)
    print(f"{a.run}: {len(when)} hours {when[0]} .. {when[-1]}; land cells of the prediction area {N}, with a model {has.sum()}", flush=True)
    Y = load_depth(ida, a.run, h, roms, jj, ii)[keep]; Y[Y <= wet] = 0; print(f"numerical model read, {time.time() - t00:.0f} s", flush=True)
    P = np.full(Y.shape, np.nan, np.float32)
    for s0 in range(0, N, a.chunk):
        P[:, s0:s0 + a.chunk] = predict(model, Xin, sel[s0:s0 + a.chunk])
    P[P <= wet] = 0; print(f"mapping model applied, {time.time() - t00:.0f} s", flush=True)
    lf = pd.Timestamp(a.landfall); win = np.asarray(abs((when - lf) / pd.Timedelta(hours=1)) <= a.window); s = a.step; ny, nx = NY // s, NX // s

    def blocks(v, m):
        g = np.full((NY, NX), np.nan, np.float32); g[jj[m], ii[m]] = v[m]; b = g[:ny * s, :nx * s].reshape(ny, s, nx, s)
        with np.errstate(all="ignore"):
            return np.nanmax(np.nanmax(b, 3), 1)

    def share(m):
        g = np.zeros((NY, NX), np.float32); g[jj[m], ii[m]] = 1; return g[:ny * s, :nx * s].reshape(ny, s, nx, s).mean((1, 3))

    def score(y, p):
        dlt = (p - y).astype(np.float64); r = {"rmse_m": float(np.sqrt((dlt ** 2).mean())), "mean_difference_m": float(dlt.mean())}
        for t in THR:
            A, B = y > t, p > t; r[f"above_{t}m_numerical_model_km2"] = A.sum() / 100; r[f"above_{t}m_mapping_model_km2"] = B.sum() / 100; r[f"above_{t}m_both_km2"] = (A & B).sum() / 100; r[f"overlap_{t}m"] = (A & B).sum() / max((A | B).sum(), 1)
        return r

    allc = np.ones(N, bool); o = {"lat": lat[:ny * s].reshape(ny, s).mean(1), "lon": lon[:nx * s].reshape(nx, s).mean(1), "land_share": share(allc), "model_share": share(has)}; rows = []
    for k, t in enumerate(when):
        r = {"time_utc": t.strftime("%Y-%m-%d %H:%M"), "hours_from_landfall": (t - lf) / pd.Timedelta(hours=1), "in_window": bool(win[k]), **score(Y[k, has], P[k, has])}
        for th in THR:
            r[f"above_{th}m_numerical_model_all_land_km2"] = float((Y[k] > th).sum()) / 100
        rows.append(r)
    pd.DataFrame(rows).to_csv(out / "hourly.csv", index=False)
    for ts in a.times:
        k = int(np.where(when == pd.Timestamp(ts))[0][0]); tag = pd.Timestamp(ts).strftime("%Y%m%dT%H")
        o[f"numerical_model_all | {tag}"] = blocks(Y[k], allc); o[f"numerical_model | {tag}"] = blocks(Y[k], has); o[f"mapping_model | {tag}"] = blocks(P[k], has)
    yp, pp = Y[win].max(0), np.nanmax(P[win], 0); o["numerical_model_all | largest"] = blocks(yp, allc); o["numerical_model | largest"] = blocks(yp, has); o["mapping_model | largest"] = blocks(pp, has)
    np.savez_compressed(out / "fields.npz", **o)
    yw, pw = Y[win][:, has], P[win][:, has]; dlt = (pw - yw).astype(np.float64); sse = (dlt ** 2).sum(); n = dlt.size; var = (yw.astype(np.float64) ** 2).sum() - yw.sum(dtype=np.float64) ** 2 / n
    S = [{"what": "every hour of the window", "hours": int(win.sum()), "window": f"{when[win][0]} .. {when[win][-1]}", "land_cells_with_a_model_km2": has.sum() / 100, "land_cells_of_the_prediction_area_km2": N / 100, "nse": 1 - sse / var, "rmse_m": np.sqrt(sse / n), "mean_difference_m": dlt.mean()},
         {"what": "largest depth of the window", "hours": int(win.sum()), "window": f"{when[win][0]} .. {when[win][-1]}", "land_cells_with_a_model_km2": has.sum() / 100, "land_cells_of_the_prediction_area_km2": N / 100, **score(yp[has], pp[has])}]
    for th in THR:
        S[1][f"above_{th}m_numerical_model_all_land_km2"] = float((yp > th).sum()) / 100
    pd.DataFrame(S).to_csv(out / "summary.csv", index=False); pd.set_option("display.width", 250); print(pd.DataFrame(S).round(3).T.to_string()); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
