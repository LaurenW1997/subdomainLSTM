"""Station figure of a real-time round of the water-level forecast: the five fixed stations of each of the three 100 m domains.

Observed level black, one continuous line per lead (1, 3, 6 h): the value drawn at an hour is the forecast issued 1 / 3 / 6 h
earlier, so a forecast from every hour is needed (floodmap_realtime_hourly.sh). One column per domain, the stations of
domain_station_figs.py. RMSE per lead in each panel. Levels on the datum of the station.
Input : --series forecast_series.npz of floodmap_realtime_score.py (run with --keep and the station ids)
Output: --out PNG
Usage : python realtime_station_fig.py --series DIR/forecast_series.npz --title "..." --out PNG
"""
import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from domain_station_figs import DOMAINS

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
LEAD = {1: "#f6cdb8", 3: "#ee9468", 6: "#d6450c"}; INK = "#111111"
ap = argparse.ArgumentParser(); ap.add_argument("--series", required=True); ap.add_argument("--title", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args(); z = np.load(a.series, allow_pickle=True); V = pd.to_datetime(z["valid"]); ids = [str(s) for s in z["station_id"]]; names = [str(s) for s in z["name"]]
fig, ax = plt.subplots(5, 3, figsize=(16.5, 11.2), sharex=True, squeeze=False)
for c, (dom, sts) in enumerate(DOMAINS.items()):
    for r, sid in enumerate(sts):
        x = ax[r, c]
        if sid not in ids:
            x.text(0.5, 0.5, f"{sid}: no forecast in these days", transform=x.transAxes, ha="center", va="center", fontsize=10, color="#555555"); continue
        g = ids.index(sid); ob = z["observed"][:, g]; txt = []
        for h in (1, 3, 6):
            y = z["forecast"][h - 1, :, g]; ok = np.isfinite(y) & np.isfinite(ob); x.plot(V, y, color=LEAD[h], lw=1.1, zorder=4); txt.append(f"{h} h {100 * np.sqrt(np.mean((y - ob)[ok] ** 2)):.1f}" if ok.sum() >= 12 else f"{h} h -")
        x.plot(V, ob, color=INK, lw=1.2, zorder=5); lo, hi = x.get_ylim(); pad = max(0.0, 0.30 - (hi - lo)) / 2; lo -= pad; hi += pad; x.set_ylim(lo, hi + 0.22 * (hi - lo))
        x.text(0.015, 0.95, "RMSE (cm)  " + "   ".join(txt), transform=x.transAxes, va="top", fontsize=9, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
        x.set_title(f"{names[g][:44]} ({sid})", fontsize=10, loc="left"); x.grid(axis="y", color="#e3e3df", lw=0.5); x.set_axisbelow(True); x.tick_params(labelsize=9)
        x.xaxis.set_major_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        if c == 0:
            x.set_ylabel("water level (m)", fontsize=10)
    ax[0, c].annotate(dom, xy=(0.5, 1.22), xycoords="axes fraction", ha="center", va="bottom", fontsize=13)
fig.legend([Line2D([], [], color=INK, lw=1.2)] + [Line2D([], [], color=LEAD[h], lw=1.4) for h in (1, 3, 6)], ["observed"] + [f"forecast issued {h} h earlier" for h in (1, 3, 6)], loc="lower center", ncol=4, frameon=False, fontsize=11.5)
fig.suptitle(a.title, fontsize=14, y=0.995); fig.tight_layout(rect=(0, 0.03, 1, 0.975)); fig.savefig(a.out, dpi=150); print("->", a.out)
