"""Flood map: the area of the map now (the hull of the 30 control points) and what an area bounded by an isobath would be.

One map of the whole model grid: land, the depth of the ocean model with the isobaths of --depths, the outline of the area the
control points surround (where the mapping model has been fitted so far), and the control points.
Input : --grid grid_coarse_400m.npz (lat, lon, ocean_depth, ocean_model_share, land_share, hull_share), --controls CSV (lat, lon)
Output: --out PNG
Usage : python map_area_isobaths_fig.py --grid data/p2m_whole_domain_v1/grid_coarse_400m.npz --controls deliverables/35_floodmap/p2m_paper_too_dry_level_offsets.csv --out deliverables/35_floodmap/map_area_hull_and_isobaths.png
"""
from __future__ import annotations

import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.lines import Line2D

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11, "axes.linewidth": 0.6})
SEA = LinearSegmentedColormap.from_list("sea", ["#eef4fc", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab"])
LINES = {20: "#eb6834", 50: "#1baf7a", 100: "#4a3fa8", 200: "#111111"}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--grid", required=True); ap.add_argument("--controls", required=True); ap.add_argument("--out", required=True); ap.add_argument("--depths", type=float, nargs="+", default=[20, 50, 100, 200])
    a = ap.parse_args(); z = np.load(a.grid); lon, lat = z["lon"], z["lat"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; asp = 1 / np.cos(np.deg2rad(29.9)); sea = z["ocean_model_share"] > 0.5; d = np.where(sea, z["ocean_depth"], np.nan)
    c = pd.read_csv(a.controls); cell = 0.16
    fig, ax = plt.subplots(figsize=(13.5, 6.6)); kw = dict(origin="lower", extent=ext, aspect=asp, interpolation="nearest")
    ax.imshow(np.where(~sea, 1.0, np.nan), cmap=ListedColormap(["#dcdad3"]), zorder=1, **kw); im = ax.imshow(np.log10(np.clip(d, 1, 1500)), cmap=SEA, vmin=0, vmax=np.log10(1500), zorder=1, **kw)
    ax.contour(lon, lat, z["hull_share"], levels=[0.5], colors="#d03b3b", linewidths=1.8, zorder=4)
    for dep in a.depths:
        ax.contour(lon, lat, np.where(sea, z["ocean_depth"], 0.0), levels=[dep], colors=LINES.get(int(dep), "#333333"), linewidths=1.3, zorder=3)
    ax.plot(c.lon, c.lat, "o", ms=5, mfc="white", mec="#111111", mew=1.0, zorder=5)
    A = lambda m: f"{m.sum() * cell:,.0f} km²"; hull = z["hull_share"] > 0.5
    hd = [Line2D([], [], color="#d03b3b", lw=1.8, label=f"area of the map now: surrounded by the 30 control points ({A(hull)})"), Line2D([], [], marker="o", ls="", mfc="white", mec="#111111", label="control point (30)")]
    for dep in a.depths:
        hd.append(Line2D([], [], color=LINES.get(int(dep), "#333333"), lw=1.3, label=f"{dep:.0f} m isobath: ocean shallower than it {A(sea & (d <= dep))}, of that outside the area now {A(sea & (d <= dep) & ~hull)}"))
    ax.legend(handles=hd, loc="upper left", fontsize=9.5, frameon=True, framealpha=0.95, edgecolor="#bbbbbb")
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.012, ticks=np.log10([1, 5, 20, 50, 100, 200, 1000])); cb.ax.set_yticklabels(["1", "5", "20", "50", "100", "200", "1000"]); cb.set_label("depth of the ocean model (m)"); cb.outline.set_linewidth(0.4)
    ax.set_xlim(lon[0], lon[-1]); ax.set_ylim(lat[0], lat[-1]); ax.tick_params(length=3, width=0.5)
    ax.set_title(f"Model grid ({A(np.ones_like(sea))}; ocean model {A(sea)}), the area of the flood map now, and isobaths that could bound it on the ocean side", fontsize=12)
    fig.savefig(a.out, dpi=170, bbox_inches="tight"); print("->", a.out)


if __name__ == "__main__":
    main()
