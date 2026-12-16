"""Figures and tables of forecast_map_packed.py (the map driven by forecasts of the water-level model).

  <out>_gauges_by_lead.png / .csv   gauges that are not control points, by station type: median RMSE of the hourly level against
                                    the lead of the forecasts; the map at the cell of the gauge, and the forecast of the
                                    water-level model at the gauge itself
  <out>_stations.png                rows = --stations; left the forecast at the gauge itself, right the map at the cell of the
                                    gauge; observation in black, continuous lines of the 1, 3 and 6 h forecasts
  <out>_peak_maps.png               peak depth on land: map of observed levels, map of the 6 h forecasts, difference
Usage : python forecast_map_fig.py --dir DIR --gauges controls_used.csv --groups config/station_groups.csv --blocks fields.npz
            --stations ID ... --storm "..." --model-note "..." --out PREFIX [--domain Texas100m]
"""
import argparse, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.dates as mdates
from matplotlib.colors import BoundaryNorm, ListedColormap
plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--gauges", required=True); ap.add_argument("--groups", required=True); ap.add_argument("--blocks", required=True)
ap.add_argument("--stations", nargs="+", required=True); ap.add_argument("--storm", required=True); ap.add_argument("--model-note", required=True); ap.add_argument("--domain", default="Galveston100m", help="domain of the gauges in --groups"); ap.add_argument("--out", required=True); a = ap.parse_args()
LEAD = {1: "#f6cdb8", 3: "#ee9468", 6: "#d6450c"}; TYPES = ["tide gauge", "estuary / tidal channel", "river / canal", "urban creek (Houston)"]
G = pd.read_csv(f"{a.dir}/gauges.csv", dtype={"station_id": str}); U = pd.read_csv(a.gauges, dtype={"station_id": str}); name = dict(zip(U.station_id, U.name))
S = pd.read_csv(a.groups, dtype={"station_id": str}); S = S[S.domains.str.contains(a.domain)]; typ = dict(zip(S.station_id, S.type)); G["type"] = G.station_id.map(typ); assert G.type.notna().all()
G["lead_h"] = [0 if s == "observed" else int(s.split("_")[1][:-1]) for s in G.series]; C = G[(~G.control_point) & G.cell_has_a_mapping_model]

# 1. by lead and station type
rows = []
for tname, D in [("all gauges that are not control points", C)] + [(t, C[C.type == t]) for t in TYPES if (C.type == t).any()]:
    for h, E in D.groupby("lead_h"):
        rows.append({"station type": tname, "gauges": E.station_id.nunique(), "lead_h": h, "map at the cell of the gauge, median RMSE (m)": E["rmse_m | map"].median(),
                     "forecast at the gauge itself, median RMSE (m)": E["rmse_m | forecast at the gauge"].median() if h else np.nan,
                     "map against the map of observed levels, median RMSE (m)": E["rmse_m | map against the map of observed levels"].median() if h else np.nan,
                     "map, median of peak minus observed peak (m)": E["peak_minus_observed_m | map"].median(), "forecast at the gauge, median of peak minus observed peak (m)": E["peak_minus_observed_m | forecast at the gauge"].median() if h else np.nan})
B = pd.DataFrame(rows); B.to_csv(a.out + "_gauges_by_lead.csv", index=False); pd.set_option("display.width", 250); print(B.round(2).to_string())
tn = list(dict.fromkeys(B["station type"])); fig, ax = plt.subplots(1, len(tn), figsize=(4.3 * len(tn), 4.4), sharey=True, squeeze=False)
for x, t in zip(ax[0], tn):
    D = B[B["station type"] == t].sort_values("lead_h"); f = D[D.lead_h > 0]
    x.plot(D.lead_h, D["map at the cell of the gauge, median RMSE (m)"], color="#d6450c", lw=2, marker="o", ms=5, label="flood map at the cell of the gauge")
    x.plot(f.lead_h, f["forecast at the gauge itself, median RMSE (m)"], color="#2a78d6", lw=2, marker="o", ms=5, label="water-level forecast at the gauge itself (not used by the map)")
    x.set_title(f"{t}\n{int(D.gauges.iloc[0])} gauges", fontsize=11.5); x.set_xlabel("lead of the forecasts at the control points (h)\n0 = observed levels at the control points"); x.grid(alpha=0.3); x.set_xticks(range(7)); x.set_ylim(bottom=0)
ax[0, 0].set_ylabel("median RMSE of the hourly water level (m)"); h_, l_ = ax[0, 0].get_legend_handles_labels(); fig.legend(h_, l_, loc="lower center", ncol=2, frameon=False, fontsize=11)
fig.suptitle(f"{a.storm}: flood map driven by the forecasts of the water-level model, checked at gauges that are not control points\n{a.model_note}", fontsize=12.5)
fig.tight_layout(rect=(0, 0.07, 1, 0.93)); fig.savefig(a.out + "_gauges_by_lead.png", dpi=170); plt.close(fig); print("->", a.out + "_gauges_by_lead.png")

