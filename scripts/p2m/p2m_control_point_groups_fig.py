"""Flood map: where do the straight borders in the map of the difference come from?

Every cell of the mapping model takes its 8 nearest control points. All cells that share the same 8 form a patch with straight
sides (the sides are lines of equal distance to two control points). This figure lays the borders of these patches over the
difference of the peak (mapping model minus numerical model) of one run, and prints how large the step of the difference is
between neighbouring blocks across a border and inside a patch.
Input : --dir DIR (fields.npz of p2m_paper_format.py), --name input series, --groups control_point_groups_400m.npz (group, parts_lon),
        --controls controls_used.csv (lat, lon, used), --grid grid_coarse_400m.npz, --storm NAME, --isobath M
Output: --out PNG, and a line of numbers
Usage : python p2m_control_point_groups_fig.py --dir DIR --name "fed with observed levels" --groups FILE --controls FILE --grid FILE --storm "Hurricane Ida (2021)" --isobath 200 --out PNG
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, ListedColormap

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10, "axes.titlesize": 11.5, "axes.linewidth": 0.6})
DIV = LinearSegmentedColormap.from_list("paper", ["#7f7fff", "#ffffff", "#e0606a"])


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--name", required=True); ap.add_argument("--groups", required=True); ap.add_argument("--controls", required=True)
    ap.add_argument("--grid", required=True); ap.add_argument("--storm", required=True); ap.add_argument("--isobath", type=float, default=200.0); ap.add_argument("--out", required=True)
    a = ap.parse_args(); z = np.load(Path(a.dir) / "fields.npz"); K = np.load(a.groups); G = np.load(a.grid); c = pd.read_csv(a.controls); c = c[c.used.astype(bool)]
    lon, lat = z["lon"], z["lat"]; g = K["group"]; cell = (z["cell_share"] > 0) & (z["area_share"] >= 0.5); d = np.where(cell, z[f"difference | {a.name}"], np.nan)
    bx = np.zeros(g.shape, bool); bx[:, :-1] |= g[:, :-1] != g[:, 1:]; bx[:-1, :] |= g[:-1, :] != g[1:, :]; bx &= cell
    water = ~(z["land_share"] >= 0.5) & cell; out = water & (z["hull_share"] < 0.5); res = {}
    for nm, m in (("water outside the area the control points surround", out), ("water inside it", water & (z["hull_share"] >= 0.5))):
        sx = np.abs(d[:, 1:] - d[:, :-1]); ok = m[:, 1:] & m[:, :-1] & np.isfinite(sx); cross = g[:, 1:] != g[:, :-1]
        res[nm] = (float(np.nanmedian(sx[ok & cross])), float(np.nanmedian(sx[ok & ~cross])), float(np.nanpercentile(sx[ok & cross], 90)), float(np.nanpercentile(sx[ok & ~cross], 90)), int((ok & cross).sum()))
        print(f"{nm}: step of the difference between neighbouring blocks (400 m), median across a border {res[nm][0]:.3f} m, inside a patch {res[nm][1]:.4f} m; 90th percentile {res[nm][2]:.3f} and {res[nm][3]:.4f} m; pairs across a border {res[nm][4]}")
    fig, ax = plt.subplots(1, 2, figsize=(15.5, 5.1)); kw = dict(origin="lower", extent=[lon[0], lon[-1], lat[0], lat[-1]], aspect=1 / np.cos(np.deg2rad(29.9)), interpolation="nearest")
    for k, x in enumerate(ax):
        im = x.imshow(d, cmap=DIV, vmin=-1.5, vmax=1.5, zorder=2, **kw)
        x.contour(lon, lat, np.where(G["ocean_model_share"] > 0.5, G["ocean_depth"], 0.0), levels=[a.isobath], colors="#333333", linewidths=0.7, zorder=4)
        if k:
            x.imshow(np.where(bx, 1.0, np.nan), cmap=ListedColormap(["#222222"]), zorder=3, alpha=0.75, **kw)
            x.plot(c.lon, c.lat, "o", ms=4.2, mfc="white", mec="#111111", mew=0.9, zorder=5)
            x.set_yticklabels([])
        x.set_xlim(lon[0], lon[-1]); x.set_ylim(lat[0], lat[-1]); x.tick_params(length=2.5, width=0.5, labelsize=8.5)
    ax[0].set_title("(a) Mapping model − numerical model, peak"); ax[1].set_title(f"(b) The same, with the borders of the patches of cells that share their 8 nearest control points ({len(K['sets'])} patches)\ncircles: the 30 control points", fontsize=10.5)
    fig.subplots_adjust(left=0.04, right=0.99, top=0.84, bottom=0.2, wspace=0.04)
    cb = fig.colorbar(im, cax=fig.add_axes([0.3, 0.09, 0.4, 0.028]), orientation="horizontal", extend="both"); cb.set_label("difference of the peak (m): depth on land, level on water; colour scale as in Fig. 4 of Bao et al. (2025)", fontsize=9.3, labelpad=2); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)
    r = res["water outside the area the control points surround"]
    fig.suptitle(f"{a.storm}: the straight borders in the difference are the borders between sets of nearest control points\n"
                 f"Water outside the area the control points surround: step between neighbouring blocks (400 m), median {r[0]:.2f} m across a border (one in ten above {r[2]:.2f} m), {r[1]:.4f} m inside a patch", fontsize=12, y=0.985, va="top", linespacing=1.3)
    fig.savefig(a.out, dpi=170); plt.close(fig); print("->", a.out)


if __name__ == "__main__":
    main()
