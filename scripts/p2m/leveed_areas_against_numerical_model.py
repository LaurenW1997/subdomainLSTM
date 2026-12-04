"""Check (4 December 2026): inside the leveed areas, the mapping model against the numerical model, on the land cells with a
mapping model (one cell per 400 m block). The trial product had no map inside the leveed areas until the forecast of
2026-12-04 18 UTC; this says what the map shows there once the mask is taken away.
Two mapping models: the one of the scheduled product (8 nearest control points, inside the area the control points surround)
and the one of the whole grid with all 30 control points.
1. Quiet hours of the numerical model (as in p2m_quiet_day_hourly_check.py) and the mapping models for one forecast of the
   trial product, 6 h ahead, with 0.35 m added (as the product does) and with nothing added.
2. Hurricane Francine hour by hour (inputs: observed levels and the forecasts 6 h ahead of fcmap_v3/inputs.npz, nothing added).
Depth of the numerical model as in mapping_fit.py: water_level + h on the cells of the ocean model, water_level itself on the
cells of the land model, cut at zero.
Reads only; run in p2m/ on sv7. Writes quiet_hours.csv, hourly_francine.csv and francine_largest_depth.csv into OUTDIR.
Usage : python leveed_areas_against_numerical_model.py OUTDIR INPUTS_CSV
        INPUTS_CSV: inputs.csv of a map of the trial product (the forecast of the quiet day)
"""
import glob
import sys

import netCDF4
import numpy as np
import pandas as pd

sys.path.insert(0, "../floodmap_trial/code"); from p2m_paper import predict  # noqa: E402

out, inputs = sys.argv[1], sys.argv[2]
lm = np.load("levee_v1/leveed_area_mask.npz")["mask"].astype(bool); land = np.load("fit_v3/eval_Exp1_fully_coupled.npz")["dmax_no_storm"] <= 0.1
G_ = netCDF4.Dataset("more_v1/runs/grid_lower_mississippi_100m.nc"); h = np.ma.filled(G_["h"][:], np.nan); roms = np.asarray(G_["domain_mask"][:]) == 1
M = {}; S = {}
for nm, f in (("mapping model of the scheduled product", "more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz"), ("mapping model of the whole grid, all 30 control points", "all_control_points_v1/model_whole_grid/model.npz")):
    z = np.load(f, allow_pickle=True); m = {k: z[k] for k in z.files}; M[nm] = m
    S[nm] = np.where((m["model"] > 0) & land[m["jj"], m["ii"]] & lm[m["jj"], m["ii"]] & (m["jj"] % 4 == 1) & (m["ii"] % 4 == 1))[0]
    print(nm, "| land cells with a model inside the leveed areas (one per 400 m):", len(S[nm]), "=", round(len(S[nm]) * 0.16), "km2; of the ocean model:", int(roms[m["jj"][S[nm]], m["ii"][S[nm]]].sum()), flush=True)
wet = float(next(iter(M.values()))["wet"]); A = 0.16


def nm_depth(D_, k_, jj, ii):
    w = np.ma.filled(D_["water_level"][k_], np.nan)[jj, ii]; y_ = np.nan_to_num(np.maximum(np.where(roms[jj, ii], w + h[jj, ii], w), 0), nan=0.0); return np.where(y_ > wet, y_, 0)


def mm_depth(nm, x):
    p = predict(M[nm], x[None, :], S[nm])[0]; return np.where(np.nan_to_num(p) > wet, p, 0)


# 1. quiet hours
I = np.load("fcmap_v3/inputs.npz", allow_pickle=True); I0 = I["lead0"][0]; g = pd.read_csv(inputs); g = g[g.lead_h == 6]; xq = g.input_of_the_mapping_model_m.to_numpy(float); Q = []
ops = sorted(glob.glob("more_v1/runs/water_level_operational_*.nc")); cases = [("Hurricane Ida hindcast, first hour of the window", "more_v1/runs/water_level_Exp1_fully_coupled.nc", 0), ("Hurricane Ida hindcast, 24 h later", "more_v1/runs/water_level_Exp1_fully_coupled.nc", 24),
         ("run without a storm (drought river), hour 100", "more_v1/runs/water_level_drought_river_no_storm.nc", 100), ("Hurricane Francine run, 5 days before landfall", "more_v1/runs/water_level_Francine_landfall_10_days.nc", 0), ("Hurricane Francine run, 2 days before landfall", "more_v1/runs/water_level_Francine_landfall_10_days.nc", 72)]
