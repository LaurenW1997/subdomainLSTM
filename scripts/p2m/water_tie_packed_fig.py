"""Figures of water_tie_packed.py (the water level of the flood map tied to the gauges; Texas100m, Galveston100m).

  <out>_tide_gauges.png   rows = --stations, columns = the first version (nothing added, not tied), the level added back, and the
                          level added back and tied (the product); the level of the map in the 400 m block of the gauge from the
                          1, 3 and 6 h forecasts at the control points (continuous lines) against the observed level in NAVD88
                          (black); RMSE per lead and mean difference at 6 h in the window shown
  <out>_amounts.png       the fixed amount of every water block and the gauges (tie points and the others)
With nothing added back (Galveston100m) there are two columns: not tied, and tied. --suffix names the first figure (default
tide_gauges). The map of the amounts takes the place of the blocks from the tie file (block_lat, block_lon) when it holds them
(a grid that is not regular in latitude and longitude), otherwise from --grid-box.
Usage : python water_tie_packed_fig.py --dir DIR --grid-box LON0 LON1 LAT0 LAT1 --stations ID ... --landfall "2024-07-08 09:00"
            --storm "..." --domain Texas100m --out PREFIX
"""
import argparse
import textwrap
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--stations", nargs="+", required=True); ap.add_argument("--landfall", required=True); ap.add_argument("--storm", required=True); ap.add_argument("--domain", required=True)
ap.add_argument("--grid-box", type=float, nargs=4, default=None, help="lon and lat of the first and the last cell of the regular grid"); ap.add_argument("--suffix", default="tide_gauges"); ap.add_argument("--out", required=True); a = ap.parse_args(); D = Path(a.dir); INK = "#111111"; LEAD = {1: "#f6cdb8", 3: "#ee9468", 6: "#d6450c"}
for sfx in (f"_{a.suffix}.png", "_amounts.png"):
    assert not Path(a.out + sfx).exists(), f"{a.out + sfx} exists"
z = np.load(D / "gauge_levels.npz"); t = pd.DatetimeIndex(z["times"]); ids = [str(s) for s in z["station_id"]]; names = [str(s) for s in z["series"]]; add = float(z["add"]); lev = z["level"]; obs = z["observed_navd88"]; T = pd.read_csv(D / "tie_gauges.csv", dtype={"station_id": str})
TTL = ["Nothing added, not tied (the first version)", f"{add:.2f} m added back at the tide gauges\namong the control points", f"{add:.2f} m added back and the water level\ntied to the gauges (in the demo now)"]
VER = [0, 1, 2]
if add == 0:
    VER = [0, 2]; TTL = ["Not tied to the gauges (the first version)", "Water level tied to the gauges (in the demo now)"]
NV = len(VER); lf = pd.Timestamp(a.landfall); w = np.asarray((t >= lf - pd.Timedelta(hours=48)) & (t <= lf + pd.Timedelta(hours=48)))