# 2. stations
z = np.load(f"{a.dir}/gauge_series.npz", allow_pickle=True); t = pd.to_datetime(z["times"]); ids = [str(s) for s in z["station_id"]]; ser = [str(s) for s in z["series"]]; lev = z["level_of_the_map"]; fc = z["forecast_at_the_gauge"]
fig, ax = plt.subplots(len(a.stations), 2, figsize=(13, 2.5 * len(a.stations)), squeeze=False, sharex=True)
for r, s in enumerate(a.stations):
    k = ids.index(s); cp = bool(z["control_point"][k]); o = z["observed"][:, k]; lo, hi = np.nanmin(o), np.nanmax(o)
    for q in (0, 1):
        x = ax[r, q]
        if q == 1:
            x.plot(t, lev[0, :, k], color="#7a7a7a", lw=1.2, ls="--", label="flood map fed with observed levels at the control points")
        for h, col in LEAD.items():
            y = fc[h - 1, :, k] if q == 0 else lev[ser.index(f"lead_{h}h"), :, k]; x.plot(t, y, color=col, lw=1.6, label=f"{h} h forecast"); lo, hi = min(lo, np.nanmin(y)), max(hi, np.nanmax(y))
        x.plot(t, o, color="black", lw=1.6, label="observation"); x.grid(alpha=0.3); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.xaxis.set_major_locator(mdates.DayLocator(interval=2))
        x.set_title(f"{name[s]} ({s}), {'control point' if cp else 'not a control point'}", fontsize=10.5)
        if q == 0:
            x.set_ylabel("water level (m)")
    for q in (0, 1):
        ax[r, q].set_ylim(lo - 0.08 * (hi - lo), hi + 0.08 * (hi - lo))
fig.text(0.27, 0.955, "Water-level forecast at the gauge itself", ha="center", fontsize=13); fig.text(0.76, 0.955, "Flood map at the cell of the gauge", ha="center", fontsize=13)
hs, ls_ = ax[0, 1].get_legend_handles_labels(); order = [ls_.index(n) for n in ["observation", "1 h forecast", "3 h forecast", "6 h forecast", "flood map fed with observed levels at the control points"]]
fig.legend([hs[i] for i in order], [ls_[i] for i in order], loc="lower center", ncol=5, frameon=False, fontsize=11)
fig.suptitle(f"{a.storm}: water level at gauges, five days either side of the landfall (level = observation + offset of the gauge)", fontsize=12.5)
fig.tight_layout(rect=(0, 0.035, 1, 0.95)); fig.savefig(a.out + "_stations.png", dpi=170); plt.close(fig); print("->", a.out + "_stations.png")

# 3. maps: peak depth on land, in blocks of 4 x 4 cells (mean over the land cells of the block; a cell without a model counts as dry)
P = np.load(f"{a.dir}/peaks.npz"); names = [str(s) for s in P["series"]]; land = P["land"]; b = np.load(a.blocks); la, lo_ = b["lat2d"], b["lon2d"]; NB, MB = la.shape


def blocks(v: np.ndarray) -> np.ndarray:
    v = np.where(land, np.nan_to_num(v.astype(np.float32)), np.nan)[:NB * 4, :MB * 4].reshape(NB, 4, MB, 4)
    with np.errstate(all="ignore"):
        return np.nanmean(v, axis=(1, 3))


d0, d6 = blocks(P["peak"][0]), blocks(P["peak"][names.index("lead_6h")]); bounds = [0.1, 0.3, 0.5, 1, 1.5, 2, 3, 5]; cm = ListedColormap(["#d6e6f5", "#a9cbe8", "#74a9d8", "#4a86c5", "#2f62a8", "#1d4287", "#12265e"]); cm.set_under("#f2f2ee"); cm.set_bad("white")
fig, ax = plt.subplots(1, 3, figsize=(19, 7.2), squeeze=False)
for x, v, ttl in ((ax[0, 0], d0, "fed with observed levels at the control points"), (ax[0, 1], d6, "fed with the 6 h forecasts at the control points")):
    im = x.pcolormesh(lo_, la, np.ma.masked_invalid(v), cmap=cm, norm=BoundaryNorm(bounds, cm.N), shading="auto", rasterized=True); x.set_title(f"Peak depth on land, flood map {ttl}", fontsize=11.5); fig.colorbar(im, ax=x, orientation="horizontal", pad=0.07, shrink=0.8, extend="both", label="peak depth (m)")
im = ax[0, 2].pcolormesh(lo_, la, np.ma.masked_invalid(d6 - d0), cmap="RdBu", vmin=-1, vmax=1, shading="auto", rasterized=True); ax[0, 2].set_title("Difference: 6 h forecasts minus observed levels", fontsize=11.5)
fig.colorbar(im, ax=ax[0, 2], orientation="horizontal", pad=0.07, shrink=0.8, extend="both", label="difference of the peak depth (m)")
cpt = U[U.station_id.isin(G.station_id[G.control_point])]; oth = U[U.station_id.isin(G.station_id[~G.control_point])]
for x in ax[0]:
    x.scatter(cpt.lon, cpt.lat, s=22, marker="^", facecolor="white", edgecolor="black", lw=0.8, label="control point", zorder=5); x.scatter(oth.lon, oth.lat, s=14, marker="o", facecolor="none", edgecolor="#444444", lw=0.7, label="gauge that is not a control point", zorder=5)
    x.set_xlim(np.nanmin(lo_), np.nanmax(lo_)); x.set_ylim(np.nanmin(la), np.nanmax(la)); x.set_aspect(1 / np.cos(np.deg2rad(float(np.nanmean(la))))); x.set_xlabel("longitude"); x.set_ylabel("latitude")
ax[0, 0].legend(loc="upper left", fontsize=9.5, frameon=True)
fig.suptitle(f"{a.storm}: peak depth of the flood map within five days of the landfall (blocks of 400 m; cells without a mapping model count as dry)\n{a.model_note}", fontsize=12.5)
fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(a.out + "_peak_maps.png", dpi=170); plt.close(fig); print("->", a.out + "_peak_maps.png")
