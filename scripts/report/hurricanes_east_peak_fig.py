"""Control points east of the Mississippi in several hurricanes: observed level and the forecasts of the water-level model
1, 3 and 6 h ahead. One row per hurricane, one column per gauge.

Black: observed. Lines, pale to vivid: the forecast valid at each hour that was issued 1, 3 and 6 h earlier (a forecast from
every hour). Grey band: 24 h around the observed peak. In each panel the RMSE per lead over the window and the peak of the
6 h line minus the observed peak. The hurricanes of 2012 to 2021 lie in the training years of the model (forecasts in sample),
Francine (2024) in the test years; the title of every row says which.
Input: --dir with control_points_<storm>.npz of forecast_inputs.py (sv7 p2m/fc_training_years_hurricanes_v1).
Usage: python scripts/report/hurricanes_east_peak_fig.py --dir data/fc_training_years_hurricanes_v1 --out deliverables/35_floodmap/NAME.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 9.5, "axes.linewidth": 0.6})
INK = "#111111"; LEAD_COL = {1: "#f6cdb8", 3: "#ee9468", 6: "#d6450c"}
STORMS = [("Nate_2017", "Hurricane Nate, October 2017 (training years)"), ("Zeta_2020", "Hurricane Zeta, October 2020 (training years)"), ("Ida_2021", "Hurricane Ida, August 2021 (training years)"), ("Francine_2024", "Hurricane Francine, September 2024 (test years)")]
GAUGES = [("8747437", "Bay Waveland Yacht Club"), ("301429089145600", "Mississippi Sound at Merrill Shell Bank Light"), ("8761927", "New Canal Station, Lake Pontchartrain")]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--out", required=True); a = ap.parse_args(); B = Path(a.dir)
    fig, axes = plt.subplots(len(STORMS), len(GAUGES), figsize=(4.4 * len(GAUGES), 2.45 * len(STORMS)), sharey="col", gridspec_kw={"wspace": 0.13, "hspace": 0.42})
    for i, (key, storm) in enumerate(STORMS):
        z = np.load(B / f"control_points_{key}.npz"); ids = list(z["station_id"]); t0 = pd.to_datetime(z["t0"])
        for j, (sid, name) in enumerate(GAUGES):
            ax = axes[i, j]; s = ids.index(sid); o = pd.Series(z["observed_at_valid"][:, 5, s], index=t0 + pd.Timedelta(hours=6)); txt = []
            if o.notna().sum() < 48:
                ax.text(0.5, 0.5, "no record", transform=ax.transAxes, ha="center", va="center", fontsize=9, color="#666666")
            else:
                pk = o.idxmax(); ax.axvspan(pk - pd.Timedelta(hours=12), pk + pd.Timedelta(hours=12), color="#000000", alpha=0.05, lw=0)
                for L in (1, 3, 6):
                    f = pd.Series(z["forecast"][:, L - 1, s], index=t0 + pd.Timedelta(hours=L)).reindex(o.index); ax.plot(f.index, f.values, color=LEAD_COL[L], lw=1.0, zorder=4, label=f"{L} h ahead")
                    txt.append(f"{L} h {100 * np.sqrt(np.nanmean((f - o) ** 2)):.1f}")
                    if L == 6: over = np.nanmax(f.values) - o.max()
                ax.plot(o.index, o.values, color=INK, lw=1.1, zorder=5, label="observed")
                ax.text(0.02, 0.97, "RMSE (cm)   " + "   ".join(txt) + f"\n6 h peak minus observed peak: {over:+.2f} m", transform=ax.transAxes, va="top", ha="left", fontsize=7.8, color=INK, linespacing=1.3, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
            ax.set_title((storm + "\n" if j == 0 else "\n") + name, fontsize=9.3, loc="left", pad=3); ax.grid(True, color="#dddddd", lw=0.4); ax.tick_params(length=2.5, width=0.5, labelsize=8.5)
            ax.xaxis.set_major_locator(mdates.DayLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); ax.xaxis.set_minor_locator(mdates.HourLocator(byhour=[6, 12, 18]))
            for sp in ("top", "right"): ax.spines[sp].set_visible(False)
            if j == 0: ax.set_ylabel("water level (m, datum of the gauge)", fontsize=8.5)
    for j in range(len(GAUGES)):                                              # head-room for the text, per column (shared y axis)
        lo, hi = axes[0, j].get_ylim(); axes[0, j].set_ylim(lo, hi + 0.30 * (hi - lo))
    hd, lb = axes[-1, 0].get_legend_handles_labels(); order = [3, 0, 1, 2]; fig.legend([hd[k] for k in order], [lb[k] for k in order], loc="lower center", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.006))
    fig.suptitle("Control points east of the Mississippi in four hurricanes: observed level and the forecasts of the water-level model (LSTM),\nreanalysis wind and rain of HRRR; time in UTC, a forecast from every hour", fontsize=10.5, y=0.988)
    fig.subplots_adjust(top=0.905, bottom=0.07, left=0.06, right=0.99); fig.savefig(a.out, dpi=200); print("->", a.out)


if __name__ == "__main__":
    main()
