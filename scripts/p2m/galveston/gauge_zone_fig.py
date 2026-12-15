"""Galveston100m, trial of the level of the gauge around the gauges where the numerical model is off (gauge_zone_packed.py):
peak depth on land of the numerical model, of the mapping model and with the level of the gauge, around chosen gauges, with the
high-water marks (filled with the depth of the mark above the ground of the grid). Also the table of the error at the marks by
distance to the gauge.
Usage : python gauge_zone_fig.py --dir DIR --marks marks.csv --stations ID ... --radius 3 --storm "..." --out PREFIX
"""
import argparse, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
p = argparse.ArgumentParser(); p.add_argument("--dir", required=True); p.add_argument("--marks", required=True); p.add_argument("--stations", nargs="+", required=True); p.add_argument("--radius", type=float, default=3.0); p.add_argument("--storm", required=True); p.add_argument("--out", required=True); a = p.parse_args()
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11})
z = np.load(a.dir + "/zones.npz", allow_pickle=True); sid = [str(s) for s in z["station_id"]]; G = pd.read_csv(a.dir + "/gauges.csv", dtype={"station_id": str}).set_index("station_id")
M = pd.read_csv(a.marks); M["site"] = M.latitude_dd.round(4).astype(str) + "," + M.longitude_dd.round(4).astype(str); M = M[M.inside_grid].sort_values("elev_m").groupby("site").tail(1)   # the highest mark of a site
Z = pd.DataFrame({k: z[k] for k in ["gauge", "j", "i", "lat", "lon", "ground", "land", "distance_km", "peak_numerical_model", "peak_mapping_model", "peak_level_of_the_gauge"]})
Z["with_gauge"] = np.where(Z.peak_level_of_the_gauge > 0, Z.peak_level_of_the_gauge, Z.peak_mapping_model)
B = [0.1, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0]; cm = ListedColormap(["#dbe9f7", "#b3d0ee", "#7fb0e2", "#4c8dd2", "#2a69b8", "#17488f"]); cm.set_over("#0c2a5c"); cm.set_under("#f4f3ee"); norm = BoundaryNorm(B, cm.N)
cols = [("peak_numerical_model", "numerical model"), ("peak_mapping_model", "mapping model (27 control points)"), ("with_gauge", "mapping model, level of the gauge near the gauge")]
fig, ax = plt.subplots(len(a.stations), 3, figsize=(13.5, 4.1 * len(a.stations)), squeeze=False)
for r, s in enumerate(a.stations):
    q = Z[(Z.gauge == sid.index(s)) & (Z.distance_km <= a.radius)]; j0, i0 = q.j.min(), q.i.min(); ny, nx = q.j.max() - j0 + 1, q.i.max() - i0 + 1; la = np.full((ny, nx), np.nan); lo = la.copy(); la[q.j - j0, q.i - i0] = q.lat; lo[q.j - j0, q.i - i0] = q.lon
    kx = np.cos(np.deg2rad(G.lat[s])); mk = M[np.hypot((M.latitude_dd - G.lat[s]) * 111.2, (M.longitude_dd - G.lon[s]) * 111.2 * kx) <= a.radius].merge(q[["j", "i", "ground", "land"]], on=["j", "i"]); mk = mk[mk.land]; dm = (mk.elev_m - mk.ground).clip(lower=0)
    for c, (k, t) in enumerate(cols):
        v = np.full((ny, nx), np.nan); v[q.j - j0, q.i - i0] = np.where(q.land, q[k], np.nan); w = np.full((ny, nx), np.nan); w[q.j - j0, q.i - i0] = np.where(q.land, np.nan, 1.0); x = ax[r, c]
        ext = [np.nanmin(lo), np.nanmax(lo), np.nanmin(la), np.nanmax(la)]; x.imshow(v, origin="lower", extent=ext, cmap=cm, norm=norm, aspect=1 / kx, interpolation="nearest"); x.imshow(w, origin="lower", extent=ext, cmap=ListedColormap(["#cfcfcf"]), aspect=1 / kx, interpolation="nearest")
        x.scatter(mk.longitude_dd, mk.latitude_dd, c=dm, cmap=cm, norm=norm, s=46, edgecolor="black", linewidth=0.9, zorder=4); x.plot(G.lon[s], G.lat[s], marker="^", ms=10, color="#d6450c", mec="black", zorder=5, ls="none")
        x.set_xticks([]); x.set_yticks([]); x.set_title(("(%s) " % "abcdefghijkl"[r * 3 + c]) + t, loc="left", fontsize=11)
        if c == 0: x.set_ylabel(f"{G.name[s]}\npeak of the gauge {G.level_peak_m[s]:.1f} m NAVD88", fontsize=10)
    mq = mk.merge(q[["j", "i"] + [k for k, _ in cols]], on=["j", "i"])
    for c, (k, _) in enumerate(cols):
        if len(mq): ax[r, c].text(0.02, 0.03, f"{len(mq)} marks, RMSE {np.sqrt(((mq[k] - (mq.elev_m - mq.ground).clip(lower=0)) ** 2).mean()):.2f} m", transform=ax[r, c].transAxes, fontsize=10, bbox=dict(fc="white", ec="none", alpha=0.85))
fig.suptitle(f"{a.storm}: peak depth on land within {a.radius:g} km of three gauges that are not control points of the mapping model\nCircles: high-water marks of USGS, filled with the depth of the mark above the ground of the grid. Triangle: the gauge. Grey: water of the grid.", x=0.01, ha="left", fontsize=12)
fig.subplots_adjust(left=0.05, right=0.99, top=1 - 0.75 / (4.1 * len(a.stations)) - 0.03, bottom=0.09, wspace=0.03, hspace=0.12)
cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cm), ax=ax, orientation="horizontal", fraction=0.025, pad=0.03, extend="max", aspect=50); cb.set_label("peak depth (m)")
fig.savefig(a.out + "_maps.png", dpi=170); print("->", a.out + "_maps.png")
# table: error of the peak depth at the marks on land, by distance to the gauge
Q = Z.sort_values("distance_km").drop_duplicates(["j", "i"]); m = M.merge(Q, on=["j", "i"]); m = m[m.land]; m["mark_depth"] = (m.elev_m - m.ground).clip(lower=0); rows = []
for R in [1, 2, 3, 5]:
    x = m[m.distance_km <= R]; rows.append({"within_km_of_a_gauge": R, "marks_on_land": len(x), "marks_joined_to_the_gauge": int((x.peak_level_of_the_gauge > 0).sum()), "mark_depth_median_m": round(x.mark_depth.median(), 2)} | {f"rmse_m | {t}": round(float(np.sqrt(((x[k] - x.mark_depth) ** 2).mean())), 2) for k, t in cols} | {f"within_0.5_m_percent | {t}": round(float(100 * ((x[k] - x.mark_depth).abs() < 0.5).mean())) for k, t in cols})
pd.DataFrame(rows).to_csv(a.out + "_marks_by_distance.csv", index=False); print(pd.DataFrame(rows).to_string())
