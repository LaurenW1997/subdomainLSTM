"""Flood map: where a mapping model trained on Hurricane Ida alone goes wrong in Hurricane Francine, gauge by gauge.

The mapping model is fed the control-point levels of the Francine hindcast itself and compared with the depth of that hindcast at
the marsh gauges (CRMS; median of the land cells with a model around the gauge) - model against model, so the numerical model's
own error is not in it. Per gauge: the largest depth of the Francine hindcast, of the mapping (trained on the eleven Ida runs, and
on the eleven Ida runs, the operational forecasts and the Francine hindcast), of the Ida hindcast, and the distance to the control points.
Question: does the mapping put the water where Ida put it?
Input : --run francine_run_at_marsh_gauges.npz (p2m_run_at_marsh_gauges_score.py), --map-ida / --map-joint sites npz of `p2m_paper.py apply`,
        --ida-run level_at_marsh_gauges of the Ida hindcast (p2m_run_level_at_sites.py), --levels levels.npz (positions), --controls CSV (lat, lon)
Output: --out PREFIX: _gauges.csv, _regions.csv, .png
Usage : python p2m_unseen_storm_error_pattern.py --run FILE --map-ida FILE --map-joint FILE --ida-run FILE --levels FILE --controls FILE --out deliverables/35_floodmap/p2m_unseen_storm_error_pattern
"""
from __future__ import annotations

import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10.5, "axes.titlesize": 10.5, "axes.linewidth": 0.6, "mathtext.fontset": "stix"})
SPLIT, WEST, EAST = -90.8, "#c2410c", "#2f6fb5"
REGIONS = [(-94.0, -91.6, "west of 91.6°W"), (-91.6, -90.8, "91.6 to 90.8°W"), (-90.8, -90.3, "90.8 to 90.3°W"), (-90.3, -89.9, "90.3 to 89.9°W"), (-89.9, -89.0, "east of 89.9°W")]