cases += [("operational run " + f.split("operational_")[1][:8] + ", hour 36", f, 36) for f in ops[::6]]
for nm in M:
    jj, ii = M[nm]["jj"][S[nm]], M[nm]["ii"][S[nm]]; used = M[nm]["used"]
    for add, lab in ((0.0, "0.35 m added"), (-0.35, "nothing added")):
        assert len(xq) == len(I0[used]); p = mm_depth(nm, xq + add); r ={"what": f"mapping model for the forecast of the quiet day, 6 h ahead, {lab}", "mapping_model": nm}
        for t in (0.1, 0.3, 0.5, 1.0):
            r[f"deeper_than_{t}_m_km2"] = float((p > t).sum() * A)
        Q.append(r); print(nm, "|", lab, "| deeper than 0.1 / 0.3 / 0.5 / 1 m: %.0f / %.0f / %.0f / %.0f km2" % tuple(r[f"deeper_than_{t}_m_km2"] for t in (0.1, 0.3, 0.5, 1.0)), flush=True)
    for name, f, k_ in cases:
        D_ = netCDF4.Dataset(f); y = nm_depth(D_, min(k_, len(D_["time"]) - 1), jj, ii); r = {"what": "numerical model: " + name, "mapping_model": nm}
        for t in (0.1, 0.3, 0.5, 1.0):
            r[f"deeper_than_{t}_m_km2"] = float((y > t).sum() * A)
        Q.append(r); print(nm, "| numerical model,", name, "| deeper than 0.1 / 0.3 / 0.5 / 1 m: %.0f / %.0f / %.0f / %.0f km2" % tuple(r[f"deeper_than_{t}_m_km2"] for t in (0.1, 0.3, 0.5, 1.0)), flush=True)
pd.DataFrame(Q).to_csv(f"{out}/quiet_hours.csv", index=False)

# 2. Hurricane Francine hour by hour
T = pd.to_datetime(I["times"]); t0 = pd.Timestamp("2024-09-06T22"); D = netCDF4.Dataset("more_v1/runs/water_level_Francine_landfall_10_days.nc"); rows = []; PK = {}
for hr in range(8, 241, 2):
    t = t0 + pd.Timedelta(hours=hr); k = np.where(T == t)[0]
    if len(k) != 1:
        continue
    for nm in M:
        jj, ii = M[nm]["jj"][S[nm]], M[nm]["ii"][S[nm]]; used = M[nm]["used"]; y = nm_depth(D, hr, jj, ii)
        for key, name in (("lead0", "observed levels"), ("lead6", "forecasts 6 h ahead")):
            x = I[key][k[0]][used]
            if not np.isfinite(x).all():
                continue
            p = mm_depth(nm, x); e = (p - y).astype(np.float64); a_, b_ = PK.setdefault((nm, name), [np.zeros(len(y)), np.zeros(len(y))]); np.maximum(a_, y, out=a_); np.maximum(b_, p, out=b_)
            rows.append({"time_utc": str(t), "hours_from_landfall": hr - 120, "inputs": name, "mapping_model": nm, "cells": len(y), "sum_of_squares": float((e ** 2).sum()), "rmse_m": float(np.sqrt((e ** 2).mean())), "bias_m": float(e.mean()),
                         "numerical_model_deeper_than_0.3_m_km2": float((y > 0.3).sum() * A), "mapping_model_deeper_than_0.3_m_km2": float((p > 0.3).sum() * A), "both_deeper_than_0.3_m_km2": float(((p > 0.3) & (y > 0.3)).sum() * A)})
R = pd.DataFrame(rows); R.to_csv(f"{out}/hourly_francine.csv", index=False); K = []
for (name, nm), g in R.groupby(["inputs", "mapping_model"]):
    y, p = PK[(nm, name)]; e = p - y; r = {"inputs": name, "mapping_model": nm, "hours": len(g), "rmse_all_hours_m": float(np.sqrt(g.sum_of_squares.sum() / g.cells.sum())), "bias_all_hours_m": float((g.bias_m * g.cells).sum() / g.cells.sum()),
                                           "area_ratio_median": float((g["mapping_model_deeper_than_0.3_m_km2"] / g["numerical_model_deeper_than_0.3_m_km2"].replace(0, np.nan)).median()), "largest_depth_rmse_m": float(np.sqrt((e ** 2).mean())), "largest_depth_mean_numerical_model_m": float(y.mean()), "largest_depth_mean_mapping_model_m": float(p.mean())}
    for t in (0.3, 0.5, 1.0):
        r[f"largest_depth_numerical_model_deeper_than_{t}_m_km2"] = float((y > t).sum() * A); r[f"largest_depth_mapping_model_deeper_than_{t}_m_km2"] = float((p > t).sum() * A)
    K.append(r); print({k_: (round(v, 3) if isinstance(v, float) else v) for k_, v in r.items()}, flush=True)
pd.DataFrame(K).to_csv(f"{out}/francine_largest_depth.csv", index=False)
