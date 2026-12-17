"""Flood map, a trial: the mapping model (P2M) trained on different combinations of runs, each against the numerical model.

Question of the advisor (16 December 2026): does P2M perform differently when it is trained on Hurricane Ida only, on Hurricane
Francine only, or on both? The fits were made on a sample of cells (one cell of every block of 400 m of the whole grid) with the
same program and settings (every cell uses all 30 control points, assumed error of the inputs 0.12 m); only the training runs
differ. Each was compared with the numerical model by p2m_paper_format.py (fields.npz); this program puts them side by side.
  cells    'cells with a model in every training': the same cells for every training, so the numbers can be compared;
           'all cells, no model = dry': land without a model counts as dry (as the map draws it), so a training that covers
           less land pays for it
  table    RMSE, mean difference and NSE of the peak (depth on land, depth of water on water), land with a model (km2)
  figure   peak, mapping model minus numerical model, colour scale of the paper's Fig. 4; one row per case, one column per training
Input : --trainings NAME ... ; --cases TITLE=SERIES ... ; --dirs DIR ... (case by case, in each the trainings in order; the same
        case may be given several times with another series, to draw one row per input series);
        --grid grid_coarse_400m.npz; --isobath M
Output: --out PREFIX -> PREFIX.csv, PREFIX.png (--draw NAME ...: only these trainings in the figure)
Nothing is fitted, no numerical model is run.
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

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10, "axes.titlesize": 11, "axes.linewidth": 0.6})
DIV = LinearSegmentedColormap.from_list("paper", ["#7f7fff", "#ffffff", "#e0606a"]); PER = 16      # one sampled cell stands for a block of 4 x 4 cells of 100 m


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--trainings", nargs="+", required=True); ap.add_argument("--cases", nargs="+", required=True); ap.add_argument("--dirs", nargs="+", required=True)
    ap.add_argument("--series", nargs="+", help="input series for the table (default: all of the case)"); ap.add_argument("--draw", nargs="+", help="the trainings drawn in the figure (default: all); the table and the common cells always take all of them"); ap.add_argument("--grid", required=True); ap.add_argument("--isobath", type=float, default=200.0); ap.add_argument("--out", required=True)
    a = ap.parse_args(); nt, ncase = len(a.trainings), len(a.cases); assert len(a.dirs) == nt * ncase; G = np.load(a.grid); rows, F = [], []
    for c, case in enumerate(a.cases):
        title, show = case.split("="); Z = [np.load(Path(d) / "fields.npz") for d in a.dirs[c * nt:(c + 1) * nt]]; z0 = Z[0]; area = (z0["cell_share"] > 0) & (z0["area_share"] > 0); land = area & (z0["land_share"] > 0); water = area & ~land
        names = [str(x) for x in z0["names"]]; yl = z0["depth | numerical model, all land"]; has = [np.isfinite(z[f"difference | {names[0]}"]) & area for z in Z]; common = np.logical_and.reduce(has)
        for z in Z:
            assert np.array_equal(z["cell_share"], z0["cell_share"]) and np.allclose(np.nan_to_num(z["depth | numerical model, all land"]), np.nan_to_num(yl))
        for name in names:
            if a.series and name not in a.series:
                continue
            for t, z, h in zip(a.trainings, Z, has):
                d = z[f"difference | {name}"]; dry = np.where(h, d, np.where(land & np.isfinite(yl), -yl, np.nan))          # a land cell without a model is drawn dry
                for cells, dd, m0 in (("cells with a model in every training", d, common), ("all cells, no model = dry", dry, area & np.isfinite(dry))):
                    for g, m in (("entire area (land and water)", m0), ("land", m0 & land), ("water", m0 & water)):
                        e = dd[m].astype(np.float64); r = {"case": title, "input": name, "training": t, "cells": cells, "group": g, "area_km2": int(m.sum()) * PER / 100, "rmse_m": float(np.sqrt((e ** 2).mean())), "mean_difference_m": float(e.mean())}
                        if g == "land":
                            y = yl[m].astype(np.float64); r["nse"] = 1 - float((e ** 2).sum()) / float(((y - y.mean()) ** 2).sum()); r["averaged_flood_peak_numerical_model_m"] = float(y.mean()); r["averaged_flood_peak_mapping_model_m"] = float((y + e).mean())
                            r["land_with_a_model_km2"] = int((h & land).sum()) * PER / 100
                        rows.append(r)
        F.append((title, show, [np.where(h, z[f"difference | {show}"], np.nan) for z, h in zip(Z, has)], z0["lon"], z0["lat"]))
    T = pd.DataFrame(rows).drop_duplicates(["case", "input", "training", "cells", "group"])           # a case given more than once (one row of the figure per input series) counts once
    T.to_csv(a.out + ".csv", index=False); pd.set_option("display.width", 300); pd.set_option("display.max_rows", 900)
    for cells in T.cells.unique():
        q = T[(T.cells == cells) & T.group.isin(["entire area (land and water)", "land"]) & T.input.isin(["fed with observed levels", "1-h", "3-h", "6-h"])]
        print(cells); print(q.pivot_table(index=["case", "group", "input"], columns="training", values="rmse_m", sort=False)[a.trainings].round(3).to_string())
    print(T[(T.group == "land") & (T.cells == T.cells.unique()[0])].groupby(["case", "training"], sort=False).land_with_a_model_km2.first().to_string())
    draw = a.draw or a.trainings; nd = len(draw); fig, ax = plt.subplots(ncase, nd, figsize=(5.6 * nd, 2.95 * ncase + 1.1), squeeze=False)
    for r, (title, show, D, lon, lat) in enumerate(F):
        kw = dict(origin="lower", extent=[lon[0], lon[-1], lat[0], lat[-1]], aspect=1 / np.cos(np.deg2rad(29.9)), interpolation="nearest"); fed = show if show[0].isalpha() else "fed with the forecasts of lead " + show.replace("-h", " h")
        q = T[(T.case == title) & (T.input == show) & (T.cells == "cells with a model in every training")].set_index(["training", "group"]).rmse_m
        for c, (t, d) in enumerate((t, D[a.trainings.index(t)]) for t in draw):
            x = ax[r, c]; x.set_facecolor("#f1efe8"); im = x.imshow(d, cmap=DIV, vmin=-1.5, vmax=1.5, **kw); x.contour(lon, lat, np.where(G["ocean_model_share"] > 0.5, G["ocean_depth"], 0.0), levels=[a.isobath], colors="#333333", linewidths=0.6)
            x.set_xlim(lon[0], lon[-1]); x.set_ylim(lat[0], lat[-1]); x.tick_params(length=2.5, width=0.5, labelsize=8)
            if c:
                x.set_yticklabels([])
            x.set_title((f"trained on: {t}\n" if r == 0 else "") + f"{title}, {fed}\nRMSE: entire area {q[t, 'entire area (land and water)']:.2f} m, land {q[t, 'land']:.2f} m", fontsize=10, linespacing=1.3)
    H = 2.95 * ncase + 1.1; fig.subplots_adjust(left=0.03, right=0.995, top=1 - 0.75 / H, bottom=1.0 / H, wspace=0.03, hspace=0.34)
    cb = fig.colorbar(im, cax=fig.add_axes([0.3, 0.42 / H, 0.4, 0.12 / H]), orientation="horizontal", extend="both"); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)
    cb.set_label("peak, mapping model minus numerical model (m): depth on land, level on water; colour scale as in Fig. 4 of Bao et al. (2025). Grey: no mapping model. RMSE on the cells with a model in every training.", fontsize=9, labelpad=2)
    fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")


if __name__ == "__main__":
    main()
