"""Where does the ordinary water line of a river between two gauges come from? Second part of the offline test of
river_between_gauges_test.py (Galveston100m and Texas100m; observations only).

The hidden gauge gets the rise of its two neighbours (each above its own ordinary level, the median of 2023-2026), carried
along the river by distance, on top of an ordinary level of its own that has to come from somewhere:
  straight line           between the ordinary levels of the two neighbours, by river distance (the straight line of the first part)
  river network, shift    the elevation of the river segment of NHDPlus (minelevsmo) at the hidden gauge, plus what the ordinary
                          level of the neighbours lies above the elevation of their own segments (carried by distance)
  river network, shape    the fall between the neighbours shared out as the elevations of the segments fall
  fine terrain, shift     the same with the lowest point of the USGS 3DEP terrain (1 m to 10 m) within 150 m of each gauge
  fine terrain, shape
  the gauge's own level   its true ordinary level (the "less the fixed difference" of the first part): what a perfect line gives
Scored on 2023-2026: the error of the ordinary level and the RMSE of the hourly level.
Inputs : data/p2m_three_domains_v1/river_bed_check_v1/ (the files of the first part and fine_terrain_at_the_gauges_3dep.csv,
         read from the public USGS 3DEP elevation service at the coordinates of the gauges), config/station_flowline_attrs.csv
Outputs: <out>.csv, <out>_at_the_gauges.csv, <out>.png
Usage  : python scripts/p2m/river_low_water_line_test.py --out deliverables/35_floodmap/river_low_water_line_test
"""
import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", default="data/p2m_three_domains_v1/river_bed_check_v1"); ap.add_argument("--out", required=True); a = ap.parse_args(); D = Path(a.dir)
for sfx in (".csv", "_at_the_gauges.csv", ".png"):
    assert not Path(a.out + sfx).exists(), f"{a.out + sfx} exists"
T = pd.read_csv(D / "gauge_between_two_gauges.csv", dtype={"up": str, "mid": str, "down": str}); G = pd.read_csv(D / "river_gauges_with_network.csv", dtype={"station_id": str}).set_index("station_id")
F = pd.read_csv("config/station_flowline_attrs.csv", dtype={"station_id": str}).drop_duplicates("station_id").set_index("station_id"); P = pd.read_csv(D / "fine_terrain_at_the_gauges_3dep.csv", dtype={"station_id": str}).set_index("station_id")
Z = np.load(D / "long_records_river_gauges.npz"); tt = pd.to_datetime(Z["time"]); ids = [str(s) for s in Z["station_id"]]; lev = {s: Z["values"][k].astype(float) + float(G.to_navd88_add_m.get(s, np.nan)) for k, s in enumerate(ids)}
test = np.asarray(tt >= pd.Timestamp("2023-01-01")); nhd = lambda s: float(F.elev_cm.get(s, np.nan)) / 100; fine = lambda s: float(P.dem_lowest_within_150m_m.get(s, np.nan)); rmse = lambda e: float(np.sqrt(np.mean(e ** 2)))
KINDS = ["straight line", "river network, shift", "river network, shape", "fine terrain, shift", "fine terrain, shape", "the gauge's own level"]

# every gauge: its ordinary and low level against the two elevations
rows = []
for s in ids:
    v = lev[s][test]
    if np.isfinite(v).sum() < 2000:
        continue
    rows.append(dict(station_id=s, name=G.name.get(s, "") if "name" in G.columns else "", river=F.gnis_name.get(s, ""), ordinary_level_m=np.nanmedian(v), low_level_m=np.nanpercentile(v, 5), lowest_level_m=np.nanmin(v), river_network_elevation_m=nhd(s), fine_terrain_lowest_within_150m_m=fine(s),
                     fine_terrain_lowest_within_75m_m=float(P.dem_lowest_within_75m_m.get(s, np.nan)), fine_terrain_resolution_m=float(P.dem_resolution_m.get(s, np.nan))))
A = pd.DataFrame(rows); A["river_network_minus_ordinary_m"] = A.river_network_elevation_m - A.ordinary_level_m; A["fine_terrain_minus_ordinary_m"] = A.fine_terrain_lowest_within_150m_m - A.ordinary_level_m; A.round(3).to_csv(a.out + "_at_the_gauges.csv", index=False)
print(f"{len(A)} gauges: elevation minus the ordinary level of the gauge (median of 2023-2026)")
for c, n in (("river_network_minus_ordinary_m", "river network (NHDPlus segment)"), ("fine_terrain_minus_ordinary_m", "fine terrain, lowest within 150 m")):
    d = A[c].dropna(); print(f"  {n:36s} ({len(d)}): median {d.median():+.2f} m, middle half {d.quantile(0.25):+.2f} to {d.quantile(0.75):+.2f} m, 5th to 95th percentile {d.quantile(0.05):+.2f} to {d.quantile(0.95):+.2f} m; within 0.5 m of its median at {100 * ((d - d.median()).abs() <= 0.5).mean():.0f}%, within 1 m at {100 * ((d - d.median()).abs() <= 1).mean():.0f}%")

