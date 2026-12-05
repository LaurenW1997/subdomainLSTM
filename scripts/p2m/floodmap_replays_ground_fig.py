"""Figure: all replayed forecast times with marsh observations (the first nine and the thirteen picked by rule), RMSE of the depth of
the map 6 h ahead with the ground of the grid, with the corrected ground between the gauges (every gauge corrected from the other
gauges only) and at the gauges of the product as it runs.

Input : --between CSV files replays.csv of marsh_ground_correction.py, --product CSV files of floodmap_replay_score.py (same forecast times)
Output: --out PNG
Usage : python floodmap_replays_ground_fig.py --between FILE [FILE ...] --product FILE [FILE ...] --out FILE [--product-only]
"""
from __future__ import annotations

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 12})
CAP = "surveyed surface within 0.3 m of it, passing to the grid by 0.7 m"; GRID = "ground of the grid (as in use)"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--between", nargs="+", required=True); ap.add_argument("--product", nargs="+", required=True); ap.add_argument("--out", required=True); ap.add_argument("--product-only", action="store_true", help="the product as it runs only: no points for the ground of the grid"); a = ap.parse_args()
    g = pd.concat([pd.read_csv(f) for f in a.between]); p = pd.concat([pd.read_csv(f) for f in a.product]); p = p[(p.lead_h == 6) & p.depth_from.str.startswith("map:")].set_index("forecast_time_utc")
    t = pd.DataFrame({"grid": g[g.ground == GRID].set_index("forecast_time_utc").hourly_rmse_m, "between": g[g.ground == CAP].set_index("forecast_time_utc").hourly_rmse_m, "at": p.rmse_m, "wet": p.observed_share_with_water}).dropna().sort_values("wet")
    fig, ax = plt.subplots(figsize=(13.5, 5.6)); x = np.arange(len(t))
    if a.product_only:
        ax.scatter(x, t.between, s=60, color="#2f6db5", label="between the gauges (the ground at a gauge taken from the other gauges)", zorder=3)
        ax.scatter(x, t["at"], s=34, facecolor="white", edgecolor="#2f6db5", linewidth=1.4, label="at the gauges", zorder=3)
    else:
        ax.vlines(x, t.between, t.grid, color="#c9c9c4", lw=2, zorder=1)
        ax.scatter(x, t.grid, s=60, color="#8a8a86", label="ground of the grid", zorder=3); ax.scatter(x, t.between, s=60, color="#2f6db5", label="corrected ground, between the gauges (every gauge corrected from the others)", zorder=3)
        ax.scatter(x, t["at"], s=34, facecolor="white", edgecolor="#2f6db5", linewidth=1.4, label="corrected ground, at the gauges (the product as it runs)", zorder=3)
    ax.set_xticks(x); ax.set_xticklabels([f"{pd.Timestamp(k).day} {pd.Timestamp(k):%b}\n{pd.Timestamp(k):%Y}\n{pd.Timestamp(k):%H} UTC\n{100 * w:.0f}%" for k, w in zip(t.index, t.wet)], fontsize=9.5); ax.set_ylabel("RMSE of the depth of the map, 6 h ahead (m)"); ax.set_ylim(0, None)
    ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#e4e4e0", lw=0.6); ax.set_axisbelow(True); ax.legend(frameon=False, loc="upper left")
    ax.set_title(f"{len(t)} replayed forecast times of 2024 and 2025, ordered by the share of marsh gauges with water observed (last line of the labels)", loc="left", fontsize=12.5)
    fig.tight_layout(); fig.savefig(a.out, dpi=170); print(t.round(2).to_string()); print("->", a.out)


if __name__ == "__main__":
    main()
