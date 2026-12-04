"""Trial (4 December 2026): Hurricane Francine hour by hour, the mapping model of the whole grid with all 30 control points and
with the 8 nearest against the numerical model, on the land cells of the mapping model (source 2 of the trial map; one cell
per 400 m block). Inputs: observed levels and the forecasts 6 h ahead (fcmap_v3/inputs.npz), nothing added.
Depth of the numerical model as in mapping_fit.py: water_level + h on the cells of the ocean model, water_level itself on the cells
of the land model, cut at zero (hourly_check.py added h on the land model too, which is wrong; its results are not to be used).
Also: the numerical model at quiet hours (first hours of the Ida hindcast, before Francine, operational runs) on the same cells,
and the mapping models for the forecast of 2026-12-04 12 UTC, 6 h ahead, with and without 0.35 m added.
Reads only; writes hourly_francine.csv and quiet_hours.csv into the folder given. Usage: python hourly_check_v2.py OUTDIR"""
import sys
import netCDF4
import numpy as np
import pandas as pd
sys.path.insert(0, "../floodmap_trial/code"); from p2m_paper import predict
out = sys.argv[1]; B = netCDF4.Dataset("../floodmap_trial/check_auto_v15/floodmaps/20261204T12/floodmap.nc"); src = np.ma.filled(B["source"][:], -1); NY, NX = src.shape; lat = B["lat"][:].data
hull = np.load("paper_v1/prediction_area_hull.npz")["area"].astype(bool); G_ = netCDF4.Dataset("more_v1/runs/grid_lower_mississippi_100m.nc"); h = np.ma.filled(G_["h"][:], np.nan); roms = np.asarray(G_["domain_mask"][:]) == 1
M = {}; S = {}
for nm, f in (("all 30 control points", "all_control_points_v1/model_whole_grid/model.npz"), ("8 nearest control points", "whole_domain_v1/model_whole_grid/model.npz")):
    z = np.load(f, allow_pickle=True); m = {k: z[k] for k in z.files}; s = np.where((m["model"] > 0) & (src[m["jj"], m["ii"]] == 2) & (m["jj"] % 4 == 1) & (m["ii"] % 4 == 1))[0]
    M[nm] = m; S[nm] = s[np.argsort(m["jj"][s].astype(np.int64) * NX + m["ii"][s], kind="stable")]
m0 = M["all 30 control points"]; jj, ii = m0["jj"][S["all 30 control points"]], m0["ii"][S["all 30 control points"]]; assert all((M[k]["jj"][S[k]] == jj).all() and (M[k]["ii"][S[k]] == ii).all() for k in M)
used = m0["used"]; wet = float(m0["wet"]); inh = hull[jj, ii]; nor = (lat[jj] > 30.3) & ~inh; print("cells", len(jj), "inside", int(inh.sum()), "outside", int((~inh).sum()), flush=True)
print("cells of the ocean model among them:", int(roms[jj, ii].sum()), flush=True)


def nm_depth(D_, k_):
    w = np.ma.filled(D_["water_level"][k_], np.nan)[jj, ii]; y_ = np.nan_to_num(np.maximum(np.where(roms[jj, ii], w + h[jj, ii], w), 0), nan=0.0); return np.where(y_ > wet, y_, 0)


Q = []; g = pd.read_csv("../floodmap_trial/floodmaps/20261204T12/inputs.csv"); g = g[g.lead_h == 6]; xq = g.input_of_the_mapping_model_m.to_numpy(float); P = {}
for nm in M:
    for add, lab in ((0.0, "0.35 m added"), (-0.35, "nothing added")):
        p = predict(M[nm], (xq + add)[None, :], S[nm])[0]; P[(nm, lab)] = np.where(np.nan_to_num(p) > wet, p, 0)
import glob
ops = sorted(glob.glob("more_v1/runs/water_level_operational_*.nc")); cases = [("Hurricane Ida hindcast, first hour of the window", "more_v1/runs/water_level_Exp1_fully_coupled.nc", 0), ("Hurricane Ida hindcast, 24 h later", "more_v1/runs/water_level_Exp1_fully_coupled.nc", 24),
         ("run without a storm (drought river), hour 100", "more_v1/runs/water_level_drought_river_no_storm.nc", 100), ("Hurricane Francine run, 5 days before landfall", "more_v1/runs/water_level_Francine_landfall_10_days.nc", 0), ("Hurricane Francine run, 2 days before landfall", "more_v1/runs/water_level_Francine_landfall_10_days.nc", 72)]
