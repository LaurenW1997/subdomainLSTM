"""Flood map: where the spread of the numerical model on the marsh comes from - its water level, or the ground of the 100 m grid?

At the marsh gauges (CRMS) the largest depth of the hindcast differs from the observed one by 0.35 m from gauge to gauge, after the
mean difference is taken away (at the water-level gauges the highest level differs by 0.14 m). A gauge stands in a channel or pond
beside the marsh and the observed depth is its level minus the surveyed marsh surface; the depth of the model is that of the land
cells around the gauge, on the ground of the grid. Check, for the gauges with cells that are not land within --radius of them:
    the level of the model in that open water against the observed level, hour by hour and at the highest;
    the depth of the model on its land cells against the observed depth (as scored so far);
    the depth that the level of the model in the open water gives on the surveyed marsh surface, with the sea level the model
    lacks added (--gap, one amount per storm; default: the median difference of the highest level at these gauges).
Input : --levels levels.npz of marsh_obs_variants.py, --ida-run / --francine-run NPZ of p2m_run_level_at_sites.py
Output: --out PREFIX: _gauges.csv, _summary.csv, .png
Usage : python p2m_run_level_vs_depth_at_marsh_gauges.py --levels FILE --ida-run FILE --francine-run FILE --out deliverables/35_floodmap/marsh_level_vs_depth
"""
from __future__ import annotations

import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from marsh_obs_fit import FR_STORM, IDA_STORM

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10.5, "axes.titlesize": 10.5, "axes.linewidth": 0.6, "mathtext.fontset": "stix"})
SPLIT, WEST, EAST = -90.8, "#c2410c", "#2f6fb5"


