"""Figures of level_added_back_trial.py (Texas100m, a fixed level added back to the inputs of the mapping model; offline trial).

  <out>_tide_gauges.png   rows = --stations (tide gauges with a NAVD88 datum), columns = the three variants; the level of the map at
                          the cell of the gauge from the 1, 3 and 6 h forecasts at the control points (continuous lines) against the
                          observed level in NAVD88 (black); RMSE per lead and mean difference at 6 h in the window shown
  <out>_peak_maps.png     peak depth on land in the storm with nothing added, and the change of it in the two variants
  <out>_by_gauge.csv      per tide gauge: mean difference and RMSE of the hourly level, per variant (map fed with observed levels)
Usage : python level_added_back_trial_fig.py --dir DIR --stations ID ... --landfall "2024-07-08 09:00" --storm "..." --out PREFIX
"""
import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--stations", nargs="+", required=True); ap.add_argument("--landfall", required=True); ap.add_argument("--storm", required=True)
ap.add_argument("--out", required=True); a = ap.parse_args(); D = Path(a.dir); INK = "#111111"; LEAD = {1: "#f6cdb8", 3: "#ee9468", 6: "#d6450c"}
for sfx in ("_tide_gauges.png", "_peak_maps.png", "_by_gauge.csv"):
    assert not Path(a.out + sfx).exists(), f"{a.out + sfx} exists"
z = np.load(D / "gauge_levels.npz"); t = pd.DatetimeIndex(z["times"]); ids = [str(s) for s in z["station_id"]]; names = [str(s) for s in z["series"]]; var = [str(s) for s in z["variants"]]; add = float(z["add"]); lev = z["level"]; obs = z["observed_navd88"]; isc = z["control_point"]
assert var == ["as it is", "every control point", "tide gauges only"]
TTL = ["Nothing added (the first version)", f"{add:.2f} m added at every control point", f"{add:.2f} m added at the tide gauges\namong the control points"]
lf = pd.Timestamp(a.landfall); w = np.asarray((t >= lf - pd.Timedelta(hours=48)) & (t <= lf + pd.Timedelta(hours=48)))

