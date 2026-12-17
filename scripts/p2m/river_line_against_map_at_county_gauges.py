"""The same gauges, two ways to their level in a storm (Galveston100m, county network): the flood map (mapping model fed with
observed levels) and the numerical model at the cell of the gauge, against the river line worked out from the gauge above and
the gauge below with the gauge itself hidden (river_line_storm_check.py). Observations only on the river side; nothing fitted.

Scored on the full hours of the storm window of river_line_storm_check.py, at the hidden gauges it scored (rise of --min-rise m
or more), one row per site (a site hidden between several pairs of neighbours takes the mean of its cases):
  rise    each series above its own level of the calm days (needs no datum): RMSE and error of the highest rise
  level   the level itself against the observed one (map: bed of the cell + depth; river line: ordinary level read from the line)
Input : --hidden <prefix> of river_line_storm_check.py (_hidden_gauges.csv, _series.npz), --points points.npz of
        depth_at_points_packed.py, --map-gauges <prefix>_gauges.csv of map_against_county_gauges.py (the cell of each gauge)
Output: <out>.csv (per site), <out>_summary.csv, <out>.png
Usage : python scripts/p2m/river_line_against_map_at_county_gauges.py --hidden PREFIX --points FILE --map-gauges FILE --calm 2021-09-07 2021-09-12
            --storm-name "Hurricane Nicholas (2021)" --out PREFIX
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--hidden", required=True); ap.add_argument("--points", required=True); ap.add_argument("--map-gauges", required=True); ap.add_argument("--prefix", default="H"); ap.add_argument("--calm", nargs=2, required=True); ap.add_argument("--radius-m", type=float, default=200.0)
ap.add_argument("--min-rise", type=float, default=0.3); ap.add_argument("--storm-name", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
for f in (a.out + ".csv", a.out + ".png"):
    assert not Path(f).exists(), f"{f} exists"
Hd = pd.read_csv(a.hidden + "_hidden_gauges.csv", dtype={"station_id": str, "up": str, "down": str}); Hd = Hd[(Hd.observed_rise_m >= a.min_rise) & ~Hd.in_doubt]; zs = np.load(a.hidden + "_series.npz", allow_pickle=True); ts = pd.DatetimeIndex(pd.to_datetime(zs["times"]))
z = np.load(a.points, allow_pickle=True); ids = [str(s) for s in z["id"]]; tm = pd.DatetimeIndex(pd.to_datetime(z["times"])); wet = float(z["wet"]); kx = np.cos(np.deg2rad(29.8)); cell_km = np.hypot((z["cell_lat"] - z["lat"][:, None]) * 111.2, (z["cell_lon"] - z["lon"][:, None]) * 111.2 * kx); bed = z["bed"].astype(float)
calm_k = np.where((tm >= pd.Timestamp(a.calm[0])) & (tm < pd.Timestamp(a.calm[1]) + pd.Timedelta(days=1)))[0]; pos = pd.Series(np.arange(len(tm)), tm).reindex(ts); okt = pos.notna().to_numpy(); kk = pos[okt].astype(int).to_numpy()
MG = pd.read_csv(a.map_gauges, dtype={"site": str}).set_index("site"); MAPS = {"numerical model": "numerical model", "flood map fed with observed levels": "observed_levels"}; rows = []
for _, r in Hd.iterrows():
    s = r.station_id[len(a.prefix):]
    if s not in ids or s not in MG.index:
        continue
    k = ids.index(s); c = int(np.where(cell_km[k] <= a.radius_m / 1000 + 1e-9, bed[k], np.inf).argmin()); v = zs[f"{r.up}>{r.station_id}>{r.down}"][okt]; ob = v[:, 0]; m = np.isfinite(ob) & np.isfinite(v[:, 1]); o0 = r.ordinary_m
    row = dict(site=s, name=r["name"], stream=r.stream, same_stream=bool(r.same_stream), group=MG.group[s], bed_above_the_calm_level_m=MG.bed_above_the_calm_level_m[s], observed_rise_m=float(np.nanmax(ob) - o0))
    est = {"river line from the gauge above and the gauge below": (v[:, 1], r.ordinary_from_the_line_m)}
    for lab, n in MAPS.items():
        dp = z[f"depth | {n}"][:, k, c].astype(float); dp = np.where(dp > wet, dp, 0.0); lev = bed[k, c] + dp; est[lab] = (lev[kk], float(np.median(lev[calm_k])))
    for lab, (e, e0) in est.items():
        row[f"rmse_of_the_rise_m | {lab}"] = float(np.sqrt((((e - e0) - (ob - o0))[m] ** 2).mean())); row[f"peak_error_of_the_rise_m | {lab}"] = float((e[m].max() - e0) - (ob[m].max() - o0)); row[f"rmse_of_the_level_m | {lab}"] = float(np.sqrt(((e - ob)[m] ** 2).mean())); row[f"rise_m | {lab}"] = float(e[m].max() - e0)
    rows.append(row)
T = pd.DataFrame(rows); num = [c for c in T.columns if " | " in c or c == "observed_rise_m"]; S = T.groupby("site", as_index=False).agg({**{c: "first" for c in ("name", "stream", "group", "bed_above_the_calm_level_m")}, "same_stream": "max", **{c: "mean" for c in num}})
S.round(3).to_csv(a.out + ".csv", index=False); LABS = list(est); out = []; pd.set_option("display.width", 250)
for grp, q in (("all sites", S), ("the three gauges on one stream", S[S.same_stream]), ("across a confluence only", S[~S.same_stream]), ("not a control point of the mapping model", S[S.group != "control point of the mapping model"])):
    for lab in LABS:
        e, pe, lv = q[f"rmse_of_the_rise_m | {lab}"], q[f"peak_error_of_the_rise_m | {lab}"], q[f"rmse_of_the_level_m | {lab}"]
        out.append(dict(sites=grp, series=lab, n=len(q), observed_rise_median_m=q.observed_rise_m.median(), share_of_the_rise_median=float((q[f"rise_m | {lab}"] / q.observed_rise_m).median()), rmse_of_the_rise_mean_m=e.mean(), rmse_of_the_rise_median_m=e.median(), peak_error_mean_m=pe.mean(), size_of_the_peak_error_mean_m=pe.abs().mean(), size_of_the_peak_error_median_m=pe.abs().median(), rmse_of_the_level_mean_m=lv.mean(), rmse_of_the_level_median_m=lv.median()))
Sm = pd.DataFrame(out); Sm.round(3).to_csv(a.out + "_summary.csv", index=False); print(Sm.round(2).to_string(index=False))

COL = {LABS[0]: "#d6450c", LABS[1]: "#1f5fa8", LABS[2]: "#c0392b"}; order = [LABS[1], LABS[2], LABS[0]]; fig, ax = plt.subplots(1, 3, figsize=(15.5, 6.5)); lim = float(np.ceil(S.observed_rise_m.max() + 0.3))
for x, lab in zip(ax, order):
    q1, q2 = S[S.same_stream], S[~S.same_stream]; x.scatter(q2.observed_rise_m, q2[f"rise_m | {lab}"], s=24, facecolor="white", edgecolor=COL[lab], lw=1.0, label=f"river side: neighbours across a confluence ({len(q2)})"); x.scatter(q1.observed_rise_m, q1[f"rise_m | {lab}"], s=28, color=COL[lab], edgecolor="white", lw=0.4, label=f"river side: the three gauges on one stream ({len(q1)})")
    x.plot([0, lim], [0, lim], color="#111111", lw=0.8); x.set_xlim(0, lim); x.set_ylim(0, lim); x.set_aspect("equal"); x.grid(alpha=0.3); x.set_xlabel("observed highest rise at the gauge (m)"); x.set_ylabel("highest rise (m)"); r = Sm[(Sm.sites == "all sites") & (Sm.series == lab)].iloc[0]
    x.set_title(f"{lab}\n{100 * r.share_of_the_rise_median:.0f}% of the observed rise (median); size of the error mean / median {r.size_of_the_peak_error_mean_m:.2f} / {r.size_of_the_peak_error_median_m:.2f} m;\nRMSE of the hourly rise {r.rmse_of_the_rise_mean_m:.2f} / {r.rmse_of_the_rise_median_m:.2f} m, of the level {r.rmse_of_the_level_mean_m:.2f} / {r.rmse_of_the_level_median_m:.2f} m", fontsize=10)
    if lab == order[-1]:
        x.legend(fontsize=8.5, frameon=False, loc="upper left")
fig.suptitle(f"{a.storm_name}, Galveston100m: the same {len(S)} gauges of the county network, from the numerical model, from the flood map, and from the gauge above and the gauge below\n(the gauge itself is not used on the river side; rise = each series above its own level of the calm days before the storm)", fontsize=12)
fig.tight_layout(rect=(0, 0.02, 1, 0.9)); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")