def stat(p, o) -> dict:
    e = p - o; return {"mean_error_m": float(e.mean()), "rmse_m": float(np.sqrt((e ** 2).mean())), "spread_m": float(e.std()), "correlation": float(np.corrcoef(p, o)[0, 1])}


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("levels", "ida-run", "francine-run", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--gap-ida", type=float); ap.add_argument("--gap-francine", type=float); ap.add_argument("--min-hours", type=int, default=48); a = ap.parse_args()
    z = np.load(a.levels); site = list(z["site"]); G, S = [], []
    for storm, f, start, days, gap in (("Ida", a.ida_run, "2021-08-25 00:00", IDA_STORM, a.gap_ida), ("Francine", a.francine_run, "2024-09-06 22:00", FR_STORM, a.gap_francine)):
        key = storm.lower(); t = pd.DatetimeIndex(z[f"times_{key}"]); om, ol, g = z[f"observed_to_marsh_{key}"], z[f"observed_level_{key}"], z[f"marsh_surface_{key}"]; r = np.load(f)
        pos = pd.date_range(start, periods=r["depth_land"].shape[0], freq="h").get_indexer(t); inr = pos >= 0; pos = np.maximum(pos, 0); w = np.asarray((t >= days[0]) & (t < days[1])) & inr; rows, lws = [], []
        for k, name in enumerate(r["station"]):
            if name not in site:
                continue
            s = site.index(name); dl, lw = r["depth_land"][pos, k], r["level_water_cells"][pos, k]; o, lev = om[:, s], ol[:, s]; q = w & np.isfinite(o) & np.isfinite(lev) & np.isfinite(dl) & np.isfinite(lw)
            if q.sum() < a.min_hours:
                continue
            e = (lw - lev)[q]; rows.append({"storm": storm, "station": name, "lat": float(z["lat"][s]), "lon": float(z["lon"][s]), "hours": int(q.sum()), "cells_not_land": int(r["n_cells"][k][1]), "marsh_surface_m": float(g[s]), "ground_of_grid_minus_marsh_surface_m": float(r["ground_land"][k] - g[s]),
                                           "level_hour_by_hour_rmse_mean_removed_m": float(e.std()), "level_hour_by_hour_correlation": float(np.corrcoef(lw[q], lev[q])[0, 1]), "highest_level_observed_m": float(lev[q].max()), "highest_level_model_m": float(lw[q].max()),
                                           "largest_depth_observed_m": float(np.maximum(o[q], 0).max()), "largest_depth_model_land_cells_m": float(dl[q].max())}); lws.append(lw[q])
        d = pd.DataFrame(rows); gap = float(np.median(d.highest_level_observed_m - d.highest_level_model_m)) if gap is None else gap; d["sea_level_added_m"] = gap
        d["largest_depth_from_model_level_on_marsh_surface_m"] = [float(np.maximum(x + gap - gs, 0).max()) for x, gs in zip(lws, d.marsh_surface_m)]; d["largest_depth_model_land_cells_plus_sea_level_m"] = d.largest_depth_model_land_cells_m + gap; G.append(d)
        for nm, m in (("all", np.ones(len(d), bool)), ("west of 90.8W", (d.lon < SPLIT).to_numpy()), ("east of 90.8W", (d.lon >= SPLIT).to_numpy())):
            y = d[m]
            if len(y) < 5:
                continue
            for what, p, o in (("highest level: model in the open water beside the gauge", y.highest_level_model_m, y.highest_level_observed_m), ("largest depth: model on its land cells", y.largest_depth_model_land_cells_m, y.largest_depth_observed_m),
                               ("largest depth: level of the model in the open water, sea level added, on the surveyed marsh surface", y.largest_depth_from_model_level_on_marsh_surface_m, y.largest_depth_observed_m)):
                S.append({"storm": storm, "gauges": nm, "n": len(y), "sea_level_added_m": gap, "compared": what, **stat(p.to_numpy(), o.to_numpy()), "level_hour_by_hour_rmse_mean_removed_median_m": float(y.level_hour_by_hour_rmse_mean_removed_m.median()), "level_hour_by_hour_correlation_median": float(y.level_hour_by_hour_correlation.median())})
    G = pd.concat(G); S = pd.DataFrame(S); G.to_csv(a.out + "_gauges.csv", index=False); S.to_csv(a.out + "_summary.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 110); print(S.round(2).to_string())

    fig, axs = plt.subplots(2, 3, figsize=(12.6, 8.6)); cols = [("highest_level_model_m", "highest_level_observed_m", "Highest water level (m, NAVD88):\nmodel in the open water beside the gauge", "observed highest level (m, NAVD88)"), ("largest_depth_model_land_cells_m", "largest_depth_observed_m", "Largest depth on the marsh (m):\nmodel on its land cells", "observed largest depth (m)"),
                                                            ("largest_depth_from_model_level_on_marsh_surface_m", "largest_depth_observed_m", "Largest depth on the marsh (m): level of the model in the\nopen water, sea level added, on the surveyed marsh surface", "observed largest depth (m)")]
    for r, storm in enumerate(("Ida", "Francine")):
        d = G[G.storm == storm]; w = (d.lon < SPLIT).to_numpy()
        for c, (pk, ok, title, xl) in enumerate(cols):
            ax = axs[r, c]; p, o = d[pk].to_numpy(), d[ok].to_numpy(); top = max(p.max(), o.max()) * 1.06; lo = min(0, p.min(), o.min()); ax.plot([lo, top], [lo, top], color="0.55", lw=0.8)
            ax.scatter(o[~w], p[~w], s=26, color=EAST, edgecolor="white", linewidth=0.5, label="east of 90.8°W"); ax.scatter(o[w], p[w], s=26, color=WEST, edgecolor="white", linewidth=0.5, label="west of 90.8°W"); q = stat(p, o)
            ax.set_xlim(lo, top); ax.set_ylim(lo, top); ax.set_aspect("equal"); ax.grid(color="#e3e3df", lw=0.5); ax.set_axisbelow(True); ax.spines[["top", "right"]].set_visible(False); ax.set_xlabel(xl)
            ax.text(0.97, 0.04, f"mean error {q['mean_error_m']:+.2f} m\nRMSE {q['rmse_m']:.2f} m\nspread {q['spread_m']:.2f} m\ncorrelation {q['correlation']:.2f}", transform=ax.transAxes, ha="right", va="bottom", fontsize=9.5, linespacing=1.3, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.9))
            if r == 0:
                ax.set_title(title, loc="left", pad=6, linespacing=1.2)
            if c == 0:
                ax.set_ylabel(f"Hurricane {storm}, {len(d)} gauges" + (f"\n(sea level added in the third column: {d.sea_level_added_m.iloc[0]:.2f} m)") + "\nmodel", fontsize=10.5); ax.legend(frameon=False, fontsize=9.5, loc="upper left", handletextpad=0.2)
    fig.suptitle("Numerical model against the marsh gauges with open water of the model beside them, storm days: is the spread in the water level or in the ground of the grid?\nspread = standard deviation of model minus observed over the gauges", x=0.012, ha="left", fontsize=11.5, y=0.995, linespacing=1.3)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(a.out + ".png", dpi=170); print("->", a.out + "_gauges.csv", a.out + "_summary.csv", a.out + ".png")


if __name__ == "__main__":
    main()
