"""Is the river at a gauge in the grid? The bed of the 100 m grid at every gauge of Galveston100m and Texas100m against the
observed water level (NAVD88) in the weeks of Harvey.

A river channel that is in the grid has a bed below the water that the gauge reads at low flow. Where the lowest bed within
300 m of the gauge lies above the observed low-water level (5th percentile), the grid has no channel there: the water of the
numerical model (and of the flood map trained on it) sits on the ground beside or above the real river.

Inputs (all on the laptop):
  --windows   bed_windows_51x51.npz: h of grid.npz in a window of 51 x 51 cells around the cell of every gauge (read from
              sv7 p2m/galveston_texas_mapping_models_from_qbd_v1/p2m_<domain>_v1/runs/grid.npz; bed = -h)
  the tables of the gauges with their cell and datum, the observations of Harvey, the tables of the water tie
Outputs: <out>.csv (one row per gauge with a known datum and 200 observed hours or more), <out>.png, and the summary on screen.
Usage : python scripts/p2m/river_bed_check.py --out deliverables/35_floodmap/river_bed_of_the_grid_against_observed_low_water
"""
import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--windows", default="data/p2m_three_domains_v1/river_bed_check_v1/bed_windows_51x51.npz"); ap.add_argument("--out", required=True); a = ap.parse_args()
for sfx in (".csv", ".png"):
    assert not Path(a.out + sfx).exists(), f"{a.out + sfx} exists"
SETS = (("Galveston100m", "galveston", "data/p2m_galveston_v1/control_points_v1/control_cells.csv", "data/p2m_galveston_v1/observations_harvey_nicholas.npz", "data/p2m_galveston_v1/water_tie_v1/tie_gauges.csv"),
        ("Texas100m", "texas", "deliverables/35_floodmap/texas_control_cells_all_80_gauges.csv", "data/p2m_texas_v1/observations_harvey_beryl.npz", "data/p2m_texas_v1/water_tie_v1/tie_gauges.csv"))
Z = np.load(a.windows); W = 25; yy, xx = np.mgrid[-W:W + 1, -W:W + 1]; rr = np.hypot(yy, xx); rows = []
for dom, k, cf, of, tf in SETS:
    C = pd.read_csv(cf, dtype={"station_id": str}); O = np.load(of, allow_pickle=True); T = pd.read_csv(tf, dtype={"station_id": str}).set_index(["source", "station_id"])
    win = {(str(s), str(i)): n for n, (s, i) in enumerate(zip(Z[k + "_source"], Z[k + "_id"]))}; orow = {(str(s), str(i)): n for n, (s, i) in enumerate(zip(O["source"], O["station_id"]))}
    for _, g in C.iterrows():
        key = (g.source, g.station_id)
        if key not in orow or key not in win or not bool(g.datum_known):
            continue
        o = O["obs_Harvey"][orow[key]].astype(float) + float(g.to_navd88_add_m)
        if np.isfinite(o).sum() < 200:
            continue
        bed = -Z[k + "_h"][win[key]]; t = T.loc[key] if key in T.index else None
        rows.append(dict(domain=dom, source=g.source, station_id=g.station_id, name=g["name"], kind="tide gauge" if g.source == "NOAA_COOPS" else "river or canal gauge", observed_hours=int(np.isfinite(o).sum()),
                         observed_low_m=np.nanpercentile(o, 5), observed_median_m=np.nanmedian(o), observed_peak_m=np.nanmax(o), bed_of_the_cell_m=bed[W, W], lowest_bed_within_300m_m=np.nanmin(bed[rr <= 3]), lowest_bed_within_1km_m=np.nanmin(bed[rr <= 10]),
                         in_a_water_block=t is not None, tie_point=bool(t.tie_point) if t is not None else False, observed_minus_map_m=float(t.difference_m) if t is not None else np.nan))
R = pd.DataFrame(rows); R["bed_above_low_water_m"] = R.lowest_bed_within_300m_m - R.observed_low_m; R["bed_1km_above_low_water_m"] = R.lowest_bed_within_1km_m - R.observed_low_m
R["bed_above_median"] = R.lowest_bed_within_300m_m > R.observed_median_m; R["bed_above_peak"] = R.lowest_bed_within_300m_m > R.observed_peak_m; R.round(3).to_csv(a.out + ".csv", index=False)
print("lowest bed of the grid within 300 m of the gauge against the observed level (NAVD88, weeks of Harvey)")
for (dom, kind), r in R.groupby(["domain", "kind"]):
    d = r.bed_above_low_water_m
    print(f"  {dom:14s} {kind:20s} {len(r):3d} gauges: bed above the observed low water at {int((d > 0).sum()):3d} ({100 * (d > 0).mean():.0f}%), by more than 1 m at {int((d > 1).sum()):3d}; also within 1 km at {int((r.bed_1km_above_low_water_m > 0).sum()):3d}; "
          f"above the median level at {int(r.bed_above_median.sum()):3d}, above the peak of Harvey at {int(r.bed_above_peak.sum()):3d}; bed minus low water mean {d.mean():+.1f} m, median {d.median():+.1f} m")
