"""Water level of the Mississippi at Baton Rouge: the gauge, the operational numerical forecast and the
flood map. Reads the table made on sv7 (level of the numerical model at the river cell in every kept
run; land-model cells hold depth above the ground, so level = depth - bed), the daily record of the
gauge USGS 07374000 (public service, rdb) and the values read from the site on one day.
"""
import argparse, io
from pathlib import Path
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.dates as mdates

p = argparse.ArgumentParser(); p.add_argument("--runs", required=True); p.add_argument("--gauge", required=True); p.add_argument("--site", required=True)
p.add_argument("--bed", type=float, default=13.858, help="bed depth of the river cell at Baton Rouge (m)"); p.add_argument("--fig", required=True); a = p.parse_args()
FT2M, CFS = 0.3048, 0.0283168
blocks, cur = [], []
for line in Path(a.gauge).read_text().splitlines():
    if line.startswith("#"):
        if cur: blocks.append(cur); cur = []
        continue
    cur.append(line)
if cur: blocks.append(cur)
g = None
for b in blocks:
    t = pd.read_csv(io.StringIO("\n".join([b[0]] + b[2:])), sep="\t", dtype=str)
    if t.site_no.iloc[0] == "07374000":
        st = [c for c in t.columns if c.endswith("_00065_00003")][0]; fl = [c for c in t.columns if c.endswith("_00060_00003")][0]
        g = pd.DataFrame({"level": pd.to_numeric(t[st], errors="coerce").values * FT2M, "flow": pd.to_numeric(t[fl], errors="coerce").values * CFS}, index=pd.to_datetime(t.datetime))
r = pd.read_csv(a.runs); op = r[r.run.str.startswith("operational_")].dropna(subset=["Baton Rouge mean"]).copy()
op["t"] = pd.to_datetime(op["first"], format="%Y-%m-%d %H") + pd.to_timedelta(op.hours / 2, unit="h")
for k in ("mean", "min", "max"): op[k] = op[f"Baton Rouge {k}"] - a.bed
s = pd.read_csv(a.site).iloc[0]; day = pd.Timestamp("2026-12-09 12:00")
own = {"Hindcast of Hurricane Francine, inflow 5,305 m$^3$/s": (5305, float(r.loc[r.run == "Francine_landfall_10_days", "Baton Rouge mean"].iloc[0]) - a.bed),
       "Hindcast of Hurricane Ida, inflow 13,180 m$^3$/s": (13180, float(r.loc[r.run == "Exp1_fully_coupled", "Baton Rouge mean"].iloc[0]) - a.bed)}
print("operational cycles: %d, level at Baton Rouge mean %.2f m (lowest cycle %.2f, highest %.2f); gauge over the same days %.2f to %.2f m, flow %.0f to %.0f m3/s" % (len(op), op["mean"].mean(), op["mean"].min(), op["mean"].max(), op["Baton Rouge gauge stage"].min(), op["Baton Rouge gauge stage"].max(), op["Baton Rouge flow m3/s"].min(), op["Baton Rouge flow m3/s"].max()))
print("correlation of the cycle mean with the gauge: %.2f" % np.corrcoef(op["mean"], op["Baton Rouge gauge stage"])[0, 1]); print({k.replace("\n", " "): round(v[1], 2) for k, v in own.items()})
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 13, "axes.spines.top": False, "axes.spines.right": False})
K, B, R = "#222222", "#2a78d6", "#c8553d"
f, (x, y) = plt.subplots(1, 2, figsize=(13.5, 5.8), gridspec_kw={"width_ratios": [1.45, 1], "wspace": 0.2, "bottom": 0.31, "top": 0.86, "left": 0.06, "right": 0.985})
x.plot(g.index, g.level, color=K, lw=2, label="Gauge USGS 07374000 (daily mean)")
x.errorbar(list(op.t) + [day], list(op["mean"]) + [s.numerical_forecast_mean_m], yerr=[list(op["mean"] - op["min"]) + [s.numerical_forecast_mean_m - s.numerical_forecast_min_m], list(op["max"] - op["mean"]) + [s.numerical_forecast_max_m - s.numerical_forecast_mean_m]], fmt="o", ms=4.5, color=B, elinewidth=1.2, label="Operational numerical forecast, per cycle (mean; lowest to highest hour)")
x.plot([day], [s.flood_map_level_m], "D", ms=8, color=R, mec="white", mew=1.2, label="Flood map, forecast of 9 December 18 UTC", zorder=5)
x.axhline(0, color="#999999", lw=0.8); x.set_ylabel("Water level at Baton Rouge (m, NAVD88)"); x.set_title("Through the kept forecast cycles, July to December 2026", loc="left", fontsize=13)
x.xaxis.set_major_locator(mdates.MonthLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.grid(alpha=0.3); x.set_xlabel("Date (2026)")
y.scatter(g.flow, g.level, s=10, color=K)
y.scatter(op["Baton Rouge flow m3/s"], op["mean"], s=24, color=B)
for (name, (q, v)), mk in zip(own.items(), ("s", "^")):
    y.scatter([q], [v], s=70, marker=mk, facecolor="white", edgecolor=B, linewidth=1.8, zorder=4); y.annotate(name, (q, v), xytext=(9, 5) if mk == "s" else (0, -11), textcoords="offset points", fontsize=11, va="bottom" if mk == "s" else "top", ha="left" if mk == "s" else "center")
y.axhline(0, color="#999999", lw=0.8); y.set_xlabel("River flow at Baton Rouge (m$^3$/s): observed on the days\nof the cycle; for the two hindcasts, the inflow given to the model"); y.set_title("Against the river flow", loc="left", fontsize=13); y.grid(alpha=0.3)
h, l = x.get_legend_handles_labels(); f.legend(h, l, frameon=False, fontsize=12, loc="lower left", bbox_to_anchor=(0.05, 0.0), ncol=1)
f.suptitle("Mississippi River at Baton Rouge: the level of the operational numerical forecast does not follow the river", x=0.01, ha="left", fontsize=14.5)
Path(a.fig).parent.mkdir(parents=True, exist_ok=True); f.savefig(a.fig, dpi=200); print("wrote", a.fig)