cases += [("operational run " + f.split("operational_")[1][:8] + ", hour 36", f, 36) for f in ops[::6]]
for name, f, k_ in cases:
    D_ = netCDF4.Dataset(f); y = nm_depth(D_, min(k_, len(D_["time"]) - 1)); r = {"numerical_model": name}
    for q, msk in (("inside", inh), ("outside", ~inh), ("outside_north_of_30.3N", nor)):
        r[f"{q}_numerical_model_deeper_than_0.3_m_km2"] = float((y[msk] > 0.3).sum() * 0.16); r[f"{q}_numerical_model_deeper_than_0.1_m_km2"] = float((y[msk] > 0.1).sum() * 0.16)
        for (nm, lab), p in P.items():
            r[f"{q} | {nm}, {lab} | deeper than 0.3 m km2"] = float((p[msk] > 0.3).sum() * 0.16); r[f"{q} | {nm}, {lab} | of it numerical model below 0.05 m km2"] = float(((p[msk] > 0.3) & (y[msk] <= 0.05)).sum() * 0.16); r[f"{q} | {nm}, {lab} | of it numerical model deeper than 0.3 m km2"] = float(((p[msk] > 0.3) & (y[msk] > 0.3)).sum() * 0.16)
    Q.append(r); print(name, "| numerical model deeper than 0.3 m: inside %.0f, outside %.0f (north %.0f) km2" % (r["inside_numerical_model_deeper_than_0.3_m_km2"], r["outside_numerical_model_deeper_than_0.3_m_km2"], r["outside_north_of_30.3N_numerical_model_deeper_than_0.3_m_km2"]), flush=True)
pd.DataFrame(Q).to_csv(f"{out}/quiet_hours.csv", index=False)
for (nm, lab), p in P.items():
    print("forecast of 2026-12-04 12 UTC, 6 h ahead |", nm, "|", lab, "| deeper than 0.3 m: inside %.0f, outside %.0f (north %.0f) km2" % ((p[inh] > 0.3).sum() * 0.16, (p[~inh] > 0.3).sum() * 0.16, (p[nor] > 0.3).sum() * 0.16), flush=True)
I = np.load("fcmap_v3/inputs.npz", allow_pickle=True); T = pd.to_datetime(I["times"]); t0 = pd.Timestamp("2024-09-06T22"); D = netCDF4.Dataset("more_v1/runs/water_level_Francine_landfall_10_days.nc"); rows = []
for hr in range(8, 241, 2):
    t = t0 + pd.Timedelta(hours=hr); k = np.where(T == t)[0]
    if len(k) != 1:
        continue
    y = nm_depth(D, hr)
    for key, name in (("lead0", "observed levels"), ("lead6", "forecasts 6 h ahead")):
        x = I[key][k[0]][used]
        if not np.isfinite(x).all():
            continue
        for nm in M:
            p = predict(M[nm], x[None, :], S[nm])[0]; p = np.where(np.nan_to_num(p) > wet, p, 0); r = {"time_utc": str(t), "hours_from_landfall": hr - 120, "inputs": name, "mapping_model": nm}
            for q, msk in (("inside", inh), ("outside", ~inh), ("outside_north_of_30.3N", nor)):
                e = p[msk] - y[msk]; r[f"{q}_cells"] = int(msk.sum()); r[f"{q}_sum_of_squares"] = float((e.astype(np.float64) ** 2).sum()); r[f"{q}_rmse_m"] = float(np.sqrt((e.astype(np.float64) ** 2).mean())); r[f"{q}_bias_m"] = float(e.mean())
                r[f"{q}_numerical_model_deeper_than_0.3_m_km2"] = float((y[msk] > 0.3).sum() * 0.16); r[f"{q}_mapping_model_deeper_than_0.3_m_km2"] = float((p[msk] > 0.3).sum() * 0.16); r[f"{q}_both_deeper_than_0.3_m_km2"] = float(((p[msk] > 0.3) & (y[msk] > 0.3)).sum() * 0.16)
            rows.append(r)
    if hr % 24 == 8:
        print(t, flush=True)
R = pd.DataFrame(rows); R.to_csv(f"{out}/hourly_francine.csv", index=False)
for (name, nm), g in R.groupby(["inputs", "mapping_model"]):
    print(f"{name:>22s} | {nm:>26s} | hours {len(g)} | RMSE over all hours: outside {np.sqrt(g['outside_sum_of_squares'].sum() / g['outside_cells'].sum()):.3f} m, inside {np.sqrt(g['inside_sum_of_squares'].sum() / g['inside_cells'].sum()):.3f} m | hours with the lower RMSE than the other model: see the file")