# 1. tide gauges
n = len(a.stations); fig, ax = plt.subplots(n, 3, figsize=(13.0, 2.45 * n + 0.9), sharey="row", sharex=True, squeeze=False, gridspec_kw={"wspace": 0.08, "hspace": 0.30})
for i, sid in enumerate(a.stations):
    k = ids.index(sid); o = obs[w, k]; assert np.isfinite(o).sum() >= 24, f"{sid}: no observed level in NAVD88 in the window"; pk = t[w][int(np.nanargmax(o))]
    for j in range(3):
        x = ax[i, j]; x.axvspan(pk - pd.Timedelta(hours=12), pk + pd.Timedelta(hours=12), color="#000000", alpha=0.05, lw=0); txt = []
        for h in (1, 3, 6):
            v = lev[j, names.index(f"lead_{h}h")][w, k]; x.plot(t[w], v, color=LEAD[h], lw=1.0, zorder=4, label=f"flood map from the {h} h forecasts"); m = np.isfinite(o); txt.append(f"{h} h {np.sqrt(np.mean((v[m] - o[m]) ** 2)):.2f}")
        x.plot(t[w], o, color=INK, lw=1.1, zorder=5, label="observed (NAVD88)"); md = float(np.nanmean(lev[j, names.index("lead_6h")][w, k] - o))
        x.text(0.02, 0.96, "RMSE (m)  " + "   ".join(txt) + f"\nmean difference at 6 h  {md:+.2f} m", transform=x.transAxes, va="top", ha="left", fontsize=8.2, color=INK, linespacing=1.3, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
        x.grid(axis="y", color="#e3e3df", lw=0.5); x.set_axisbelow(True); x.tick_params(labelsize=8.5); x.xaxis.set_major_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        for s in ("top", "right"):
            x.spines[s].set_visible(False)
        if i == 0:
            x.set_title(TTL[j], fontsize=11)
        if j == 0:
            x.set_ylabel("Water level (m, NAVD88)", fontsize=9)
    lo, hi = ax[i, 0].get_ylim(); ax[i, 0].set_ylim(lo, hi + 0.34 * (hi - lo))
    ax[i, 2].text(1.02, 0.5, f"{z['name'][k]}\nNOAA {sid}\n" + ("control point" if isc[k] else "not a control point"), transform=ax[i, 2].transAxes, va="center", ha="left", fontsize=9, color=INK)
ax[0, 0].legend(loc="lower left", fontsize=7.8, frameon=False, ncol=2, bbox_to_anchor=(0.0, 1.16))
fig.suptitle(f"Texas100m, {a.storm}: water level of the flood map at the cell of the tide gauge against the observed level,\nwith and without {add:.2f} m added back to the inputs of the mapping model (window of four days around the landfall)", fontsize=12, x=0.455, y=0.998)
fig.subplots_adjust(left=0.06, right=0.85, top=1 - 1.25 / (2.45 * n + 0.9), bottom=0.05); fig.savefig(a.out + "_tide_gauges.png", dpi=170); plt.close(fig); print("->", a.out + "_tide_gauges.png")

# per gauge
T = pd.read_csv(D / "tide_gauges_beryl.csv", dtype={"station_id": str}); T = T[T.series == "observed"]
P = T.pivot_table(index=["control_point", "station_id", "name", "offset_in_harvey_m"], columns="variant", values=["mean_difference_m", "rmse_m"]); P.columns = [f"{c[0]} | {c[1]}" for c in P.columns]; P.reset_index().round(3).to_csv(a.out + "_by_gauge.csv", index=False)

# 2. peak maps
q = np.load(D / "peaks_400m.npz"); pk = q["peak"].astype(np.float32); lat, lon = q["lat"], q["lon"]; Lr = pd.read_csv(D / "land.csv"); Lr = Lr[Lr.case.str.startswith("Beryl")].set_index("variant")
bounds = [0.1, 0.3, 0.5, 1, 1.5, 2, 3, 5]; cm = ListedColormap(["#d6e6f5", "#a9cbe8", "#74a9d8", "#4a86c5", "#2f62a8", "#1d4287", "#12265e"]); cm.set_under("#f2f2ee"); cm.set_bad("white")
fig, ax = plt.subplots(1, 3, figsize=(19, 7.6), squeeze=False)


def area(v):
    r = Lr.loc[v]; return f"land with a peak above 0.3 / 0.5 / 1.0 m: {r['peak_above_0.3m_km2']:,.0f} / {r['peak_above_0.5m_km2']:,.0f} / {r['peak_above_1.0m_km2']:,.0f} km$^2$\nbefore the storm (first 48 h), land above 0.3 m: {r['first_48h_mean_above_0.3m_km2']:,.0f} km$^2$"


im = ax[0, 0].pcolormesh(lon, lat, np.ma.masked_invalid(pk[0]), cmap=cm, norm=BoundaryNorm(bounds, cm.N), shading="auto", rasterized=True); ax[0, 0].set_title("Peak depth on land, nothing added (the first version)\n" + area("as it is"), fontsize=11)
fig.colorbar(im, ax=ax[0, 0], orientation="horizontal", pad=0.07, shrink=0.8, extend="both", label="peak depth (m)")
for j, (v, ttl) in enumerate((("every control point", f"Change of the peak depth: {add:.2f} m added at every control point"), ("tide gauges only", f"Change of the peak depth: {add:.2f} m added at the tide gauges among the control points")), start=1):
    im = ax[0, j].pcolormesh(lon, lat, np.ma.masked_invalid(pk[j] - pk[0]), cmap="RdBu", vmin=-0.5, vmax=0.5, shading="auto", rasterized=True); ax[0, j].set_title(ttl + "\n" + area(v), fontsize=11)
    fig.colorbar(im, ax=ax[0, j], orientation="horizontal", pad=0.07, shrink=0.8, extend="both", label="change of the peak depth (m); blue: deeper")
ct = q["control_tide"]
for x in ax[0]:
    x.scatter(q["control_lon"][ct], q["control_lat"][ct], s=26, marker="^", facecolor="white", edgecolor="black", lw=0.9, label="control point, tide gauge", zorder=5); x.scatter(q["control_lon"][~ct], q["control_lat"][~ct], s=24, marker="s", facecolor="white", edgecolor="black", lw=0.9, label="control point, river gauge", zorder=5)
    x.set_xlim(lon.min(), lon.max()); x.set_ylim(lat.min(), lat.max()); x.set_aspect(1 / np.cos(np.deg2rad(float(lat.mean())))); x.set_xlabel("longitude"); x.set_ylabel("latitude")
ax[0, 0].legend(loc="upper left", fontsize=9.5, frameon=True)
fig.suptitle(f"Texas100m, {a.storm}: peak depth on land of the flood map fed with observed levels (blocks of 400 m, the largest of the cells), with and without {add:.2f} m added back to the inputs", fontsize=12.5)
fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(a.out + "_peak_maps.png", dpi=170); plt.close(fig); print("->", a.out + "_peak_maps.png")
