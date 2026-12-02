"""Flood map: why the map is about 1 m low at Chicot Pass in the Atchafalaya basin (read only, text on standard output).

Chicot Pass near Myette Point (USGS 073815450) stands in a water block of the land model, 32 km up the Atchafalaya basin from
Morgan City. At the replayed forecast times the level of the map there is 0.0 to 0.65 m while 0.5 to 2.7 m is observed.
Part 1, the cell of the gauge: the control points its model uses and their weights; the level the numerical model has at this
        cell in every training run of the mapping model, with the level at Baton Rouge and Morgan City in the same run; the
        level observed at the gauge since 2016, by stage of the Mississippi at Baton Rouge, and in the days of the training runs.
Part 2, how far it reaches: every gauge of the dataset around the basin, the rise of its daily level per metre of rise at
        Baton Rouge (a gauge inside the floodway follows the river, one outside does not), whether its cell has a model and
        whether it lies in a leveed area; the number of cells with a model in two boxes over the floodway.
Paths are those of the user's own folder on the server; nothing is written.
Usage : python mapping_model_atchafalaya_check.py   (from /data/ywan245/subdomainLSTM, venv)
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, netCDF4
R = Path("/data/ywan245/subdomainLSTM"); P = R / "p2m"; sys.path.insert(0, str(R / "floodmap_trial/code"))
from mapping_fit import grid
m = np.load(P / "more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz"); jj, ii = m["jj"], m["ii"]; h, roms, lat, lon = grid(P / "more_v1/runs"); NY, NX = h.shape; print("grid", h.shape, "lat", lat.shape)
LA, LO = np.meshgrid(lat, lon, indexing="ij")
idx = np.full((NY, NX), -1, np.int64); idx[jj, ii] = np.arange(len(jj)); land = np.load(P / "fit_v3/eval_Exp1_fully_coupled.npz")["dmax_no_storm"] <= 0.1
c = pd.read_csv(P / "more_v1/sums/controls_used.csv", dtype={"station_id": str}); used = m["used"]; cu = c[used].reset_index(drop=True); nm = [f"{r.name[:34]} ({r.station_id})" for r in cu.itertuples()]
GL, GO = 29.8927, -91.44567; d2 = ((LA - GL) * 111.2) ** 2 + ((LO - GO) * 111.2 * np.cos(np.deg2rad(GL))) ** 2; j0, i0 = np.unravel_index(np.argmin(d2), d2.shape); print("gauge cell", j0, i0, "h", h[j0, i0], "ocean model" if roms[j0, i0] else "land model", "has a model", idx[j0, i0] >= 0)
J, I = np.mgrid[j0 - 8:j0 + 9, i0 - 8:i0 + 9]; q = idx[J, I].ravel(); q = q[q >= 0]; print("cells with a model within 800 m:", len(q), "types", np.bincount(m["type"][q]).tolist(), "models", np.bincount(m["model"][q], minlength=5).tolist(), "land (dry without a storm)", int(land[jj[q], ii[q]].sum()), "bed h of these", np.round(np.percentile(h[jj[q], ii[q]], [0, 50, 100]), 2).tolist())
w = q[(m["model"][q] == 1) & ~land[jj[q], ii[q]]]; dd = d2[jj[w], ii[w]]; k = w[np.argmin(dd)]; cj, ci = int(jj[k]), int(ii[k]); print("cell taken", cj, ci, "distance km", round(float(np.sqrt(dd.min())), 2), "h", float(h[cj, ci]))
cols = m["cols"][k]; co = m["coef_linear"][k]; xs = m["xstd"]; print("intercept", round(float(co[0]), 3))
for cc, b in sorted(zip(cols, co[1:]), key=lambda t: -abs(t[1] * xs[t[0]])):
    dk = float(np.hypot((cu.lat[cc] - GL) * 111.2, (cu.lon[cc] - GO) * 111.2 * np.cos(np.deg2rad(GL)))); print(f"  {nm[cc]:50s} {dk:5.0f} km  coefficient {b:+.3f} per m, times the spread of this input {b * xs[cc]:+.3f} m")
ks = [list(zip(cu.source, cu.station_id)).index(("USGS", s)) for s in ("07374000", "07381600")]; ucols = np.where(used)[0]; rows = []
for r in [str(x) for x in m["train_runs"]]:
    d = netCDF4.Dataset(P / f"more_v1/runs/water_level_{r}.nc"); v = d["water_level"]; y = np.ma.filled(v[:, cj, ci], np.nan).astype(float); d.close(); lv = y - h[cj, ci] if not roms[cj, ci] else y
    X = np.load(P / f"more_v1/sums/sums_{r}.npz")["X"]; rows.append((r, len(lv), np.nanmin(lv), np.nanmean(lv), np.nanmax(lv), X[:, ucols[ks[0]]].min(), X[:, ucols[ks[0]]].max(), X[:, ucols[ks[1]]].min(), X[:, ucols[ks[1]]].max()))
t = pd.DataFrame(rows, columns=["run", "hours", "cell_min", "cell_mean", "cell_max", "BR_min", "BR_max", "MC_min", "MC_max"]); t["group"] = t.run.str.replace(r"_\d{8}$", "", regex=True); pd.set_option("display.width", 220)
print(t[~t.run.str.startswith("operational")].round(2).to_string(index=False)); o = t[t.run.str.startswith("operational")]; print("operational runs:", len(o), "cell level", round(o.cell_min.min(), 2), "to", round(o.cell_max.max(), 2), "mean", round(o.cell_mean.mean(), 2), "| Baton Rouge input", round(o.BR_min.min(), 2), "to", round(o.BR_max.max(), 2), "| Morgan City input", round(o.MC_min.min(), 2), "to", round(o.MC_max.max(), 2))
print("all training: cell level", round(t.cell_min.min(), 2), "to", round(t.cell_max.max(), 2), "(frame of the numerical model; the page adds 0.35 m and the tie)")
ds = R / "data/dataset_v6"; sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); row = {(s, i): int(r_) for s, i, r_ in zip(sd.source, sd.station_id, sd.row)}
i0_ = int(np.searchsorted(tm, pd.Timestamp("2016-01-01"))); ob = pd.Series(np.asarray(vals[row[("USGS", "073815450")], i0_:], float), index=tm[i0_:]); br = pd.Series(np.asarray(vals[row[("USGS", "07374000")], i0_:], float), index=tm[i0_:]); mc = pd.Series(np.asarray(vals[row[("USGS", "07381600")], i0_:], float), index=tm[i0_:])
print("Chicot Pass observed since 2016: hours", int(ob.notna().sum()), "first", ob.dropna().index[0], "quantiles 5/25/50/75/95/max", ob.quantile([.05, .25, .5, .75, .95, 1]).round(2).tolist()); f = ob.notna() & br.notna()
print("with Baton Rouge: r", round(ob[f].corr(br[f]), 3), "slope m per m", round(np.polyfit(br[f], ob[f], 1)[0], 3), "| share of hours with Chicot above 1.0 m", round(float((ob > 1.0).mean() / ob.notna().mean()), 2), "above 1.5 m", round(float((ob > 1.5).mean() / ob.notna().mean()), 2))
for lo, hi in ((0, 3), (3, 6), (6, 9), (9, 14)):
    g = f & (br >= lo) & (br < hi); print(f"  Baton Rouge {lo}-{hi} m: {int(g.sum()):6d} hours, Chicot Pass median {ob[g].median():.2f} m, Morgan City median {mc[g].median():.2f} m")
for y0, y1, n_ in (("2026-07-08", "2026-11-24", "operational runs, Jul to Nov 2026"), ("2024-09-06", "2024-09-16", "Francine run"), ("2021-08-24", "2021-09-04", "Ida runs")):
    g = (ob.index >= y0) & (ob.index < y1); print(f"  observed in the days of the {n_}: Chicot Pass {ob[g].min():.2f} to {ob[g].max():.2f} m (median {ob[g].median():.2f}), Baton Rouge {br[g].min():.2f} to {br[g].max():.2f} m")
of = pd.read_csv(P / "obs_v3/stations.csv", dtype={"station_id": str}); print(of[of.station_id.str.contains("73815450")].to_string())
print(); print("part 2"); has = np.zeros((NY, NX), bool); has[jj[m["model"] > 0], ii[m["model"] > 0]] = True
lv = np.load(P / "levee_v1/leveed_area_mask.npz"); print("levee file", {k: lv[k].shape for k in lv.files}); leveed = lv[lv.files[0]].astype(bool)
i0 = int(np.searchsorted(tm, pd.Timestamp("2016-01-01"))); nd = (len(tm) - i0) // 24
day = lambda r: np.nanmean(np.where(np.isfinite(x := np.asarray(vals[int(r), i0:i0 + nd * 24], float)), x, np.nan).reshape(nd, 24), 1)
import warnings; warnings.simplefilter("ignore")
br = day(sd[(sd.source == "USGS") & (sd.station_id == "07374000")].row.iloc[0]); box = sd[(sd.lat > 29.35) & (sd.lat < 30.35) & (sd.lon > -91.95) & (sd.lon < -90.95)]; out = []
for r in box.itertuples():
    y = day(r.row); f = np.isfinite(y) & np.isfinite(br)
    if f.sum() < 365: continue
    j = int(np.argmin(np.abs(lat - r.lat))); i = int(np.argmin(np.abs(lon - r.lon))); sl = np.polyfit(br[f], y[f], 1)[0]
    out.append((r.source, r.station_id, str(r.name)[:44], round(r.lat, 3), round(r.lon, 3), int(f.sum()), round(float(np.corrcoef(br[f], y[f])[0, 1]), 2), round(float(sl), 3), round(float(np.nanpercentile(y, 95) - np.nanpercentile(y, 5)), 2), bool(has[j, i]), bool(leveed[j, i]) if leveed.shape == has.shape else None, "ocean" if roms[j, i] else "land"))
o = pd.DataFrame(out, columns=["source", "id", "name", "lat", "lon", "days", "r_with_BR", "m_per_m_BR", "range_5_95", "cell_has_model", "leveed", "model"]); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(o.sort_values("m_per_m_BR", ascending=False).to_string(index=False))
# rough size: cells with a model in the floodway box north of Morgan City
for name, b in (("29.72-30.10 N, 91.60-91.25 W", (29.72, 30.10, -91.60, -91.25)), ("29.72-29.95 N, 91.55-91.30 W", (29.72, 29.95, -91.55, -91.30))):
    g = (LA > b[0]) & (LA < b[1]) & (LO > b[2]) & (LO < b[3]); print(name, "cells", int(g.sum()), "with a model", int((g & has).sum()), "of these leveed", int((g & has & leveed).sum()) if leveed.shape == has.shape else "?", "northmost row with a model: lat", round(float(lat[np.where((g & has).any(1))[0].max()]), 3) if (g & has).any() else None)
