"""Flood map, the mapping model (P2M) trained on combinations of three storms: the figures and tables of the analysis.

Question of the advisor (17 December 2026): with three storms (Hurricane Ida, Hurricane Francine, Tropical Storm Bertha) to
train P2M on, what are the gains and losses of the different combinations, and where do the uncertainties come from?
The fits and the comparisons with the numerical model exist (p2m_paper_format.py, one folder per storm and training); this
program only reads them. Everything is on the cells with a model in every training, fed with the levels of the run.
  the three storms       peak depth on land in the numerical model, one map per storm
  RMSE matrix            training x storm, entire area and land; a box marks a storm that is not in the training
  by depth               the same on land, split by the peak depth of the numerical model
  table as in the paper  Table 1 of Bao et al. (2025) per storm: NSE, RMSE, averaged flood peak, flooded area above thresholds
  control points         highest level at the 30 control points in the runs of each storm (what a training has seen), and at
                         how many of them the peak of a storm lies above everything a training has seen
  spread                 largest minus smallest peak among the trainings (from p2m_training_three_storms_summary.py)
Input : --dir FOLDER (with <storm>_trained_on_<training>/fields.npz, control_point_ranges_raw.txt, inputs_bertha_own_datum.csv
        and the spread file), --table CSV of p2m_training_combinations_trial.py, --spread-table CSV
Output: --out PREFIX -> PREFIX_the_three_storms.png, _rmse_matrix.png, _rmse_by_depth.png/.csv, _table_as_in_the_paper.csv,
        _control_point_levels.png/.csv, _levels_above_the_training.csv, _spread_maps.png
Nothing is fitted, no numerical model is run.
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11, "axes.titlesize": 12, "axes.linewidth": 0.6})
PER = 16 / 100                                                # km2 a sampled cell stands for (a block of 4 x 4 cells of 100 m)
SEQ = LinearSegmentedColormap.from_list("seq", ["#f4f8fc", "#9cc3e4", "#2f6fb0", "#0b2f66"])
SPR = LinearSegmentedColormap.from_list("spr", ["#ffffff", "#e3c3e6", "#9b4fa8", "#3d1152"])
T = [("ida_only", "Ida", "I"), ("francine_only", "Francine", "F"), ("bertha_only", "Bertha", "B"), ("ida_francine", "Ida + Francine", "IF"), ("ida_bertha", "Ida + Bertha", "IB"),
     ("francine_bertha", "Francine + Bertha", "FB"), ("ida_francine_bertha", "Ida + Francine + Bertha", "IFB")]
S = [("ida", "Hurricane Ida", "I", "2021, landfall 29 August"), ("francine", "Hurricane Francine", "F", "2024, landfall 11 September"), ("bertha", "Tropical Storm Bertha", "B", "2026, landfall 22 July")]
FED = "fed with the levels of the run"
IDA11 = ["Exp2_no_wind", "Exp3_no_precipitation", "Exp4_river_only", "Exp5_Ida_base", "Exp6_absolute_base", "Exp7_wind_base", "Exp8_precipitation_base", "drought_river_storm", "drought_river_no_storm",
         "flood_river_storm", "flood_river_no_storm"]
COL = {"I": "#0072B2", "F": "#E69F00", "B": "#009E73"}; MARK = {"I": "o", "F": "s", "B": "^"}


def heat(x, M, rows, cols, boxed, vmax, title):
    x.imshow(M, cmap=SEQ, vmin=0, vmax=vmax, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            x.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=12, color="white" if M[i, j] > 0.55 * vmax else "black")
            if boxed[i][j]:
                x.add_patch(Rectangle((j - 0.46, i - 0.44), 0.92, 0.88, fill=False, lw=1.6, ec="black"))
    x.set_xticks(range(len(cols))); x.set_xticklabels(cols, fontsize=10.5); x.set_yticks(range(len(rows))); x.set_yticklabels(rows, fontsize=11); x.tick_params(length=0); x.xaxis.tick_top()
    x.set_title(title, pad=30 if "\n" in cols[0] else 22, fontsize=12)
    for s in x.spines.values():
        s.set_visible(False)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--table", required=True); ap.add_argument("--spread-table", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(); D = Path(a.dir); out = a.out
    Z = {(s, t): np.load(D / f"{s}_trained_on_{t}" / "fields.npz") for s, *_ in S for t, *_ in T}; z0 = Z["ida", "ida_only"]; lon, lat = z0["lon"], z0["lat"]
    kw = dict(origin="lower", extent=[lon[0], lon[-1], lat[0], lat[-1]], aspect=1 / np.cos(np.deg2rad(29.9)), interpolation="nearest")

    # ---- the three storms in the numerical model
    fig, ax = plt.subplots(1, 3, figsize=(13.2, 3.55)); size = {}
    for x, (s, name, _, when) in zip(ax, S):
        z = Z[s, "ida_francine_bertha"]; area = (z["cell_share"] > 0) & (z["area_share"] > 0); land = area & (z["land_share"] > 0); y = z["depth | numerical model, all land"]; ok = land & np.isfinite(y)
        size[name] = {f"land_above_{v}m_km2": float((ok & (y > v)).sum() * PER) for v in (0.1, 0.5, 1.0, 2.0)} | {"land_km2": float(ok.sum() * PER), "averaged_peak_on_land_m": float(y[ok].mean())}
        x.set_facecolor("#ffffff"); x.imshow(np.where(land, 1.0, np.nan), cmap=LinearSegmentedColormap.from_list("l", ["#ece9df", "#ece9df"]), **kw); im = x.imshow(np.where(ok & (y >= 0.1), y, np.nan), cmap=SEQ, vmin=0, vmax=2.0, **kw)
        x.set_xlim(lon[0], lon[-1]); x.set_ylim(lat[0], lat[-1]); x.tick_params(length=2.5, width=0.5, labelsize=8.5)
        x.set_title(f"{name} ({when})\nland deeper than 0.5 m: {size[name]['land_above_0.5m_km2']:,.0f} km²; deeper than 1 m: {size[name]['land_above_1.0m_km2']:,.0f} km²", fontsize=11, linespacing=1.3)
    for x in ax[1:]:
        x.set_yticklabels([])
    fig.subplots_adjust(left=0.035, right=0.995, top=0.86, bottom=0.2, wspace=0.03)
    cb = fig.colorbar(im, cax=fig.add_axes([0.3, 0.1, 0.4, 0.035]), orientation="horizontal", extend="max"); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=9, length=2)
    cb.set_label("peak water depth on land in the numerical model, landfall minus 5 days to plus 5 days (m); beige: land below 0.1 m", fontsize=10, labelpad=2)
    fig.savefig(out + "_the_three_storms.png", dpi=170); plt.close(fig); print(pd.DataFrame(size).T.round(3).to_string())

    # ---- RMSE matrix
    Q = pd.read_csv(a.table); Q = Q[(Q.cells == "cells with a model in every training") & (Q.input == FED)]; names = [n for _, n, _ in T]; storms = [n for _, n, *_ in S]
    boxed = [[sl not in tl for _, _, sl, _ in S] for _, _, tl in T]; fig, ax = plt.subplots(1, 2, figsize=(10.6, 4.9))
    for x, g, lab in zip(ax, ("entire area (land and water)", "land"), ("Entire area (land and water)", "Land")):
        q = Q[Q.group == g]; M = q.pivot_table(index="training", columns="case", values="rmse_m").loc[names, storms].to_numpy(); heat(x, M, names if g != "land" else [""] * len(names), [s.replace("Hurricane ", "").replace("Tropical Storm ", "") for s in storms], boxed, 0.65, f"{lab}, {q.area_km2.iloc[0]:,.0f} km²")
    ax[0].set_ylabel("trained on", fontsize=11); fig.subplots_adjust(left=0.2, right=0.99, top=0.84, bottom=0.1, wspace=0.06)
    fig.text(0.6, 0.03, "RMSE of the peak against the numerical model (m), mapping model fed with the levels of the run. Box: the storm is not in the training.", ha="center", fontsize=10.5)
    fig.savefig(out + "_rmse_matrix.png", dpi=170); plt.close(fig)

    # ---- on land by the peak depth of the numerical model, and the table in the form of the paper
    edges = [(-1, 0.1, "below 0.1 m"), (0.1, 0.5, "0.1 to 0.5 m"), (0.5, 1.0, "0.5 to 1 m"), (1.0, 99, "above 1 m")]; rows, tab = [], []; fig, ax = plt.subplots(1, 3, figsize=(13.2, 4.7))
    for k, (x, (s, sname, sl, _)) in enumerate(zip(ax, S)):
        zs = [Z[s, t] for t, *_ in T]; z = zs[0]; area = (z["cell_share"] > 0) & (z["area_share"] > 0); land = area & (z["land_share"] > 0); common = np.logical_and.reduce([np.isfinite(q[f"difference | {FED}"]) for q in zs]) & land
        y = z["depth | numerical model, all land"].astype(np.float64); M = np.zeros((len(T), len(edges))); cols = []
        tab.append({"case": sname, "training": "numerical model", "averaged_flood_peak_m": y[common].mean()} | {f"flooded_area_above_{v}m_km2": (common & (y > v)).sum() * PER for v in (0.1, 0.5, 1.0, 2.0)})
        for j, (lo, hi, lab) in enumerate(edges):
            m = common & (y >= lo) & (y < hi); cols.append(f"{lab}\n{m.sum() * PER:,.0f} km²")
            for i, ((t, tname, tl), q) in enumerate(zip(T, zs)):
                e = q[f"difference | {FED}"][m].astype(np.float64); M[i, j] = np.sqrt((e ** 2).mean()); rows.append({"case": sname, "training": tname, "in_the_training": sl in tl, "peak_depth_of_the_numerical_model": lab, "area_km2": m.sum() * PER, "rmse_m": M[i, j], "mean_difference_m": e.mean()})
        for (t, tname, tl), q in zip(T, zs):
            e = q[f"difference | {FED}"][common].astype(np.float64); p = y[common] + e
            tab.append({"case": sname, "training": tname, "in_the_training": sl in tl, "land_km2": common.sum() * PER, "nse": 1 - (e ** 2).sum() / ((y[common] - y[common].mean()) ** 2).sum(), "rmse_m": np.sqrt((e ** 2).mean()), "averaged_flood_peak_m": p.mean()}
                       | {f"flooded_area_above_{v}m_km2": (p > v).sum() * PER for v in (0.1, 0.5, 1.0, 2.0)})
        heat(x, M, [n for _, n, _ in T] if k == 0 else [""] * len(T), cols, [[sl not in tl] * len(edges) for _, _, tl in T], 1.2, sname)
    ax[0].set_ylabel("trained on", fontsize=11); fig.subplots_adjust(left=0.135, right=0.995, top=0.8, bottom=0.1, wspace=0.05)
    fig.text(0.56, 0.03, "RMSE of the peak depth on land (m) by the peak depth of the numerical model at the cell; cells with a model in every training. Boxes: the storm is not in the training.", ha="center", fontsize=10.5)
    fig.savefig(out + "_rmse_by_depth.png", dpi=170); plt.close(fig); pd.DataFrame(rows).to_csv(out + "_rmse_by_depth.csv", index=False); P = pd.DataFrame(tab); P.to_csv(out + "_table_as_in_the_paper.csv", index=False)
    pd.set_option("display.width", 300); print(P.round(3).to_string())

    # ---- what a training has seen at the control points
    R = pd.read_csv(io.StringIO((D / "control_point_ranges_raw.txt").read_text().split("====ERR")[0])); cp = pd.read_csv(D / "inputs_bertha_own_datum.csv", dtype={"station_id": str}); used = np.where(cp.used.to_numpy())[0]
    hi = R.pivot_table(index="control_point", columns="run", values="highest_m").loc[used]; seen = {"I": hi[IDA11].max(axis=1), "F": hi["Francine_landfall_10_days"], "B": hi["Bertha_landfall_10_days"]}
    peak = {"I": hi["Exp1_fully_coupled"], "F": hi["Francine_landfall_10_days"], "B": hi["Bertha_landfall_10_days"]}; short = lambda n: (n[:34] + "…") if len(n) > 35 else n; tidy = lambda n: n.title().replace(", Ms", ", MS").replace("Usgs", "USGS").replace("Csx", "CSX").replace(" At ", " at ").replace(" Nr ", " near ") if n.isupper() else n.replace(" nr ", " near ")
    C = pd.DataFrame({"control_point": cp.name[used].to_numpy(), "highest_in_the_11_experiments_of_ida_m": seen["I"].to_numpy(), "peak_of_the_ida_hindcast_m": peak["I"].to_numpy(), "highest_in_the_francine_run_m": seen["F"].to_numpy(),
                      "highest_in_the_bertha_run_m": seen["B"].to_numpy()}); C.to_csv(out + "_control_point_levels.csv", index=False)
    order = np.argsort(seen["I"].to_numpy()); fig, x = plt.subplots(figsize=(7.4, 7.6)); yy = np.arange(len(used))
    for l, lab in (("I", "Ida, the 11 experiments of the training"), ("F", "Francine, hindcast"), ("B", "Bertha, hindcast")):
        x.scatter(seen[l].to_numpy()[order], yy, s=38, marker=MARK[l], color=COL[l], label=lab, zorder=3, edgecolor="white", linewidth=0.5)
    x.scatter(peak["I"].to_numpy()[order], yy, s=44, marker="o", facecolor="none", edgecolor=COL["I"], linewidth=1.1, label="Ida, hindcast (not in any training)", zorder=4)
    x.set_yticks(yy); x.set_yticklabels([short(tidy(n)) for n in cp.name[used].to_numpy()[order]], fontsize=8.5); x.grid(axis="x", lw=0.4, color="#cccccc"); x.set_axisbelow(True)
    x.set_xlabel("highest level at the control point in the run, above its reference level (m)"); x.legend(loc="lower right", fontsize=9.5, frameon=True, framealpha=0.95); x.set_ylim(-0.7, len(used) - 0.3)
    for s in ("top", "right"):
        x.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(out + "_control_point_levels.png", dpi=170); plt.close(fig)
    rows = []
    for _, tname, tl in T:
        top = pd.concat([seen[l] for l in tl], axis=1).max(axis=1)
        for _, sname, sl, _ in S:
            d = (peak[sl] - top).to_numpy(); rows.append({"training": tname, "storm": sname, "in_the_training": sl in tl, "control_points": len(d), "peak_above_everything_seen_by_more_than_0.1m": int((d > 0.1).sum()), "by_more_than_0.5m": int((d > 0.5).sum()), "largest_excess_m": float(d.max()), "at": cp.name[used].to_numpy()[int(d.argmax())]})
    X = pd.DataFrame(rows); X.to_csv(out + "_levels_above_the_training.csv", index=False); print(X.round(2).to_string())

    # ---- how much the map changes with the choice of the training runs
    W = np.load(D / (Path(a.table).stem + "_spread.npz")); Sp = pd.read_csv(a.spread_table); fig, ax = plt.subplots(2, 3, figsize=(13.2, 6.6))
    for r, (st, lab) in enumerate((("all seven", "all seven trainings"), ("the four with Ida", "the four trainings that contain Ida"))):
        for c, (_, sname, *_) in enumerate(S):
            x = ax[r, c]; d = W[f"{sname} | {FED} | {st}"]; x.set_facecolor("#ece9df"); im = x.imshow(d, cmap=SPR, vmin=0, vmax=1.0, **kw); x.set_xlim(lon[0], lon[-1]); x.set_ylim(lat[0], lat[-1]); x.tick_params(length=2.5, width=0.5, labelsize=8.5)
            q = Sp[(Sp.case == sname) & (Sp.input == FED) & (Sp.set == st)].set_index("group"); e, l = q.loc["entire area (land and water)"], q.loc["land"]
            x.set_title(f"{sname}, {lab}\nmean {e.mean_m:.2f} m (land {l.mean_m:.2f} m); above 0.25 m on {e['above_0.25m_km2']:,.0f} km²", fontsize=10.5, linespacing=1.3)
            if c:
                x.set_yticklabels([])
            if r == 0:
                x.set_xticklabels([])
    fig.subplots_adjust(left=0.035, right=0.995, top=0.93, bottom=0.14, wspace=0.03, hspace=0.2)
    cb = fig.colorbar(im, cax=fig.add_axes([0.3, 0.065, 0.4, 0.02]), orientation="horizontal", extend="max"); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=9, length=2)
    cb.set_label("largest minus smallest peak among the trainings, same storm and same inputs (m); beige: no model in one of the trainings", fontsize=10, labelpad=2)
    fig.savefig(out + "_spread_maps.png", dpi=170); plt.close(fig); print("->", out + "_*.png")


if __name__ == "__main__":
    main()
