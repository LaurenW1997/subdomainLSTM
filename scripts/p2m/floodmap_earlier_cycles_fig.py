"""Figures: the earlier forecast times of the trial made again with the ground of the marsh from the surveyed gauges (floodmap_remap.sh).

1. Area of the marsh half deeper than 0.1 m and than 0.3 m against the valid time, one line per lead (1, 3, 6 h), the ground of the
   grid and the ground from the surveyed gauges in two columns.
2. The map 6 h ahead of one forecast time before and now.
Input : --table before_and_now.csv, --fields fields_for_figure.npz (both written on the server beside the maps), --show a forecast time
Output: --out-area PNG, --out-map PNG
Usage : python floodmap_earlier_cycles_fig.py --table FILE --fields FILE --show 20261201T00 --out-area FILE --out-map FILE
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "report"))
import floodmap_trial_figs as F  # noqa: E402

LEAD = {1: "#9ecae1", 3: "#4292c6", 6: "#08519c"}


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("table", "fields", "show", "out-area", "out-map"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); t = pd.read_csv(a.table, dtype={"forecast_time": str}); t["valid"] = pd.to_datetime(t.forecast_time, format="%Y%m%dT%H") + pd.to_timedelta(t.lead_h, unit="h")
    fig, axs = plt.subplots(2, 2, figsize=(13, 6.8), sharex=True, sharey="row")
    for r, th in enumerate(("0.1", "0.3")):
        for c, (w, name) in enumerate((("before", "Ground of the grid"), ("now", "Ground of the marsh from the surveyed gauges"))):
            ax = axs[r, c]
            for L, col in LEAD.items():
                g = t[t.lead_h == L].sort_values("valid"); ax.plot(g.valid, g[f"marsh_half_km2_above_{th}m_{w}"], "-o", color=col, lw=2, ms=4.5, label=f"{L} h ahead")
            ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#e4e4e0", lw=0.6); ax.set_axisbelow(True)
            if r == 0:
                ax.set_title(name, loc="left", fontsize=13)
            if c == 0:
                ax.set_ylabel(f"marsh deeper than {th} m (km$^2$)")
    axs[0, 0].legend(frameon=False, loc="upper left"); axs[1, 0].xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%H UTC")); axs[1, 0].xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    fig.suptitle("Nine forecast times of the trial, 29 November to 1 December 2026 (low water): flooded area in the marsh half of the map (11,910 km$^2$)", x=0.012, ha="left", fontsize=12.5)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(a.out_area, dpi=170); plt.close(fig)
    z = np.load(a.fields); out = Path(a.out_map); F.O = out.parent; d = pd.Timestamp(a.show.replace("T", " ") + ":00")
    F.maps([(f"Ground of the grid: forecast of {d:%-d %B %Y %H} UTC, 6 h ahead" if sys.platform != "win32" else f"Ground of the grid: forecast of {d.day} {d:%B %Y %H} UTC, 6 h ahead", z[f"{a.show}_before"]), ("Ground of the marsh from the surveyed gauges", z[f"{a.show}_now"])], out.name, width=12.6)
    print("->", a.out_area, out)


if __name__ == "__main__":
    main()