rows = []
for _, r in T.iterrows():
    if r.km_up < 0.5 or r.km_down < 0.5 or any(s not in lev for s in (r.up, r.mid, r.down)):
        continue
    U, M, Dn = lev[r.up], lev[r.mid], lev[r.down]; ok = np.isfinite(U) & np.isfinite(M) & np.isfinite(Dn) & test; w = r.km_up / (r.km_up + r.km_down)
    if ok.sum() < 2000:
        continue
    bU, bM, bD = np.median(U[ok]), np.median(M[ok]), np.median(Dn[ok]); rise = (1 - w) * (U[ok] - bU) + w * (Dn[ok] - bD); base = {"straight line": (1 - w) * bU + w * bD, "the gauge's own level": bM}
    for nm, e in (("river network", nhd), ("fine terrain", fine)):
        eU, eM, eD = e(r.up), e(r.mid), e(r.down); base[f"{nm}, shift"] = eM + (1 - w) * (bU - eU) + w * (bD - eD)
        base[f"{nm}, shape"] = bU - (bU - bD) * (eU - eM) / (eU - eD) if eU - eD > 0.2 and eD <= eM <= eU else np.nan
    d = dict(river=r.river, station_id=r.mid, name=r.mid_name, km_to_the_upstream_gauge=r.km_up, km_to_the_downstream_gauge=r.km_down, lake_between_km2=np.nanmax([r.lake_up_km2, r.lake_down_km2, 0.0]), ordinary_level_m=bM)
    for k in KINDS:
        d[f"error of the ordinary level | {k}"] = base[k] - bM; d[f"rmse | {k}"] = rmse(base[k] + rise - M[ok]) if np.isfinite(base[k]) else np.nan
    rows.append(d)
R = pd.DataFrame(rows); R.round(3).to_csv(a.out + ".csv", index=False); print(f"\n{len(R)} hidden gauges, 2023-2026; per gauge, mean / median")
for k in KINDS:
    e = R[f"error of the ordinary level | {k}"].abs(); q = R[f"rmse | {k}"]; n = int(q.notna().sum())
    print(f"  {k:24s} ({n:2d} gauges)  size of the error of the ordinary level {e.mean():.2f} / {e.median():.2f} m (within 0.5 m at {100 * (e.dropna() <= 0.5).mean():.0f}%)   RMSE of the hourly level {q.mean():.2f} / {q.median():.2f} m")
both = R.dropna(subset=[f"rmse | {k}" for k in KINDS]); print(f"  on the {len(both)} gauges where every line can be made: " + "; ".join(f"{k} {both[f'rmse | {k}'].mean():.2f} / {both[f'rmse | {k}'].median():.2f}" for k in KINDS))

INK = "#111111"; fig, ax = plt.subplots(1, 2, figsize=(12.8, 5.2), gridspec_kw={"wspace": 0.24})
x = ax[0]; lim = (-2, 95)
for c, col, lab in (("river_network_elevation_m", "#9a9a9a", "elevation of the river segment (NHDPlus)"), ("fine_terrain_lowest_within_150m_m", "#d6450c", "fine terrain (USGS 3DEP), lowest within 150 m")):
    x.scatter(A.ordinary_level_m, A[c] - A.ordinary_level_m, s=18, color=col, edgecolor="white", lw=0.4, label=lab, zorder=3)
x.axhline(0, color=INK, lw=0.8); x.set_xlim(*lim); x.set_ylim(-10, 10); x.set_xlabel("Ordinary level of the gauge (median of 2023-2026, m NAVD88)", fontsize=9.5); x.set_ylabel("Elevation at the gauge minus its ordinary level (m)", fontsize=9.5)
x.legend(fontsize=8.8, frameon=False, loc="upper left"); x.set_title(f"(a) {len(A)} river gauges: is the ordinary water line in the elevation data?", fontsize=10.5, loc="left")
x = ax[1]; COL = {"straight line": "#9a9a9a", "river network, shift": "#c9b458", "river network, shape": "#8a7a2a", "fine terrain, shift": "#ee9468", "fine terrain, shape": "#d6450c", "the gauge's own level": "#2a6fb0"}
data = [R[f"rmse | {k}"].dropna().to_numpy() for k in KINDS]; bp = x.boxplot(data, vert=False, widths=0.55, patch_artist=True, showfliers=False, medianprops=dict(color=INK, lw=1.2), whis=(5, 95))
for b, k in zip(bp["boxes"], KINDS):
    b.set_facecolor(COL[k]); b.set_alpha(0.75); b.set_edgecolor(INK); b.set_linewidth(0.6)
for i, (k, d) in enumerate(zip(KINDS, data), start=1):
    x.scatter(d, np.full(len(d), i) + np.linspace(-0.18, 0.18, len(d)), s=7, color=INK, alpha=0.45, zorder=3); x.text(190, i, f"{np.mean(d):.2f} / {np.median(d):.2f} m  ({len(d)})", va="center", ha="right", fontsize=8.6, color=INK)
x.set_yticks(range(1, len(KINDS) + 1)); x.set_yticklabels(KINDS, fontsize=9); x.set_xscale("log"); x.set_xlim(0.03, 200); x.set_xticks([0.1, 0.3, 1, 3, 10]); x.set_xticklabels(["0.1", "0.3", "1", "3", "10"]); x.invert_yaxis()
x.set_xlabel("RMSE of the hourly level of the hidden gauge, 2023-2026 (m, log scale); right: mean / median (gauges)", fontsize=9.2); x.set_title("(b) the hidden gauge, by where its ordinary level comes from", fontsize=10.5, loc="left"); x.grid(axis="x", color="#e3e3df", lw=0.5); x.set_axisbelow(True)
for z in ax:
    z.tick_params(labelsize=8.8)
    for s in ("top", "right"):
        z.spines[s].set_visible(False)
ax[0].grid(color="#e3e3df", lw=0.5); ax[0].set_axisbelow(True)
fig.suptitle("Galveston100m and Texas100m: the ordinary water line of the rivers from elevation data, tested at the gauges", fontsize=12, y=0.985); fig.subplots_adjust(left=0.065, right=0.985, top=0.88, bottom=0.11); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")