n = len(a.stations); fig, ax = plt.subplots(n, NV, figsize=(13.0 if NV == 3 else 10.4, 2.45 * n + 1.1), sharey="row", sharex=True, squeeze=False, gridspec_kw={"wspace": 0.08, "hspace": 0.30})
for i, sid in enumerate(a.stations):
    k = ids.index(sid); o = obs[w, k]; assert np.isfinite(o).sum() >= 24, f"{sid}: no observed level in the window"; pk = t[w][int(np.nanargmax(o))]; r = T[T.station_id == sid].iloc[0]
    for jj, j in enumerate(VER):
        x = ax[i, jj]; x.axvspan(pk - pd.Timedelta(hours=12), pk + pd.Timedelta(hours=12), color="#000000", alpha=0.05, lw=0); txt = []; m = np.isfinite(o)
        for hh in (1, 3, 6):
            v = lev[j, names.index(f"lead_{hh}h")][w, k]; x.plot(t[w], v, color=LEAD[hh], lw=1.0, zorder=4, label=f"flood map from the {hh} h forecasts"); txt.append(f"{hh} h {np.sqrt(np.nanmean((v[m] - o[m]) ** 2)):.2f}")
        x.plot(t[w], o, color=INK, lw=1.1, zorder=5, label="observed (NAVD88)"); md = float(np.nanmean(lev[j, names.index("lead_6h")][w, k] - o))
        x.text(0.02, 0.96, "RMSE (m)  " + "   ".join(txt) + f"\nmean difference at 6 h  {md:+.2f} m", transform=x.transAxes, va="top", ha="left", fontsize=8.2, color=INK, linespacing=1.3, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
        x.grid(axis="y", color="#e3e3df", lw=0.5); x.set_axisbelow(True); x.tick_params(labelsize=8.5); x.xaxis.set_major_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        for s in ("top", "right"):
            x.spines[s].set_visible(False)
        if i == 0:
            x.set_title(TTL[jj], fontsize=11)
        if jj == 0:
            x.set_ylabel("Water level (m, NAVD88)", fontsize=9)
    lo, hi = ax[i, 0].get_ylim(); ax[i, 0].set_ylim(lo, hi + 0.34 * (hi - lo))
    ax[i, -1].text(1.02, 0.5, "\n".join(textwrap.wrap(r["name"], 28)) + f"\n{'NOAA' if r.source == 'NOAA_COOPS' else 'USGS'} {sid}\n" + ("control point\n" if r.control_point else "not a control point\n") + (f"tie point ({r.difference_m:+.2f} m)" if r.tie_point else "not a tie point"), transform=ax[i, -1].transAxes, va="center", ha="left", fontsize=9, color=INK)
ax[0, 0].legend(loc="lower left", fontsize=7.8, frameon=False, ncol=2, bbox_to_anchor=(0.0, 1.20))
fig.suptitle(f"{a.domain}, {a.storm}: water level of the flood map in the 400 m block of the gauge against the observed level\n(the amounts of the tie come from the Harvey run; window of four days around the landfall)", fontsize=12 if NV == 3 else 11, x=0.455 if NV == 3 else 0.44, y=0.998)
fig.subplots_adjust(left=0.06 if NV == 3 else 0.075, right=0.85 if NV == 3 else 0.79, top=1 - 1.45 / (2.45 * n + 1.1), bottom=0.05); fig.savefig(a.out + f"_{a.suffix}.png", dpi=170); plt.close(fig); print("->", a.out + f"_{a.suffix}.png")

# the amounts
q = np.load(D / "added_to_the_water_blocks.npz"); HB, WB = int(q["rows"]), int(q["cols"]); A = np.full(HB * WB, np.nan, np.float32); A[q["block"]] = q["added_m"]; A = A.reshape(HB, WB); fig, x = plt.subplots(figsize=(9.6, 8.6))
if "block_lat" in q.files:
    im = x.pcolormesh(q["block_lon"], q["block_lat"], np.ma.masked_invalid(A), cmap="RdBu", vmin=-0.75, vmax=0.75, shading="nearest", rasterized=True); x.set_aspect(1 / np.cos(np.deg2rad(float(np.mean(q["block_lat"])))))
else:
    lon0, lon1, lat0, lat1 = a.grid_box; im = x.imshow(A, origin="lower", extent=(lon0, lon1, lat0, lat1), cmap="RdBu", vmin=-0.75, vmax=0.75, interpolation="nearest", aspect=1 / np.cos(np.deg2rad(0.5 * (lat0 + lat1))))
u = T.tie_point.to_numpy(); tide = (T.source == "NOAA_COOPS").to_numpy()
x.scatter(T.lon[u & tide], T.lat[u & tide], s=30, marker="^", facecolor="white", edgecolor="black", lw=0.9, zorder=5, label=f"tie point, tide gauge ({int((u & tide).sum())})"); x.scatter(T.lon[u & ~tide], T.lat[u & ~tide], s=28, marker="s", facecolor="white", edgecolor="black", lw=0.9, zorder=5, label=f"tie point, river or canal gauge ({int((u & ~tide).sum())})")
x.scatter(T.lon[~u], T.lat[~u], s=26, marker="x", color="#444444", lw=1.0, zorder=5, label=f"gauge in the water, difference not steady or no level: not used ({int((~u).sum())})")
x.set_xlabel("longitude"); x.set_ylabel("latitude"); x.legend(loc="upper left", fontsize=9.5, frameon=True); fig.colorbar(im, ax=x, orientation="horizontal", pad=0.07, shrink=0.8, extend="both", label="fixed amount added to the water level of the block (m); blue: the map is raised")
x.set_title(f"{a.domain}: fixed amount per 400 m water block that ties the water level of the flood map to the gauges\n(" + (f"{add:.2f} m added back to the inputs at the tide gauges among the control points" if add else "nothing added back to the inputs") + f"; differences from the Harvey run)\nmedian {np.nanmedian(q['added_m']):+.2f} m, 5th to 95th percentile {np.nanquantile(q['added_m'], 0.05):+.2f} to {np.nanquantile(q['added_m'], 0.95):+.2f} m", fontsize=11)
fig.tight_layout(); fig.savefig(a.out + "_amounts.png", dpi=170); plt.close(fig); print("->", a.out + "_amounts.png")
