"""Observed input against the level of the numerical model at control points, Harvey and Nicholas.

Reads the inputs made by inputs_packed.py (model, observed = observed level + offset, not below the bed)
and controls_used.csv; writes a table by station and a figure of chosen stations.
"""
import argparse, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.dates as mdates
plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--controls", required=True); ap.add_argument("--stations", nargs="+", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
c = pd.read_csv(a.controls, dtype={"station_id": str}); runs = [("Harvey", "2017-08-26 03:00:00", "Hurricane Harvey (2017), used in the fit"), ("Nicholas", "2021-09-14 05:00:00", "Hurricane Nicholas (2021), not used in the fit")]
fig, ax = plt.subplots(len(a.stations), 2, figsize=(13, 2.6 * len(a.stations)), squeeze=False)
for q, (n, lf, title) in enumerate(runs):
    f = np.load(f"{a.dir}/inputs_{n}_with_inland_gauges_v1.npz", allow_pickle=True); t = pd.to_datetime(f["times"]); w = np.abs((t - pd.Timestamp(lf)).total_seconds()) <= 120 * 3600
    ids = [str(x) for x in f["station_id"]]
    for r, s in enumerate(a.stations):
        k = ids.index(s); row = c.iloc[k]; x = ax[r, q]
        x.plot(t[w], f["model"][w, k], color="#1f5fa8", lw=1.6, label="numerical model, at the cell of the control point")
        x.plot(t[w], f["observed"][w, k], color="black", lw=1.6, label="observation + fixed offset (input of the mapping model)")
        if np.isfinite(row.bed_level_m): x.axhline(row.bed_level_m, color="grey", lw=0.9, ls="--", label="bed of the cell")
        x.set_title(f"{row['name']} (USGS {s})" if r else f"{title}\n{row['name']} (USGS {s})", fontsize=11); x.set_ylabel("water level (m, NAVD88)"); x.grid(alpha=0.3)
        x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.xaxis.set_major_locator(mdates.DayLocator(interval=2))
h, l = ax[0, 0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=11)
fig.suptitle("Control points added inland: observed input and level of the numerical model, five days either side of the landfall\nThe offset of every gauge is the mean of model minus observation in the Harvey window.", fontsize=12)
fig.tight_layout(rect=(0, 0.035, 1, 0.96)); fig.savefig(a.out, dpi=170); print("->", a.out)