r = R[(R.kind != "tide gauge") & np.isfinite(R.observed_minus_map_m)]; m = -r.observed_minus_map_m
print(f"river gauges standing in a water block with a level ({len(r)}): map minus observed against bed minus low water, r = {np.corrcoef(m, r.bed_above_low_water_m)[0, 1]:.2f}; "
      f"bed above low water ({int((r.bed_above_low_water_m > 0).sum())}): map minus observed mean {m[r.bed_above_low_water_m > 0].mean():+.1f} m, median {m[r.bed_above_low_water_m > 0].median():+.1f} m; "
      f"bed below ({int((r.bed_above_low_water_m <= 0).sum())}): mean {m[r.bed_above_low_water_m <= 0].mean():+.1f} m, median {m[r.bed_above_low_water_m <= 0].median():+.1f} m")
tp = R[R.tie_point & (R.kind != "tide gauge")]; print("river tie points:", len(tp), "with the bed above low water:", int((tp.bed_above_low_water_m > 0).sum())); print(tp[["domain", "station_id", "name", "observed_minus_map_m", "bed_above_low_water_m"]].round(2).to_string(index=False))

INK = "#111111"; COL = {"Galveston100m": "#2a6fb0", "Texas100m": "#d6450c"}; fig, ax = plt.subplots(1, 2, figsize=(12.6, 5.4), gridspec_kw={"width_ratios": [1.35, 1.0], "wspace": 0.22})
x = ax[0]; x.axhline(0, color=INK, lw=0.8); x0 = 0; ticks = []
for dom in ("Galveston100m", "Texas100m"):
    for kind, mk in (("tide gauge", "^"), ("river or canal gauge", "o")):
        r = R[(R.domain == dom) & (R.kind == kind)].sort_values("bed_above_low_water_m"); n = len(r); xs = x0 + np.arange(n)
        x.scatter(xs, np.clip(r.bed_above_low_water_m, -12, 14), s=13, marker=mk, facecolor=COL[dom] if kind != "tide gauge" else "white", edgecolor=COL[dom], lw=0.8, zorder=3)
        ticks.append((x0 + (n - 1) / 2, f"{dom}\n{kind}s ({n})\nbed above low water\nat {int((r.bed_above_low_water_m > 0).sum())}")); x0 += n + 22
x.set_xticks([t for t, _ in ticks]); x.set_xticklabels([s for _, s in ticks], fontsize=8.8); x.set_ylabel("Lowest bed of the grid within 300 m of the gauge\nminus the observed low-water level (m)", fontsize=10); x.set_ylim(-12.5, 14.5)
x.text(0.01, 0.97, "above the line: the bed of the grid lies above the water of the real river,\nthe channel is not in the grid", transform=x.transAxes, va="top", fontsize=9, color=INK); x.grid(axis="y", color="#e3e3df", lw=0.5); x.set_axisbelow(True)
x.set_title("(a) Every gauge with a known datum, sorted within its group", fontsize=11, loc="left")
x = ax[1]; r = R[(R.kind != "tide gauge") & np.isfinite(R.observed_minus_map_m)]
for dom in ("Galveston100m", "Texas100m"):
    q = r[r.domain == dom]; x.scatter(q.bed_above_low_water_m, -q.observed_minus_map_m, s=18, facecolor=np.where(q.tie_point, COL[dom], "white"), edgecolor=COL[dom], lw=0.9, zorder=3, label=f"{dom} ({len(q)})")
x.plot([-12, 14], [-12, 14], color=INK, lw=0.7, ls="--", zorder=1); x.axhline(0, color=INK, lw=0.5); x.axvline(0, color=INK, lw=0.5); x.set_xlim(-12, 14); x.set_ylim(-10, 13)
x.set_xlabel("Lowest bed of the grid within 300 m minus the observed low-water level (m)", fontsize=9.5); x.set_ylabel("Water level of the flood map minus the observed level (m)\n(median within 5 days of the landfall of Harvey)", fontsize=9.5)
x.legend(loc="lower right", fontsize=9, frameon=False, title="filled: tie point", title_fontsize=8.5); x.grid(color="#e3e3df", lw=0.5); x.set_axisbelow(True); x.set_title("(b) River and canal gauges standing in a water block", fontsize=11, loc="left")
for z in ax:
    z.tick_params(labelsize=8.8)
    for s in ("top", "right"):
        z.spines[s].set_visible(False)
fig.suptitle("Galveston100m and Texas100m: the bed of the 100 m grid at the gauges against the observed water level (NAVD88, weeks of Harvey)", fontsize=12, y=0.985)
fig.subplots_adjust(left=0.075, right=0.985, top=0.88, bottom=0.17); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")
