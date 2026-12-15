"""Figures of floodmap_storm_score.py (flood map of the trial product over a storm, from a map of every hourly forecast).

  <out>_peak_maps.png     peak depth on land over the storm: numerical model, map 1 h ahead, map 6 h ahead, map 6 h ahead minus numerical model
  <out>_stations.png      rows: gauges. Left: forecast of the water-level model at the gauge itself. Right: the flood map at the gauge.
                          Observed black; one continuous line per lead (1, 3, 6 h)
  <out>_by_type.png       RMSE by lead and type of station: the map and the forecast of the water-level model at the same gauges
  <out>_land_by_time.png  land deeper than 0.5 m by valid time, map 1 / 3 / 6 h ahead and numerical model, by where the depth comes from
Usage : python floodmap_storm_score_fig.py --dir DIR --stations ID ... --marsh SITE ... --title "Hurricane Francine ..." --out PREFIX [--only-stations]
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.lines import Line2D

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
LEAD = {1: "#f6cdb8", 3: "#ee9468", 6: "#d6450c"}; INK = "#111111"
DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0, 20]
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--stations", nargs="+", required=True); ap.add_argument("--marsh", nargs="*", default=[]); ap.add_argument("--title", required=True); ap.add_argument("--out", required=True); ap.add_argument("--only-stations", action="store_true")
ap.add_argument("--box", nargs=4, type=float, default=[-94.11, -88.39, 28.74, 31.15]); a = ap.parse_args(); D = Path(a.dir)

if not a.only_stations:
    # peak maps
    F = np.load(D / "fields_400m.npz"); lat, lon = F["lat"], F["lon"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; land = F["land_with_a_depth_share"] > 0; cm = ListedColormap(DEPTH); cm.set_under("#f5f4f0"); cm.set_bad("#dfe6ee"); nm = BoundaryNorm(DEPTH_B, cm.N)
    P = pd.read_csv(D / "peak_table.csv").set_index("lead_h"); num, m1, m6 = F["peak_of_the_numerical_model_hours_of_lead_6h"], F["peak_of_the_map_lead_1h"], F["peak_of_the_map_lead_6h"]; msk = lambda x: np.where(land & (x >= 0), x, np.nan)
    fig, ax = plt.subplots(2, 2, figsize=(17, 9.6)); panels = [("Numerical model (hindcast), peak depth", msk(num), None), (f"Flood map 1 h ahead, peak depth (RMSE against the numerical model {P.rmse_of_the_peak_depth_m[1]:.2f} m)", msk(m1), None), (f"Flood map 6 h ahead, peak depth (RMSE {P.rmse_of_the_peak_depth_m[6]:.2f} m)", msk(m6), None), ("Flood map 6 h ahead minus numerical model (m)", msk(m6) - msk(num), "diff")]
    for x, (ttl, v, kind) in zip(ax.ravel(), panels):
        if kind is None:
            im = x.imshow(v, extent=ext, origin="lower", cmap=cm, norm=nm, aspect="auto", interpolation="nearest"); cb = fig.colorbar(im, ax=x, fraction=0.025, pad=0.01, ticks=DEPTH_B[:-1], spacing="uniform"); cb.set_label("depth on land (m), largest of each 400 m block")
        else:
            dm = plt.get_cmap("RdBu").copy(); dm.set_bad("#dfe6ee"); im = x.imshow(v, extent=ext, origin="lower", cmap=dm, vmin=-1.5, vmax=1.5, aspect="auto", interpolation="nearest"); cb = fig.colorbar(im, ax=x, fraction=0.025, pad=0.01, extend="both"); cb.set_label("m (blue: the map is deeper)")
        x.set_xlim(a.box[0], a.box[1]); x.set_ylim(a.box[2], a.box[3]); x.set_aspect(1 / np.cos(np.deg2rad(29.7))); x.set_title(ttl, fontsize=12, loc="left"); x.xaxis.set_major_formatter(lambda q, p: f"{-q:.0f}°W"); x.yaxis.set_major_formatter(lambda q, p: f"{q:.1f}°N"); x.tick_params(labelsize=9)
    fig.suptitle(f"{a.title}: peak depth on land over the storm\nGrey-blue: water or no map. The numerical model is the hindcast of the storm, not an observation.", fontsize=13.5, y=0.985); fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(f"{a.out}_peak_maps.png", dpi=150); plt.close(fig); print("->", f"{a.out}_peak_maps.png")


# stations
z = np.load(D / "series.npz", allow_pickle=True); V = pd.to_datetime(z["valid"]); wid = [str(s) for s in z["water_station_id"]]; wname = [str(s) for s in z["water_name"]]; msite = [str(s) for s in z["marsh_site"]]; G = pd.read_csv(D / "gauges.csv", dtype={"station_id": str})
rows = [("water", s) for s in a.stations] + [("marsh", s) for s in a.marsh]; fig, ax = plt.subplots(len(rows), 2, figsize=(13.5, 2.35 * len(rows)), squeeze=False, sharex=True)
rm = lambda x, y: (f"{100 * np.sqrt(np.nanmean((x - y) ** 2)):.0f}" if (np.isfinite(x) & np.isfinite(y)).sum() >= 12 else "-")
for r, (kind, sid) in enumerate(rows):
    L, R = ax[r]
    if kind == "water" and sid in wid:
        g = wid.index(sid); ob = z["water_observed_navd88"][:, g]; name = wname[g]
        for x, arr, off in ((L, z["water_forecast_at_the_gauge"][:, :, g], 1), (R, z["water_level_of_the_map"][:, :, g], 0)):
            txt = []
            for h in (1, 3, 6):
                y = arr[h - off]; x.plot(V, y, color=LEAD[h], lw=1.1, zorder=4); txt.append(f"{h} h {rm(y, ob)}")
            x.plot(V, ob, color=INK, lw=1.2, zorder=5)
            if np.isfinite(arr).any():
                x.text(0.015, 0.95, "RMSE (cm)  " + "   ".join(txt), transform=x.transAxes, va="top", fontsize=8.5, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
            else:
                x.text(0.5, 0.5, "no forecast of the water-level model here" if x is L else "no water level of the map within 0.5 km of the gauge", transform=x.transAxes, ha="center", va="center", fontsize=10, color="#555555")
        q = G[(G.station_id == sid) & (G.lead_h == 6)]; note = "control point" if len(q) and bool(q.control_point_of_the_mapping_model.iloc[0]) else "not a control point"; L.set_ylabel(f"{name[:30]}\n({sid}; {note})\nwater level (m NAVD88)", fontsize=8.5, linespacing=1.25)
    elif kind == "marsh" and sid in msite:
        g = msite.index(sid); ob = z["marsh_observed"][:, g]; txt = []
        for h in (1, 3, 6):
            y = z["marsh_level_of_the_map"][h, :, g]; R.plot(V, y, color=LEAD[h], lw=1.1, zorder=4); txt.append(f"{h} h {rm(y, ob)}")
        R.plot(V, ob, color=INK, lw=1.2, zorder=5); R.axhline(float(z["marsh_surface"][g]), color="#777777", lw=0.8, ls=":", zorder=3); R.text(0.015, 0.95, "RMSE (cm)  " + "   ".join(txt), transform=R.transAxes, va="top", fontsize=8.5, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
        L.plot(V, ob, color=INK, lw=1.2); L.axhline(float(z["marsh_surface"][g]), color="#777777", lw=0.8, ls=":"); L.text(0.5, 0.9, "marsh gauges are not real-time: no forecast of the water-level model", transform=L.transAxes, ha="center", va="top", fontsize=9.5, color="#555555"); L.set_ylabel(f"marsh gauge {sid}\nwater level (m NAVD88)\n(dotted: marsh surface)", fontsize=8.5, linespacing=1.25)
    else:
        for x in (L, R):
            x.text(0.5, 0.5, f"{sid}: not among the gauges compared", transform=x.transAxes, ha="center", va="center", fontsize=10, color="#555555")
        L.set_ylabel(sid, fontsize=8.5)
    lo = min(L.get_ylim()[0], R.get_ylim()[0]); hi = max(L.get_ylim()[1], R.get_ylim()[1]); hi += 0.18 * (hi - lo)
    for x in (L, R):
        x.set_ylim(lo, hi); x.grid(axis="y", color="#e3e3df", lw=0.5); x.set_axisbelow(True); x.xaxis.set_major_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.tick_params(labelsize=8.5)
ax[0, 0].set_title("Forecast of the water-level model at the gauge itself", fontsize=11.5, loc="left"); ax[0, 1].set_title("Flood map at the gauge (the gauge sees the map, the map does not see the gauge\nunless it is a control point or a marsh gauge)", fontsize=11.5, loc="left")
fig.legend([Line2D([], [], color=INK, lw=1.2)] + [Line2D([], [], color=LEAD[h], lw=1.4) for h in (1, 3, 6)], ["observed"] + [f"issued {h} h earlier" for h in (1, 3, 6)], loc="lower center", ncol=4, frameon=False, fontsize=11)
fig.suptitle(f"{a.title}: water level at gauges, a map from every hourly forecast", fontsize=13.5, y=0.995); fig.tight_layout(rect=(0, 0.03, 1, 0.975)); fig.savefig(f"{a.out}_stations.png", dpi=150); plt.close(fig); print("->", f"{a.out}_stations.png")

if not a.only_stations:
    # by type
    S = pd.read_csv(D / "summary_by_type.csv"); S = S[S.lead_h >= 1]; grp = [g for g in S.group.unique() if g.startswith("type: ") and "not control" not in g] + ["gauges in the water, control points of the mapping model", "gauges in the water, not control points"]; fig, ax = plt.subplots(1, len(grp), figsize=(3.4 * len(grp), 3.9), sharey=True, squeeze=False)
    for x, g in zip(ax[0], grp):
        q = S[S.group == g].sort_values("lead_h"); x.plot(q.lead_h, 100 * q["rmse_m | median of the gauges"], color="#1f5fa8", lw=2, marker="o", ms=4, label="flood map at the gauge")
        if q["gauges_with_a_forecast_of_the_water_level_model"].max() > 0:
            x.plot(q.lead_h, 100 * q["rmse_m | forecast of the water-level model at the gauge, median"], color="#d6450c", lw=2, marker="o", ms=4, label="forecast of the water-level model at the gauge"); x.plot(q.lead_h, 100 * q["rmse_m | map at the same gauges and hours, median"], color="#1f5fa8", lw=1.2, ls="--", label="flood map at the gauges that have such a forecast")
        x.set_title(g.replace("type: ", "").replace("gauges in the water, ", "in the water: ").replace(" of the mapping model", "") + f"\n({int(q.gauges.max())} gauges)", fontsize=10.5); x.set_xlabel("hours ahead"); x.grid(alpha=0.3); x.set_xticks(range(1, 7)); x.set_ylim(bottom=0)
    ax[0, 0].set_ylabel("RMSE (cm), median of the gauges"); h_, l_ = ax[0, 0].get_legend_handles_labels(); fig.legend(h_, l_, loc="lower center", ncol=3, frameon=False, fontsize=10.5)
    fig.suptitle(f"{a.title}: error against observations by type of station", fontsize=13); fig.tight_layout(rect=(0, 0.07, 1, 0.94)); fig.savefig(f"{a.out}_by_type.png", dpi=150); plt.close(fig); print("->", f"{a.out}_by_type.png")

    # land by time
    Ld = pd.read_csv(D / "land_by_time.csv", parse_dates=["valid_time"]); cls = [c for c in Ld.cells_of.unique()]; fig, ax = plt.subplots(1, len(cls), figsize=(4.3 * len(cls), 4.0), squeeze=False)
    for x, c in zip(ax[0], cls):
        q = Ld[Ld.cells_of == c]; n = q[q.lead_h == 1].sort_values("valid_time"); x.plot(n.valid_time, n["numerical_model_deeper_than_0.5m_km2"], color=INK, lw=1.4, label="numerical model")
        for h in (1, 3, 6):
            w = q[q.lead_h == h].sort_values("valid_time"); x.plot(w.valid_time, w["map_deeper_than_0.5m_km2"], color=LEAD[h], lw=1.3, label=f"flood map issued {h} h earlier")
        x.set_title(c.replace(" (mapping model since the change)", "\n(mapping model since the change)") + f"\n{q.km2.mean():,.0f} km$^2$", fontsize=10); x.grid(alpha=0.3); x.xaxis.set_major_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.tick_params(labelsize=8.5); x.set_ylim(bottom=0)
    ax[0, 0].set_ylabel("land deeper than 0.5 m (km$^2$)"); h_, l_ = ax[0, 0].get_legend_handles_labels(); fig.legend(h_, l_, loc="lower center", ncol=4, frameon=False, fontsize=10.5)
    fig.suptitle(f"{a.title}: flooded land by where the depth of the map comes from, against the numerical model (hindcast, not an observation)", fontsize=12.5); fig.tight_layout(rect=(0, 0.07, 1, 0.93)); fig.savefig(f"{a.out}_land_by_time.png", dpi=150); plt.close(fig); print("->", f"{a.out}_land_by_time.png")
