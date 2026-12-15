"""Figures of check_against_observations_packed.py: gauges that are not control points, and high-water marks.

  --gauge-dirs DIR DIR   output folders of the check (one per storm, in the order of --storms); rows = --stations, columns = storms
  --marks DIR            output folder with marks.csv; panels = numerical model and the mapping model for every input series
Usage : python check_against_observations_fig.py --gauge-dirs D1 D2 --storms "..." "..." --stations ID ... --model-note "..." --out PREFIX [--marks D1]
"""
import argparse, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.dates as mdates
plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--gauge-dirs", nargs="+", required=True); ap.add_argument("--storms", nargs="+", required=True); ap.add_argument("--stations", nargs="+", required=True); ap.add_argument("--model-note", required=True); ap.add_argument("--marks"); ap.add_argument("--out", required=True)
a = ap.parse_args(); LAB = {"numerical model": ("numerical model", "#1f5fa8", "-"), "model_levels": ("mapping model fed with model levels", "#e08a1e", "--"), "observed_levels": ("mapping model fed with observed levels", "#c0392b", "-")}
fig, ax = plt.subplots(len(a.stations), len(a.gauge_dirs), figsize=(6.5 * len(a.gauge_dirs), 2.6 * len(a.stations)), squeeze=False)
for q, (d, storm) in enumerate(zip(a.gauge_dirs, a.storms)):
    z = np.load(f"{d}/gauge_series.npz", allow_pickle=True); G = pd.read_csv(f"{d}/gauges.csv", dtype={"station_id": str}); t = pd.to_datetime(z["times"]); ids = [str(s) for s in z["station_id"]]
    for r, s in enumerate(a.stations):
        k = ids.index(s); x = ax[r, q]; x.plot(t, z["observed"][:, k], color="black", lw=1.7, label="observation + offset of the gauge")
        for n in z["names"]:
            lab, col, ls = LAB[str(n)]; x.plot(t, z[f"level | {n}"][:, k], color=col, ls=ls, lw=1.5, label=lab)
        x.axhline(z["bed"][k], color="grey", lw=0.8, ls=":", label="bed of the cell"); nm = G.name[G.station_id == s].iloc[0]
        x.set_title((f"{storm}\n" if r == 0 else "") + f"{nm} (USGS {s})", fontsize=11); x.set_ylabel("water level (m, NAVD88)"); x.grid(alpha=0.3); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.xaxis.set_major_locator(mdates.DayLocator(interval=2))
h, l = ax[0, 0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=11)
fig.suptitle(f"Gauges that are not control points: level at the cell of the gauge, five days either side of the landfall\n{a.model_note}", fontsize=12)
fig.tight_layout(rect=(0, 0.05, 1, 0.96)); fig.savefig(a.out + "_gauges_not_control_points.png", dpi=170); print("->", a.out + "_gauges_not_control_points.png")
if a.marks:
    H = pd.read_csv(f"{a.marks}/marks.csv"); H = H[H.inside_grid]; names = [c.split(" | ")[1] for c in H.columns if c.startswith("peak_level_deepest_cell_m")]
    fig, ax = plt.subplots(1, len(names), figsize=(5.2 * len(names), 5.6), squeeze=False); lim = (0, float(np.ceil(H.elev_m.max() / 10) * 10))
    for x, n in zip(ax[0], names):
        y = H[f"peak_level_deepest_cell_m | {n}"]; m = y.notna(); d = (y - H.elev_m)[m]; x.scatter(H.elev_m[m], y[m], s=6, color=LAB[n][1], alpha=0.5, lw=0); x.plot(lim, lim, color="black", lw=0.8)
        x.set_xlim(lim); x.set_ylim(lim); x.set_aspect("equal"); x.grid(alpha=0.3); x.set_xlabel("high-water mark of USGS (m, NAVD88)"); x.set_ylabel("peak level at the deepest cell within 200 m (m)")
        x.set_title(f"{LAB[n][0]}\n{int(m.sum())} of {len(H)} marks flooded; difference: median {d.median():+.2f} m,\nmedian of the absolute value {d.abs().median():.2f} m, within 1 m at {100 * (d.abs() < 1).mean():.0f}%", fontsize=10.5)
    fig.suptitle(f"Hurricane Harvey (2017): peak water level against the high-water marks of USGS (quality fair or better)\n{a.model_note}", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(a.out + "_high_water_marks.png", dpi=170); print("->", a.out + "_high_water_marks.png")
