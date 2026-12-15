"""Hurricane Francine, control points east of the Mississippi: observed level and the forecasts of the water-level model
1, 3 and 6 h ahead, for two sets of wind fed to the model (columns). One row per gauge.

Black: observed. Lines, pale to vivid: the forecast valid at each hour that was issued 1, 3 and 6 h earlier (a forecast from
every hour). Grey band: 24 h around the observed peak. In each panel the RMSE per lead over the window and the peak of the
6 h line minus the observed peak.
Inputs (copies of sv7 files, see --dir): ensemble_v1/floodmap_francine_v1/station_forecasts/control_points_HRRR.npz (wind and
rain of HRRR, the forecasts the flood maps of Francine were made from) and p2m/fc_v3/test_years_control_points_hourly.npz
(reanalysis wind, HRRR rain).
Usage: python scripts/report/francine_east_peak_fig.py --dir data/east_peak_check_v1 --out deliverables/35_floodmap/NAME.png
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
GAUGES = [("301429089145600", "Mississippi Sound at Merrill Shell Bank Light", ""), ("8747437", "Bay Waveland Yacht Club", ""), ("301849088350000", "Mississippi Sound at Round Island Light", ""),
          ("301200090072400", "Lake Pontchartrain at Crossover 4 near Mandeville", ""), ("302318088512600", "Biloxi Bay at Point Cadet Harbor", "the reading drops by 1.7 m at 12 September 06 UTC and then stays flat:\ngauge out of order, no peak to compare")]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--out", required=True); a = ap.parse_args(); B = Path(a.dir)
    h = np.load(B / "ensemble_v1/floodmap_francine_v1/station_forecasts/control_points_HRRR.npz"); r = np.load(B / "p2m/fc_v3/test_years_control_points_hourly.npz"); ids = list(h["station_id"]); assert ids == list(r["station_id"])
    t0 = pd.to_datetime(h["t0"]); pos = pd.to_datetime(r["t0"]).get_indexer(t0); assert (pos >= 0).all(); valid = pd.to_datetime(h["valid"]); obs = h["observed"]
    V = [("wind and rain of HRRR", h["forecast"]), ("reanalysis wind, rain of HRRR", r["forecast"][pos])]
    win = (valid >= t0[0] + pd.Timedelta(hours=6)) & (valid <= t0[-1] + pd.Timedelta(hours=1))                    # the hours that have a forecast of every lead
    fig, axes = plt.subplots(len(GAUGES), 2, figsize=(11.0, 2.35 * len(GAUGES)), sharey="row", sharex=True, gridspec_kw={"wspace": 0.06, "hspace": 0.34})
    for i, (sid, name, remark) in enumerate(GAUGES):
        s = ids.index(sid); o = pd.Series(obs[:, s], index=valid)[win]; pk = o.idxmax()
        for j, (title, F) in enumerate(V):
            ax = axes[i, j]; txt = []
            if not remark:
                ax.axvspan(pk - pd.Timedelta(hours=12), pk + pd.Timedelta(hours=12), color="#000000", alpha=0.05, lw=0)
            for L in (1, 3, 6):
                f = pd.Series(F[:, L - 1, s], index=t0 + pd.Timedelta(hours=L)).reindex(o.index); ax.plot(f.index, f.values, color=LEAD_COL[L], lw=1.0, zorder=4, label=f"{L} h ahead")
                txt.append(f"{L} h {100 * np.sqrt(np.nanmean((f - o) ** 2)):.1f}")
                if L == 6: over = f.max() - o.max()
            ax.plot(o.index, o.values, color=INK, lw=1.1, zorder=5, label="observed")
            if j == 1:
                lo, hi = ax.get_ylim(); ax.set_ylim(lo, hi + 0.42 * (hi - lo))
            note = "RMSE (cm)   " + "   ".join(txt) + ((f"\n{remark}" if j == 0 else "") if remark else f"\npeak of the 6 h line minus observed peak: {over:+.2f} m")
            ax.text(0.02, 0.96, note, transform=ax.transAxes, va="top", ha="left", fontsize=8.2, color=INK, linespacing=1.3, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
            ax.set_title((f"{name}\n" if j == 0 else "\n") + title, fontsize=9.5, loc="left", pad=3); ax.grid(True, color="#dddddd", lw=0.4); ax.tick_params(length=2.5, width=0.5)
            ax.xaxis.set_major_locator(mdates.DayLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); ax.xaxis.set_minor_locator(mdates.HourLocator(byhour=[6, 12, 18]))
            for sp in ("top", "right"): ax.spines[sp].set_visible(False)
            if j == 0: ax.set_ylabel("water level (m, datum of the gauge)", fontsize=8.5)
    hd, lb = axes[0, 0].get_legend_handles_labels(); order = [3, 0, 1, 2]; fig.legend([hd[k] for k in order], [lb[k] for k in order], loc="lower center", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.008))
    fig.suptitle("Hurricane Francine (2024), control points east of the Mississippi: observed level and the forecasts of the water-level model (LSTM)\nfor two sets of wind fed to the model; time in UTC, a forecast from every hour", fontsize=10.5, y=0.985)
    fig.subplots_adjust(top=0.905, bottom=0.07, left=0.065, right=0.985); fig.savefig(a.out, dpi=200); print("->", a.out)


if __name__ == "__main__":
    main()
