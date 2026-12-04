"""Flood map, a trial: every cell of the mapping model uses all 30 control points instead of its 8 nearest.

With the 8 nearest control points the map has straight borders where the set of 8 changes. With all 30 every cell has the same
inputs and there is no border. The trial was fitted on a sample of cells (one cell of every block of 400 m of the whole grid),
with the same program, training and settings; only the number of control points per cell differs. This program puts the two
side by side against the numerical model, from the output of p2m_paper_format.py for each (fields.npz, metrics.csv):
  table   RMSE and NSE of the peak, averaged flood peak, by group (land / water, inside / outside the area the control points
          surround) and input series; the step of the difference between neighbouring sampled cells across a border between
          sets of the 8 nearest control points and away from one (water outside the area the control points surround)
  figure  maps of the difference of the peak (mapping model minus numerical model), 8 nearest | all 30, one row per case
Input : --eight DIR ..., --thirty DIR ... (one pair per case), --titles TEXT ..., --show NAME ... (the input series drawn for
        each case), --groups control_point_groups_400m.npz, --grid grid_coarse_400m.npz, --isobath M
Output: --out PREFIX -> PREFIX.csv, PREFIX_steps.csv, PREFIX.png
Usage : python p2m_all_control_points_trial.py --eight A8 B8 --thirty A30 B30 --titles "Hurricane Ida (2021)" "Hurricane Francine (2024)"
            --show "fed with observed levels" 6-h --groups FILE --grid FILE --isobath 200 --out PREFIX
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10, "axes.titlesize": 11.5, "axes.linewidth": 0.6})
DIV = LinearSegmentedColormap.from_list("paper", ["#7f7fff", "#ffffff", "#e0606a"])
CELLS = "cells with a mapping model"; PER = 16                                  # one sampled cell stands for a block of 4 x 4 cells
COLS = ["nse", "rmse_m", "mean_difference_m", "averaged_flood_peak_mapping_model_m", "above_0.5m_mapping_model_km2", "above_1.0m_mapping_model_km2"]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--eight", nargs="+", required=True); ap.add_argument("--thirty", nargs="+", required=True); ap.add_argument("--titles", nargs="+", required=True); ap.add_argument("--show", nargs="+", required=True)
    ap.add_argument("--groups", required=True); ap.add_argument("--grid", required=True); ap.add_argument("--isobath", type=float, default=200.0); ap.add_argument("--out", required=True)
    a = ap.parse_args(); n = len(a.eight); assert len(a.thirty) == n and len(a.titles) == n and len(a.show) == n
    g = np.load(a.groups)["group"]; G = np.load(a.grid); rows, steps, F = [], [], []
    for d8, d30, title, show in zip(a.eight, a.thirty, a.titles, a.show):
        M8, M30 = (pd.read_csv(Path(d) / "metrics.csv") for d in (d8, d30)); M8, M30 = M8[M8.cells == CELLS], M30[M30.cells == CELLS]
        k = ["group", "input"]; m = M8.merge(M30, on=k, suffixes=(" | 8 nearest", " | all 30")); assert len(m) == len(M8) == len(M30); assert np.allclose(m["area_km2 | 8 nearest"], m["area_km2 | all 30"]), "the two fits do not have the same cells with a model"
        o = pd.DataFrame({"case": title, "group": m.group, "input": m.input, "area_km2": m["area_km2 | 8 nearest"] * PER, "averaged_flood_peak_numerical_model_m": m["averaged_flood_peak_numerical_model_m | 8 nearest"],
                          "above_0.5m_numerical_model_km2": m["above_0.5m_numerical_model_km2 | 8 nearest"] * PER, "above_1.0m_numerical_model_km2": m["above_1.0m_numerical_model_km2 | 8 nearest"] * PER})
        for c in COLS:
            for v in ("8 nearest", "all 30"):
                o[f"{c} | {v}"] = m[f"{c} | {v}"] * (PER if c.endswith("km2") else 1)
        rows.append(o); z8, z30 = np.load(Path(d8) / "fields.npz"), np.load(Path(d30) / "fields.npz"); cell = (z8["cell_share"] > 0) & (z8["area_share"] > 0); water = cell & (z8["land_share"] == 0); out = water & (z8["hull_share"] == 0)
        for name in [str(x) for x in z8["names"]]:
            for v, z in (("8 nearest", z8), ("all 30", z30)):
                d = np.where(cell, z[f"difference | {name}"], np.nan); sx = np.abs(d[:, 1:] - d[:, :-1]); ok = out[:, 1:] & out[:, :-1] & np.isfinite(sx); cross = g[:, 1:] != g[:, :-1]
                steps.append({"case": title, "input": name, "control points of a cell": v, "across_a_border_median_m": float(np.median(sx[ok & cross])), "across_a_border_90th_percentile_m": float(np.percentile(sx[ok & cross], 90)),
                              "away_from_a_border_median_m": float(np.median(sx[ok & ~cross])), "away_from_a_border_90th_percentile_m": float(np.percentile(sx[ok & ~cross], 90)), "pairs_across_a_border": int((ok & cross).sum())})
        F.append((title, show, np.where(cell, z8[f"difference | {show}"], np.nan), np.where(cell, z30[f"difference | {show}"], np.nan), z8["lon"], z8["lat"]))
    T = pd.concat(rows, ignore_index=True); T.to_csv(a.out + ".csv", index=False); S = pd.DataFrame(steps); S.to_csv(a.out + "_steps.csv", index=False); pd.set_option("display.width", 320); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 50)
    print(T[["case", "group", "input", "area_km2", "averaged_flood_peak_numerical_model_m"] + [f"{c} | {v}" for c in ("rmse_m", "nse", "averaged_flood_peak_mapping_model_m") for v in ("8 nearest", "all 30")]].round(3).to_string(index=False)); print(S.round(4).to_string(index=False))
    fig, ax = plt.subplots(n, 2, figsize=(15.5, 4.55 * n + 1.0), squeeze=False)
    for r, (title, show, d8, d30, lon, lat) in enumerate(F):
        kw = dict(origin="lower", extent=[lon[0], lon[-1], lat[0], lat[-1]], aspect=1 / np.cos(np.deg2rad(29.9)), interpolation="nearest"); t = T[(T.case == title) & (T.input == show)].set_index("group")
        for c, (d, v) in enumerate(((d8, "8 nearest"), (d30, "all 30"))):
            x = ax[r, c]; x.set_facecolor("#f1efe8"); im = x.imshow(d, cmap=DIV, vmin=-1.5, vmax=1.5, **kw); x.contour(lon, lat, np.where(G["ocean_model_share"] > 0.5, G["ocean_depth"], 0.0), levels=[a.isobath], colors="#333333", linewidths=0.7)
            x.set_xlim(lon[0], lon[-1]); x.set_ylim(lat[0], lat[-1]); x.tick_params(length=2.5, width=0.5, labelsize=8.5)
            if c:
                x.set_yticklabels([])
            x.set_title(f"{title}, {show if show[0].isalpha() else 'fed with the forecasts of lead ' + show.replace('-h', ' h')}\n" + ("every cell uses its 8 nearest control points" if c == 0 else "every cell uses all 30 control points")
                        + f": RMSE land {t.loc['land', f'rmse_m | {v}']:.2f} m, water {t.loc['water', f'rmse_m | {v}']:.2f} m", fontsize=10.8, linespacing=1.3)
    fig.subplots_adjust(left=0.04, right=0.99, top=1 - 0.55 / (4.55 * n + 1.0), bottom=1.15 / (4.55 * n + 1.0), wspace=0.03, hspace=0.3)
    cb = fig.colorbar(im, cax=fig.add_axes([0.3, 0.45 / (4.55 * n + 1.0), 0.4, 0.13 / (4.55 * n + 1.0)]), orientation="horizontal", extend="both"); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)
    cb.set_label("peak, mapping model minus numerical model (m): depth on land, level on water; colour scale as in Fig. 4 of Bao et al. (2025); one cell of every block of 400 m", fontsize=9.3, labelpad=2)
    fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")


if __name__ == "__main__":
    main()
