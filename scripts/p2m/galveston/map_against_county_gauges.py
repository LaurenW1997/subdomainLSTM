"""Flood map, Galveston100m: the map of a storm against the gauges of a county network that are in no data of the fit
(depth_at_points_packed.py read the numerical model and the mapping model at the cells around every gauge).

The cell that stands for a gauge is chosen without the observations: the lowest bed within --radius-m of the gauge (the channel,
as far as the 100 m grid has one). Level = bed + depth, the bed where the cell is dry. Two comparisons, on the full hours of
--window (hours either side of --landfall):
  rise    every series above its own level of the calm days --calm (median): RMSE of the hourly rise, error of the highest rise,
          hours the peak comes late. Needs no datum and no channel at the right height; this is the main one.
  level   the level itself against the observed one, taken as NAVD88 (checked only where the gauge stands at a USGS gauge)
Groups: gauge at a control point of the mapping model (its own reading is an input of the map fed with observed levels), gauge
at another USGS gauge of the water-level model, gauge of the county alone.
Input : --points points.npz, --stage CSV (datetime_UTC, one column per site, feet), --table CSV of the network,
        --kept control points of the mapping model (station ids), --stations data/dataset_v3/stations.csv
Output: <out>_gauges.csv, <out>_summary.csv, <out>.png, <out>_stations.png
Usage : python scripts/p2m/galveston/map_against_county_gauges.py --points FILE --stage FILE --table FILE --kept FILE
            --landfall 2021-09-14T05:00 --calm 2021-09-07 2021-09-12 --storm-name "Hurricane Nicholas (2021)" --out PREFIX
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--points", required=True); ap.add_argument("--stage", required=True); ap.add_argument("--table", required=True); ap.add_argument("--kept", required=True); ap.add_argument("--stations", default="data/dataset_v3/stations.csv")
ap.add_argument("--unit-m", type=float, default=0.3048); ap.add_argument("--use", nargs="*", default=[]); ap.add_argument("--leave-out", nargs="*", default=[]); ap.add_argument("--landfall", required=True); ap.add_argument("--window", type=int, default=120); ap.add_argument("--calm", nargs=2, required=True)
ap.add_argument("--radius-m", type=float, default=200.0); ap.add_argument("--min-rise", type=float, default=0.3); ap.add_argument("--storm-name", required=True); ap.add_argument("--examples", nargs="+", default=[]); ap.add_argument("--out", required=True); a = ap.parse_args()
for f in (a.out + "_gauges.csv", a.out + ".png"):
    assert not Path(f).exists(), f"{f} exists"
z = np.load(a.points, allow_pickle=True); ids = [str(s) for s in z["id"]]; tm = pd.DatetimeIndex(pd.to_datetime(z["times"])); names = [str(n) for n in z["names"]]; wet = float(z["wet"])
keep = np.where(np.asarray(abs((tm - pd.Timestamp(a.landfall)) / pd.Timedelta(hours=1)) <= a.window))[0]; tw = tm[keep]; calm_k = np.where((tm >= pd.Timestamp(a.calm[0])) & (tm < pd.Timestamp(a.calm[1]) + pd.Timedelta(days=1)))[0]; assert len(calm_k) >= 48, "the run does not hold the calm days"
S = pd.read_csv(a.stage); t = pd.to_datetime(S.datetime_UTC); S = S.drop(columns=[c for c in S.columns if c.startswith("datetime")]).astype(float) * a.unit_m; S.index = t
for u in a.use:
    c, o = u.split("="); S[c] = S[o]
g = pd.read_csv(a.table); g = g[g.lat.notna()].drop_duplicates("site_id").set_index(g[g.lat.notna()].drop_duplicates("site_id").site_id.astype(str)); kept = set(Path(a.kept).read_text().split())
st = pd.read_csv(a.stations, dtype={"station_id": str}); kx = np.cos(np.deg2rad(29.8)); cell_km = np.hypot((z["cell_lat"] - z["lat"][:, None]) * 111.2, (z["cell_lon"] - z["lon"][:, None]) * 111.2 * kx); bed = z["bed"].astype(float); has = z["has_model"]
rows, SER = [], {}
for k, s in enumerate(ids):
    if s not in S.columns or s in set(a.leave_out) or not bool(z["inside"][k]):
        continue
    ob = S[s]; ob = ob[ob.index.minute == 0].reindex(tm); oc = ob.iloc[calm_k]; ow = ob.iloc[keep]
    if oc.notna().sum() < 48 or ow.notna().mean() < 0.9:
        continue
    near = cell_km[k] <= a.radius_m / 1000 + 1e-9; c = int(np.where(near, bed[k], np.inf).argmin()); c0 = int(cell_km[k].argmin()); d = np.hypot((st.lat - z["lat"][k]) * 111.2, (st.lon - z["lon"][k]) * 111.2 * kx); j = int(d.idxmin()); usgs = st.station_id[j] if d[j] <= 0.2 else ""
    group = "control point of the mapping model" if usgs in kept else ("other gauge of the water-level model" if usgs else "gauge of the county alone"); loc = re.sub(r"^\S+\s+", "", str(g.location[s])); o0 = float(oc.median()); m = ow.notna().to_numpy()
    r = dict(site=s, name=loc, stream=loc.split(" @ ")[0].strip(), lat=float(z["lat"][k]), lon=float(z["lon"][k]), usgs=usgs, group=group, cell_m_from_the_gauge=1000 * cell_km[k, c], bed_of_the_cell_m=bed[k, c], bed_of_the_nearest_cell_m=bed[k, c0], cell_has_a_mapping_model=bool(has[k, c]),
             observed_calm_level_m=o0, observed_low_water_m=float(oc.quantile(0.05)), bed_above_the_calm_level_m=bed[k, c] - o0, observed_rise_m=float(ow.max() - o0), observed_peak_m=float(ow.max()), observed_peak_time=str(ow.idxmax()))
    ser = {"observed": ow.to_numpy()}
    for n in names:
        dp = z[f"depth | {n}"][:, k, c].astype(float); dp = np.where(dp > wet, dp, 0.0); lev = bed[k, c] + dp; lw = lev[keep]; l0 = float(np.median(lev[calm_k])); ser[n] = lw
        r[f"wet_in_the_calm_days | {n}"] = bool(np.median(dp[calm_k]) > 0); r[f"rise_m | {n}"] = float(lw.max() - l0); r[f"peak_error_of_the_rise_m | {n}"] = float((lw.max() - l0) - (ow.max() - o0)); r[f"rmse_of_the_rise_m | {n}"] = float(np.sqrt((((lw - l0) - (ow.to_numpy() - o0))[m] ** 2).mean()))
        r[f"rmse_of_the_level_m | {n}"] = float(np.sqrt(((lw - ow.to_numpy())[m] ** 2).mean())); r[f"peak_level_error_m | {n}"] = float(lw.max() - ow.max()); r[f"peak_hours_late | {n}"] = float((tw[int(lw.argmax())] - ow.idxmax()) / pd.Timedelta(hours=1)) if lw.max() - l0 > 0.05 else np.nan
    rows.append(r); SER[s] = ser
G = pd.DataFrame(rows); G.round(3).to_csv(a.out + "_gauges.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40)
print(f"{len(G)} gauges with a record in the calm days and the storm, inside the grid; cell = lowest bed within {a.radius_m:g} m; on a cell with a mapping model: {int(G.cell_has_a_mapping_model.sum())}")
print(f"bed of the cell minus the observed level of the calm days: median {G.bed_above_the_calm_level_m.median():+.2f} m, above it at {int((G.bed_above_the_calm_level_m > 0).sum())} of {len(G)} (no channel that deep in the grid), more than 1 m above at {int((G.bed_above_the_calm_level_m > 1).sum())}")
sc = G[G.observed_rise_m >= a.min_rise]; print(f"scored: {len(sc)} gauges that rose {a.min_rise:g} m or more (observed rise median {sc.observed_rise_m.median():.2f} m)"); out = []
GROUPS = ["all", "control point of the mapping model", "other gauge of the water-level model", "gauge of the county alone"]
for grp in GROUPS + ["all, bed of the cell at most 1 m above the calm level", "all, bed more than 1 m above the calm level"]:
    q = sc if grp == "all" else sc[sc.bed_above_the_calm_level_m <= 1] if grp.startswith("all, bed of") else sc[sc.bed_above_the_calm_level_m > 1] if grp.startswith("all, bed more") else sc[sc.group == grp]
    for n in names:
        e, pe, lv = q[f"rmse_of_the_rise_m | {n}"], q[f"peak_error_of_the_rise_m | {n}"], q[f"rmse_of_the_level_m | {n}"]
        out.append(dict(group=grp, series=n, gauges=len(q), observed_rise_median_m=q.observed_rise_m.median(), rise_median_m=q[f"rise_m | {n}"].median(), rmse_of_the_rise_mean_m=e.mean(), rmse_of_the_rise_median_m=e.median(), peak_error_mean_m=pe.mean(), peak_error_median_m=pe.median(), size_of_the_peak_error_mean_m=pe.abs().mean(), size_of_the_peak_error_median_m=pe.abs().median(),
                        share_of_the_rise=float((q[f"rise_m | {n}"] / q.observed_rise_m).median()), peak_within_half_of_the_rise=float((pe.abs() <= 0.5 * q.observed_rise_m).mean()), rmse_of_the_level_mean_m=lv.mean(), rmse_of_the_level_median_m=lv.median(), peak_hours_late_median=q[f"peak_hours_late | {n}"].median()))
Sm = pd.DataFrame(out); Sm.round(3).to_csv(a.out + "_summary.csv", index=False); print(Sm.round(2).to_string(index=False))

LAB = {"numerical model": ("numerical model", "#1f5fa8", "-"), "model_levels": ("mapping model fed with model levels", "#e08a1e", "--"), "observed_levels": ("mapping model fed with observed levels", "#c0392b", "-")}
fig, ax = plt.subplots(1, len(names) + 1, figsize=(5.0 * (len(names) + 1), 5.6)); lim = float(np.ceil(sc.observed_rise_m.max() + 0.3)); MK = {"control point of the mapping model": ("s", 30), "other gauge of the water-level model": ("o", 22), "gauge of the county alone": ("o", 12)}
for x, n in zip(ax, names):
    for grp, (mk, sz) in MK.items():
        q = sc[sc.group == grp]; x.scatter(q.observed_rise_m, q[f"rise_m | {n}"], s=sz, marker=mk, color=LAB[n][1], alpha=0.35 if grp.endswith("alone") else 0.95, edgecolor="none" if grp.endswith("alone") else "#111111", lw=0.5, label=f"{grp} ({len(q)})")
    x.plot([0, lim], [0, lim], color="#111111", lw=0.8); x.set_xlim(0, lim); x.set_ylim(0, lim); x.set_aspect("equal"); x.grid(alpha=0.3); x.set_xlabel("observed rise at the gauge (m)"); x.set_ylabel("rise at the cell of the gauge (m)")
    r = Sm[(Sm.group == "all") & (Sm.series == n)].iloc[0]; x.set_title(f"{LAB[n][0]}\nhighest rise: {100 * r.share_of_the_rise:.0f}% of the observed one (median);\nRMSE of the hourly rise mean / median {r.rmse_of_the_rise_mean_m:.2f} / {r.rmse_of_the_rise_median_m:.2f} m", fontsize=10.5)
    if n == names[0]:
        x.legend(fontsize=8.5, frameon=False, loc="upper left")
x = ax[-1]; n = names[-1]; v = sc[f"peak_error_of_the_rise_m | {n}"]; p = x.scatter(sc.lon, sc.lat, c=v, s=22, cmap="RdBu", vmin=-3, vmax=3, edgecolor="#555555", lw=0.3); x.set_aspect(1 / np.cos(np.deg2rad(29.8))); x.grid(alpha=0.3); x.tick_params(labelsize=8.5)
cb = fig.colorbar(p, ax=x, orientation="horizontal", pad=0.09, fraction=0.045); cb.set_label("highest rise, map minus observed (m)", fontsize=9.5); x.set_title(f"{LAB[n][0]}:\nwhere the highest rise is too low (red) or too high (blue)", fontsize=10.5)
fig.suptitle(f"{a.storm_name}, Galveston100m: rise of the water at {len(sc)} gauges of the county network, numerical model and flood map against the observed rise\n(each series above its own level of the calm days before the storm; the storm is not in the fit of the mapping model)", fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")

ex = [s for s in a.examples if s in SER]
if ex:
    nc = 3; nr = int(np.ceil(len(ex) / nc)); fig, ax = plt.subplots(nr, nc, figsize=(5.4 * nc, 2.9 * nr), squeeze=False)
    for x, s in zip(ax.ravel(), ex):
        r = G[G.site == s].iloc[0]; o0 = r.observed_calm_level_m; x.plot(tw, SER[s]["observed"] - o0, color="black", lw=1.7, label="observed")
        for n in names:
            lev = SER[s][n]; x.plot(tw, lev - (lev.max() - r[f"rise_m | {n}"]), color=LAB[n][1], ls=LAB[n][2], lw=1.4, label=LAB[n][0])
        x.set_title(f"{r['name']} ({s})", fontsize=10.5); x.set_ylabel("rise (m)"); x.grid(alpha=0.3); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    for x in ax.ravel()[len(ex):]:
        x.axis("off")
    h, l = ax[0, 0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=11); fig.suptitle(f"{a.storm_name}, Galveston100m: rise of the water at gauges of the county network, each series above its own level of the calm days", fontsize=12)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95)); fig.savefig(a.out + "_stations.png", dpi=170); plt.close(fig); print("->", a.out + "_stations.png")
