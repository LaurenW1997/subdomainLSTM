"""Flood map in Hurricane Francine from forecasts issued --lead h before: the mapping model after Bao et al. (2025), the marsh water
level fitted on eight years of observations, and both on one map - each against the marsh gauges (CRMS).

Columns: (1) the mapping model trained on numerical-model runs (eleven Ida runs, operational forecasts, Francine hindcast), inputs
with the sea level the numerical model lacks added back; (2) the water level of the marsh fitted on the observations of 2016-2023
(marsh_obs_variants.py), carried to the cells within 10 km of a marsh gauge outside the leveed areas, minus the ground of the grid
(marsh_map.py); (3) both: the second where it exists, the first elsewhere.
Top: largest depth of the storm days on land, dots = observed at the marsh gauges. Bottom: the same gauge by gauge. For column 2
a gauge is scored as a cell without a gauge is mapped: level from the nearest OTHER gauges, ground of the grid.
Input : deliverables/35_floodmap/ <mapping>_coarse_francine_leads.npz, <mapping>_crms.csv, marsh_map_sites.csv (marsh_map.py),
        --marsh-map map_coarse.npz of marsh_map.py
Output: deliverables/35_floodmap/p2m_with_observation_fit_marsh.png, _summary.csv, _gauges.csv
Usage : python p2m_with_observation_fit_marsh_fig.py --marsh-map data/p2m_combined/map_v3_map_coarse.npz
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.lines import Line2D

from mapping_fig import DEPTH, DEPTH_B, DRY, INK, WATER
from p2m_more_data_francine_fig import EAST, EXT, FIELDS, SPLIT, WEST

D = Path(__file__).resolve().parents[2] / "deliverables" / "35_floodmap"
MAPPING = "p2m_level_zero_plus_0.35_ida11_operational_francine_with_input_error"
OBS_GRID = "level from the nearest other sites, ground of the grid | inputs forecast 6 h before"; OBS_SITE = "the site's own fit, surveyed marsh surface | inputs forecast 6 h before"
N1 = "Mapping model after Bao et al. (2025), trained on\nnumerical-model runs; 0.35 m added back to the inputs"; N2 = "Marsh water level fitted on eight years of observations,\nminus the ground of the grid"; N3 = "Both: fitted on observations within 10 km of a marsh gauge\noutside the leveed areas, the mapping model elsewhere"


def stats(x: pd.DataFrame) -> dict:
    o, p = x.storm_observed_largest_depth_m.to_numpy(), x.storm_map_largest_depth_m.to_numpy(); e = p - o
    return {"n": len(x), "depth_hour_by_hour_rmse_median_per_gauge_m": x.rmse_depth_m.median(), "quiet_days_flooded_share_observed": x.calm_observed_flooded_share.mean(), "quiet_days_flooded_share_map": x.calm_map_flooded_share.mean(),
            "largest_depth_observed_median_m": float(np.median(o)), "largest_depth_map_median_m": float(np.median(p)), "largest_depth_mean_error_m": float(e.mean()), "largest_depth_rmse_m": float(np.sqrt((e ** 2).mean())), "largest_depth_correlation": float(np.corrcoef(o, p)[0, 1]) if len(x) > 2 else np.nan}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--marsh-map", required=True); ap.add_argument("--lead", type=int, default=6); ap.add_argument("--high", type=float, default=1.2, help="observed largest depth above which a gauge counts as in the highest surge (m)"); a = ap.parse_args(); L = a.lead; assert L == 6, "the table of the marsh gauges holds the forecast issued 6 h before only"
    need = ["storm_observed_largest_depth_m", "storm_map_largest_depth_m"]; P = pd.read_csv(D / (MAPPING + "_crms.csv")); P = P[P.field == FIELDS[L]].dropna(subset=need); A = pd.read_csv(D / "marsh_map_sites.csv"); O = A[A.field == OBS_GRID].dropna(subset=need); S = A[A.field == OBS_SITE].dropna(subset=need)
    both = sorted(set(P.station) & set(O.station)); B = pd.concat([O, P[~P.station.isin(O.station)]]); G = {N1: P, N2: O, N3: B}; rows = []
    for name, x, grp in ((N1, P[P.station.isin(both)], "gauges both have a map for"), (N2, O[O.station.isin(both)], "gauges both have a map for"), ("Marsh water level fitted on observations: the gauge's own fit on the surveyed marsh surface (best case at a gauge)", S[S.station.isin(both)], "gauges both have a map for"), (N3, B, "all gauges with a map")):
        for nm, w in (("all", np.ones(len(x), bool)), ("west of 90.8W", (x.lon < SPLIT).to_numpy()), ("east of 90.8W", (x.lon >= SPLIT).to_numpy()), (f"observed largest depth above {a.high} m", (x.storm_observed_largest_depth_m > a.high).to_numpy()), (f"observed largest depth up to {a.high} m", (x.storm_observed_largest_depth_m <= a.high).to_numpy())):
            rows.append({"map": name.replace("\n", " "), "scored_on": grp, "gauges": nm, **stats(x[w])})
    T = pd.DataFrame(rows); T.to_csv(D / "p2m_with_observation_fit_marsh_summary.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70); print(T.round(2).to_string())
    pd.concat([x.assign(map=n.replace("\n", " ")) for n, x in G.items()])[["map", "station", "lat", "lon", "rmse_depth_m", "calm_observed_flooded_share", "calm_map_flooded_share", "storm_observed_largest_depth_m", "storm_map_largest_depth_m"]].to_csv(D / "p2m_with_observation_fit_marsh_gauges.csv", index=False)

    zp = np.load(D / (MAPPING + "_coarse_francine_leads.npz")); zo = np.load(a.marsh_map); lat, lon = zp["lat"], zp["lon"]; assert np.allclose(lat, zo["lat"]) and np.allclose(lon, zo["lon"]); ext = [lon[0], lon[-1], lat[0], lat[-1]]; water = zp["water_frac"] >= 0.5
    fp = zp[f"peak | francine_lead{L}"]; fo = zo["peak | from observations, inputs forecast 6 h before"]; cover = zo["cover_frac"] > 0; F = {N1: fp, N2: np.where(cover, fo, np.nan), N3: np.where(cover, fo, fp)}; cell = 111.2 * (lat[1] - lat[0]) * 111.2 * np.cos(np.deg2rad(lat.mean())) * (lon[1] - lon[0])
    print(f"blocks of {np.sqrt(cell):.2f} km: from observations {cover.sum() * cell:.0f} km2 (blocks with any such cell); the mapping model alone has a depth above 0.1 m on {((fp > 0.1) & ~water & ~cover).sum() * cell:.0f} km2 outside them")
    dcm = ListedColormap(DEPTH); dn = BoundaryNorm(DEPTH_B, dcm.N); bcm = ListedColormap([DRY, WATER]); allg = A[A.field == OBS_SITE].dropna(subset=["storm_observed_largest_depth_m"]); top = max(max(float(x.storm_observed_largest_depth_m.max()), float(x.storm_map_largest_depth_m.max())) for x in G.values()) * 1.06
    fig = plt.figure(figsize=(16.4, 9.8)); gs = fig.add_gridspec(2, 3, height_ratios=[1.0, 1.45], left=0.045, right=0.99, top=0.875, bottom=0.14, wspace=0.11, hspace=0.07)
    for k, (n, f) in enumerate(F.items()):
        ax = fig.add_subplot(gs[0, k]); ax.imshow(np.where(water, 1.0, 0.0), extent=ext, origin="lower", cmap=bcm, vmin=0, vmax=1, aspect="auto", interpolation="nearest")
        im = ax.imshow(np.where(~water & (f > DEPTH_B[0]), f, np.nan), extent=ext, origin="lower", cmap=dcm, norm=dn, aspect="auto", interpolation="nearest"); x = G[n]; has = allg.station.isin(x.station)
        for m, mk, sz in ((allg[has], "o", 15), (allg[~has], "s", 19)):
            o = m.storm_observed_largest_depth_m; ax.scatter(m.lon, m.lat, c=np.where(o > DEPTH_B[0], o, np.nan), cmap=dcm, norm=dn, s=sz, marker=mk, edgecolor=INK, linewidth=0.4 if mk == "o" else 0.85, zorder=5, plotnonfinite=False)
            dry = m[o <= DEPTH_B[0]]; ax.scatter(dry.lon, dry.lat, c=DRY, s=sz, marker=mk, edgecolor=INK, linewidth=0.4 if mk == "o" else 0.85, zorder=5)
        ax.axvline(SPLIT, color=INK, lw=0.5, ls=(0, (4, 3)), zorder=4); ax.set_xlim(EXT[0], EXT[1]); ax.set_ylim(EXT[2], EXT[3]); ax.set_aspect(1 / np.cos(np.deg2rad(29.7))); ax.set_title(n, loc="left", fontsize=10.5, pad=4, linespacing=1.15)
        ax.set_xticks(np.arange(-92, -88, 1)); ax.set_yticks(np.arange(29, 31, 0.5)); ax.tick_params(labelsize=8.5, length=2.5); ax.xaxis.set_major_formatter(lambda v, p: f"{-v:.0f}°W"); ax.yaxis.set_major_formatter(lambda v, p: f"{v:.1f}°N"); ax.text(SPLIT - 0.03, 28.88, "90.8°W", ha="right", va="bottom", fontsize=8, color=INK)
        o, p = x.storm_observed_largest_depth_m.to_numpy(), x.storm_map_largest_depth_m.to_numpy(); w = x.lon.to_numpy() < SPLIT; q, qw, qe, qh = stats(x), stats(x[w]), stats(x[~w]), stats(x[x.storm_observed_largest_depth_m > a.high])
        bx = fig.add_subplot(gs[1, k]); bx.plot([0, top], [0, top], color="#8a8a86", lw=0.8, zorder=1); bx.scatter(o[~w], p[~w], s=24, color=EAST, edgecolor="white", linewidth=0.5, zorder=3); bx.scatter(o[w], p[w], s=24, color=WEST, edgecolor="white", linewidth=0.5, zorder=4)
        bx.set_xlim(0, top); bx.set_ylim(0, top); bx.set_aspect("equal"); bx.grid(color="#e3e3df", lw=0.5); bx.set_axisbelow(True); bx.tick_params(labelsize=8.5, length=2.5); bx.set_xlabel("observed: largest depth on the marsh (m)", fontsize=9.5)
        if k == 0:
            bx.set_ylabel("flood map: largest depth (m)", fontsize=9.5)
        bx.text(0.03, 0.975, f"largest depth, {q['n']} gauges with a map" + "\n" + f"mean error {q['largest_depth_mean_error_m']:+.2f} m; RMSE all {q['largest_depth_rmse_m']:.2f}, west {qw['largest_depth_rmse_m']:.2f}, east {qe['largest_depth_rmse_m']:.2f} m" + "\n"
                + f"correlation {q['largest_depth_correlation']:.2f}; where observed above {a.high} m ({qh['n']} gauges): mean error {qh['largest_depth_mean_error_m']:+.2f} m" + "\n" + f"depth hour by hour, RMSE, median per gauge: {q['depth_hour_by_hour_rmse_median_per_gauge_m']:.2f} m" + "\n"
                + f"share of quiet-day hours flooded: {100 * q['quiet_days_flooded_share_map']:.0f}% (observed {100 * q['quiet_days_flooded_share_observed']:.0f}%)",
                transform=bx.transAxes, va="top", ha="left", fontsize=8.6, color=INK, linespacing=1.3, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.88), zorder=6)
    cax = fig.add_axes([0.37, 0.04, 0.26, 0.012]); cb = fig.colorbar(im, cax=cax, ticks=DEPTH_B[:-1], spacing="uniform", orientation="horizontal"); cb.ax.tick_params(labelsize=8.5, length=2); cb.outline.set_linewidth(0.5); cb.set_label("largest depth (m)", fontsize=9, labelpad=2)
    fig.legend(handles=[Line2D([], [], marker="o", ls="", mfc=DEPTH[3], mec=INK, mew=0.45, ms=5, label="observed at a marsh gauge"), Line2D([], [], marker="s", ls="", mfc=DEPTH[3], mec=INK, mew=0.9, ms=5, label="observed, where this map has nothing")], loc="lower left", bbox_to_anchor=(0.045, 0.005), frameon=False, fontsize=8.8, ncol=1, handletextpad=0.3, title="maps", title_fontsize=8.8, alignment="left")
    fig.legend(handles=[Line2D([], [], marker="o", ls="", color=WEST, ms=5, label="marsh gauge west of 90.8°W"), Line2D([], [], marker="o", ls="", color=EAST, ms=5, label="marsh gauge east of 90.8°W")], loc="lower right", bbox_to_anchor=(0.98, 0.005), frameon=False, fontsize=8.8, ncol=1, handletextpad=0.3, title="gauge by gauge", title_fontsize=8.8, alignment="left")
    fig.suptitle(f"Hurricane Francine, 10 to 13 September 2024: largest depth on land from the water-level forecast issued {L} h before, against the marsh gauges" + "\n" + "In the middle column a gauge is scored as a cell without a gauge is mapped: water level from the nearest other gauges, ground of the grid",
                 x=0.012, ha="left", fontsize=11.5, y=0.985, linespacing=1.3)
    out = D / "p2m_with_observation_fit_marsh.png"; fig.savefig(out, dpi=180); plt.close(fig); print("->", out)


if __name__ == "__main__":
    main()