def corr(x, y) -> float:
    return float(np.corrcoef(x, y)[0, 1])


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("run", "map-ida", "map-joint", "ida-run", "levels", "controls", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); r = np.load(a.run); st = list(r["station"]); run = r["depth_cells_with_a_model"]; m1, m3 = np.load(a.map_ida), np.load(a.map_joint); z = np.load(a.levels); site = list(z["site"]); c = pd.read_csv(a.controls)
    ida = np.load(a.ida_run); ist = list(ida["station"]); rows = []
    for k, s in enumerate(st):
        if s not in m1.files or s not in m3.files or s not in site or s not in ist or not np.isfinite(run[:, k]).all():
            continue
        la, lo = float(z["lat"][site.index(s)]), float(z["lon"][site.index(s)]); km = np.sort(np.hypot((c.lon - lo) * 111.2 * np.cos(np.deg2rad(la)), (c.lat - la) * 111.2))
        rows.append({"station": s, "lat": la, "lon": lo, "largest_depth_francine_hindcast_m": float(run[:, k].max()), "largest_depth_ida_hindcast_m": float(np.nanmax(ida["depth_land"][:, ist.index(s)])),
                     "largest_depth_mapping_trained_on_ida_m": float(m1[s].max()), "largest_depth_mapping_trained_on_ida_operational_francine_m": float(m3[s].max()), "km_to_nearest_control_point": float(km[0]), "km_to_third_nearest_control_point": float(km[2])})
    d = pd.DataFrame(rows); d["error_mapping_trained_on_ida_m"] = d.largest_depth_mapping_trained_on_ida_m - d.largest_depth_francine_hindcast_m; d["error_mapping_trained_on_ida_operational_francine_m"] = d.largest_depth_mapping_trained_on_ida_operational_francine_m - d.largest_depth_francine_hindcast_m
    d["francine_minus_ida_hindcast_m"] = d.largest_depth_francine_hindcast_m - d.largest_depth_ida_hindcast_m; d.to_csv(a.out + "_gauges.csv", index=False); R = []
    for nm, w in [("all", np.ones(len(d), bool)), ("west of 90.8°W", (d.lon < SPLIT).to_numpy()), ("east of 90.8°W", (d.lon >= SPLIT).to_numpy())] + [(f"{n}, {h}", ((d.lon >= x0) & (d.lon < x1) & ((d.lat < 29.5) if h.startswith("south") else (d.lat >= 29.5))).to_numpy()) for x0, x1, n in REGIONS for h in ("south of 29.5°N", "north of 29.5°N")]:
        y = d[w]
        if len(y) < 3:
            continue
        R.append({"gauges": nm, "n": len(y), "ida_hindcast_median_m": y.largest_depth_ida_hindcast_m.median(), "francine_hindcast_median_m": y.largest_depth_francine_hindcast_m.median(), "mapping_trained_on_ida_median_m": y.largest_depth_mapping_trained_on_ida_m.median(), "error_trained_on_ida_median_m": y.error_mapping_trained_on_ida_m.median(),
                  "mapping_trained_on_ida_operational_francine_median_m": y.largest_depth_mapping_trained_on_ida_operational_francine_m.median(), "error_trained_on_ida_operational_francine_median_m": y.error_mapping_trained_on_ida_operational_francine_m.median(), "km_to_nearest_control_point_median": y.km_to_nearest_control_point.median(), "km_to_third_nearest_control_point_median": y.km_to_third_nearest_control_point.median(),
                  "correlation_mapping_on_ida_with_francine_hindcast": corr(y.largest_depth_mapping_trained_on_ida_m, y.largest_depth_francine_hindcast_m), "correlation_mapping_on_ida_with_ida_hindcast": corr(y.largest_depth_mapping_trained_on_ida_m, y.largest_depth_ida_hindcast_m), "correlation_francine_with_ida_hindcast": corr(y.largest_depth_francine_hindcast_m, y.largest_depth_ida_hindcast_m),
                  "correlation_joint_mapping_with_francine_hindcast": corr(y.largest_depth_mapping_trained_on_ida_operational_francine_m, y.largest_depth_francine_hindcast_m), "correlation_joint_mapping_with_ida_hindcast": corr(y.largest_depth_mapping_trained_on_ida_operational_francine_m, y.largest_depth_ida_hindcast_m), "correlation_error_on_ida_with_francine_minus_ida": corr(y.error_mapping_trained_on_ida_m, y.francine_minus_ida_hindcast_m)})
    R = pd.DataFrame(R); R.to_csv(a.out + "_regions.csv", index=False); pd.set_option("display.width", 250); print(R.round(2).T.to_string())

    e = d[d.lon >= SPLIT]; fig, axs = plt.subplots(1, 3, figsize=(12.6, 4.6)); south = (e.lat < 29.5).to_numpy()
    for ax, x, y, xl, yl in ((axs[0], e.largest_depth_francine_hindcast_m, e.largest_depth_mapping_trained_on_ida_m, "Francine hindcast: largest depth (m)", "mapping trained on Ida, fed the Francine hindcast:\nlargest depth (m)"),
                             (axs[1], e.largest_depth_ida_hindcast_m, e.largest_depth_mapping_trained_on_ida_m, "Ida hindcast: largest depth (m)", "mapping trained on Ida, fed the Francine hindcast:\nlargest depth (m)"),
                             (axs[2], e.francine_minus_ida_hindcast_m, e.error_mapping_trained_on_ida_m, "largest depth, Francine hindcast minus Ida hindcast (m)", "mapping minus Francine hindcast:\nlargest depth (m)")):
        ax.scatter(x[~south], y[~south], s=26, color=EAST, edgecolor="white", linewidth=0.5, label="north of 29.5°N"); ax.scatter(x[south], y[south], s=30, color="#111111", marker="^", edgecolor="white", linewidth=0.5, label="south of 29.5°N (Terrebonne and Barataria coast)")
        ax.grid(color="#e3e3df", lw=0.5); ax.set_axisbelow(True); ax.spines[["top", "right"]].set_visible(False); ax.set_xlabel(xl); ax.set_ylabel(yl); ax.text(0.97, 0.05, f"correlation {corr(x, y):.2f}", transform=ax.transAxes, ha="right", va="bottom", fontsize=10.5, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.9))
        if ax is not axs[2]:
            top = max(x.max(), y.max()) * 1.05; ax.plot([0, top], [0, top], color="0.55", lw=0.8); ax.set_xlim(0, top); ax.set_ylim(0, top); ax.set_aspect("equal")
        else:
            ax.axhline(0, color="0.55", lw=0.8); ax.axvline(0, color="0.55", lw=0.8)
    axs[0].legend(frameon=False, fontsize=9, loc="upper left", handletextpad=0.2)
    fig.suptitle(f"A mapping model trained on Hurricane Ida alone, fed the control-point levels of the Francine hindcast, at the {len(e)} marsh gauges east of 90.8°W:\nit puts the water where Ida put it, not where Francine did", x=0.012, ha="left", fontsize=11.5, y=0.995, linespacing=1.3)
    fig.tight_layout(rect=(0, 0, 1, 0.9)); fig.savefig(a.out + ".png", dpi=170); print("->", a.out + "_gauges.csv", a.out + "_regions.csv", a.out + ".png")


if __name__ == "__main__":
    main()
