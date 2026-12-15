"""Galveston100m: numerical model against observations at the gauges, by station type (landfall +-5 days), one dot per gauge.
Reads observed_against_model_by_station.csv (61 gauges), the station types of config/station_groups.csv and the list of the
27 control points kept; writes the figure and the table by type."""
import argparse, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
p = argparse.ArgumentParser(); p.add_argument("--stations", required=True); p.add_argument("--kept", required=True)
p.add_argument("--groups", default="config/station_groups.csv"); p.add_argument("--out", required=True); a = p.parse_args()
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11})
g = pd.read_csv(a.groups, dtype={"station_id": str})[["station_id", "type"]].drop_duplicates("station_id")
A = pd.read_csv(a.stations, dtype={"station_id": str}).merge(g, on="station_id", how="left")
A["kept"] = A.station_id.isin([l.strip() for l in open(a.kept) if l.strip()])
T = ["tide gauge", "estuary / tidal channel", "river / canal", "urban creek (Houston)"]
rows = []
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True); rng = np.random.default_rng(0)
for k, (c, s) in enumerate([("H_rmse", "Hurricane Harvey (2017)"), ("N_rmse", "Hurricane Nicholas (2021)")]):
    for i, t in enumerate(T):
        x = A[A.type == t]
        for kept, col, lab in [(True, "#2a78d6", "control point of the map (27)"), (False, "#b9b9b9", "not used by the map (34)")]:
            y = x[x.kept == kept][c].dropna(); ax[k].scatter(i + rng.uniform(-0.18, 0.18, len(y)), y, s=26, color=col, edgecolor="white", linewidth=0.6, label=lab if i == 0 else None, zorder=3)
        m = x[c].median(); ax[k].plot([i - 0.3, i + 0.3], [m, m], color="black", lw=1.6, zorder=4); ax[k].text(i + 0.33, m, f"{m:.2f}", va="center", fontsize=10)
        rows.append(dict(storm=s, type=t, gauges=len(x), control_points_of_the_map=int(x.kept.sum()), rmse_median_m=round(m, 2), rmse_largest_m=round(x[c].max(), 2), gauges_over_0_5_m=int((x[c] > 0.5).sum())))
    ax[k].set_xticks(range(len(T))); ax[k].set_xticklabels([f"{t}\n({(A.type == t).sum()} gauges)" for t in T], fontsize=10); ax[k].set_xlim(-0.6, len(T) - 0.2)
    ax[k].set_title(s, loc="left", fontsize=12); ax[k].grid(axis="y", color="#e3e3e3", lw=0.6); ax[k].set_axisbelow(True)
    for sp in ["top", "right"]: ax[k].spines[sp].set_visible(False)
ax[0].set_ylabel("RMSE, model against observed level (m)"); ax[0].set_ylim(0, None)
h, l = ax[0].get_legend_handles_labels(); h.append(plt.Line2D([], [], color="black", lw=1.6)); l.append("median of the type")
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=10)
fig.suptitle("Galveston100m: numerical model against observations at the gauges, by station type (landfall plus and minus 5 days)", x=0.01, ha="left", fontsize=12)
fig.tight_layout(rect=(0, 0.06, 1, 0.95)); fig.savefig(a.out + ".png", dpi=200); pd.DataFrame(rows).to_csv(a.out + ".csv", index=False); print("->", a.out + ".png")
