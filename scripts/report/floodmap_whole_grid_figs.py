"""Figures of the deck on the flood map trial that belong to the mapping model of the whole grid (every cell with all 30
control points; 4 December 2026):
  trial_workflow_fitted_once_and_run_every_6_hours.png   the whole chain: what is fitted beforehand, what runs every 6 hours
  trial_mapping_model_francine_hour_by_hour.png          Hurricane Francine hour by hour: flooded land and RMSE of the depth,
                                                         the mapping model against the numerical model
  trial_mapping_model_quiet_hours.png                    land outside the area the control points surround deeper than 0.3 m
                                                         at hours without a storm: the numerical model and the mapping model
  trial_where_each_is_used_whole_grid.png                 what the map is made of on the whole grid (scheduled from the forecast
                                                         of 5 December 2026 00 UTC): marsh half, mapping model, floodway, water
Input : data/p2m_leveed_areas_check_v1/source_400m_whole_grid_without_mask.npz (the variable source of a map of the whole grid,
        per 400 m block; from sv7 floodmap_trial/check_no_leveed_mask_v1), fields_400m_for_figure.npz (leveed areas),
        deliverables/35_floodmap/trial_mapping_models_quiet_forecast_times.csv (quiet_days.csv of p2m_quiet_day_trial.py),
        deliverables/35_floodmap/trial_mapping_models_francine_hour_by_hour.csv, trial_mapping_models_quiet_hours_of_the_numerical_model.csv
        (hourly_francine.csv and quiet_hours.csv of p2m_quiet_day_hourly_check.py; the rows of the mapping model with all 30 control points)
Output: deliverables/38_floodmap_trial/
Usage : python scripts/report/floodmap_whole_grid_figs.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from floodmap_trial_figs import DATA, DRY, INK, MAPPING, MARSH, O, S, WATER, arrow, box, plt

C30, NM = "#c8452f", "#111111"; N30 = "all 30 control points"


def fitted(ax, x, y, w, h, head, lines):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc="#f6f6f3", ec=INK, lw=1.1, ls=(0, (4, 3)))); ax.text(x + w / 2, y + h - 0.22, head, ha="center", va="top", fontsize=13, fontweight="bold", color=INK)
    ax.text(x + w / 2, y + h - 0.62, "\n".join(lines), ha="center", va="top", fontsize=11.5, color=INK, linespacing=1.35)


def dashed(ax, p, q):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=13, lw=1.1, color=INK, ls=(0, (4, 3)), shrinkA=2, shrinkB=2))


def workflow() -> None:
    fig, ax = plt.subplots(figsize=(13.2, 7.3)); ax.set_xlim(0, 13.2); ax.set_ylim(-0.6, 6.7); ax.axis("off")
    box(ax, 0.1, 2.55, 2.35, 1.75, "Gauges", ["readings in real time,", "checked for spikes", "and jumps"]); box(ax, 2.95, 2.55, 2.75, 1.75, "Water-level model", ["level at every gauge,", "1 to 6 h ahead", "(mean of five LSTMs)"])
    box(ax, 6.2, 3.6, 4.25, 1.4, "Marsh half", ["146 gauges and the wind \u2192 level of", "the marsh; minus the ground \u2192 depth"], edge=MARSH, face="#edf3fb", lw=1.8)
    box(ax, 6.2, 1.1, 4.25, 2.3, "Mapping model", ["30 control points, moved to the level", "zero of the numerical model, + 0.35 m", "\u2192 depth of every 100 m cell, and the", "level on the water (tied to the gauges)"], edge=MAPPING, face="#fdf0e6", lw=1.8)
    box(ax, 10.95, 2.55, 2.15, 1.75, "Flood map", ["depth on land,", "level on the water,", "1 to 6 h ahead"])
    arrow(ax, (2.48, 3.42), (2.92, 3.42)); arrow(ax, (5.73, 3.6), (6.17, 4.2)); arrow(ax, (5.73, 3.25), (6.17, 2.4)); arrow(ax, (10.48, 4.2), (10.92, 3.65)); arrow(ax, (10.48, 2.4), (10.92, 3.2))
    fitted(ax, 2.55, 5.25, 3.55, 1.3, "Fitted on the records of the gauges", ["hourly levels, wind, rainfall and river", "discharge of 2010 to 2023"])
    fitted(ax, 6.2, 5.25, 4.25, 1.3, "Fitted on observations of the marsh", ["330 marsh gauges (CRMS), 2016 to 2023;", "ground: the surveyed marsh surface"])
    fitted(ax, 6.2, -0.55, 4.25, 1.3, "Fitted on the numerical model", ["56 runs, 5,946 hours: scenarios of Hurricane Ida,", "operational forecasts of 2026, Hurricane Francine"])
    dashed(ax, (4.33, 5.22), (4.33, 4.33)); dashed(ax, (8.33, 5.22), (8.33, 5.03)); dashed(ax, (8.33, 0.78), (8.33, 1.08))
    ax.text(0.1, 1.55, "Solid: runs every 6 hours, unattended.\nDashed: fitted once, beforehand.", fontsize=12.5, color=INK, va="center", linespacing=1.5)
    ax.text(0.1, 0.25, "Not in the map: the inside of the leveed areas.\nAtchafalaya floodway south of 30.0\u00b0N:\nlevel of its own gauges.", fontsize=12, color=INK, va="center", linespacing=1.45)
    fig.savefig(O / "trial_workflow_fitted_once_and_run_every_6_hours.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


def hourly() -> None:
    R = pd.read_csv(S / "trial_mapping_models_francine_hour_by_hour.csv"); R = R[R.mapping_model == N30]; o = R[R.inputs == "observed levels"].set_index("hours_from_landfall"); f = R[R.inputs == "forecasts 6 h ahead"].set_index("hours_from_landfall")
    fig, axs = plt.subplots(1, 3, figsize=(15.6, 4.7))
    for ax, (q, what) in zip(axs, (("inside", "inside the area the control points surround"), ("outside", "outside it"))):
        ax.plot(o.index, o[f"{q}_numerical_model_deeper_than_0.3_m_km2"], color=NM, lw=2, label="numerical model"); ax.plot(o.index, o[f"{q}_mapping_model_deeper_than_0.3_m_km2"], color=C30, lw=2, label="mapping model fed with observed levels")
        ax.plot(f.index, f[f"{q}_mapping_model_deeper_than_0.3_m_km2"], color=C30, lw=1.6, ls=(0, (4, 2)), label="mapping model fed with the forecasts 6 h ahead"); ax.set_ylim(0, 4700); ax.set_title(f"Land deeper than 0.3 m (km$^2$),\n{what}", fontsize=13, loc="left")
    axs[0].legend(frameon=False, fontsize=10.5, loc="upper left"); ax = axs[2]
    for q, ls, what in (("inside", "-", "inside the area"), ("outside", (0, (1, 1.5)), "outside it")):
        ax.plot(o.index, o[f"{q}_rmse_m"], color=C30, lw=2, ls=ls, label=f"{what}, fed with observed levels"); ax.plot(f.index, f[f"{q}_rmse_m"], color="#8c8c8c", lw=1.3, ls=ls, label=f"{what}, fed with the forecasts 6 h ahead")
    ax.set_ylim(0, 0.4); ax.set_title("RMSE of the depth against\nthe numerical model (m)", fontsize=13, loc="left"); ax.legend(frameon=False, fontsize=10.5, loc="lower left")
    for ax in axs:
        ax.axvline(0, color="#999999", lw=0.8); ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#dddddd", lw=0.7); ax.set_axisbelow(True); ax.set_xlim(-114, 120); ax.set_xticks(range(-96, 121, 24)); ax.set_xlabel("hours from the landfall (11 September 2024 22 UTC)")
    fig.tight_layout(w_pad=1.6); fig.savefig(O / "trial_mapping_model_francine_hour_by_hour.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


def quiet() -> None:
    H = pd.read_csv(S / "trial_mapping_models_quiet_hours_of_the_numerical_model.csv"); D = pd.read_csv(S / "trial_mapping_models_quiet_forecast_times.csv"); D = D[D.mapping_model == N30]; col = "outside_numerical_model_deeper_than_0.3_m_km2"; H = H.sort_values(col).reset_index(drop=True)
    def short(t):
        if t.startswith("operational run "):
            d = pd.Timestamp(t.split()[2].rstrip(",")) + pd.Timedelta(hours=36); return f"operational forecast, {d.day} {d:%B %Y}"
        return {"Hurricane Ida hindcast, first hour of the window": "Ida hindcast, 5 days before landfall", "Hurricane Ida hindcast, 24 h later": "Ida hindcast, 4 days before landfall", "run without a storm (drought river), hour 100": "run without storm and rainfall",
                "Hurricane Francine run, 5 days before landfall": "Francine run, 5 days before landfall", "Hurricane Francine run, 2 days before landfall": "Francine run, 2 days before landfall"}[t]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(13.2, 4.9), gridspec_kw={"width_ratios": [1.5, 1]}); y = np.arange(len(H)); ax.barh(y, H[col], color="#8c8c8c", height=0.62)
    for yi, v in zip(y, H[col]):
        ax.text(v + 30, yi, f"{v:,.0f}", va="center", fontsize=10.5, color=INK)
    ax.set_yticks(y); ax.set_yticklabels([short(t) for t in H.numerical_model], fontsize=10.5); ax.set_xlabel("land outside the area the control points surround deeper than 0.3 m (km$^2$)"); ax.set_title("Numerical model at hours without a storm", fontsize=13.5, loc="left"); ax.set_xlim(0, 3400)
    for k, (vn, al) in enumerate((("nothing added", 0.45), ("as it is", 1.0))):
        v = D[D.inputs == vn]["outside_deeper_than_0.3_m_km2"]; bx.bar(k, v.median(), 0.5, color=C30, alpha=al); bx.plot([k, k], [v.min(), v.max()], color=INK, lw=1.3); bx.scatter(np.full(len(v), k) + np.linspace(-0.16, 0.16, len(v)), np.sort(v.values), s=9, color=INK, zorder=3); bx.text(k + 0.3, v.median(), f"{v.median():,.0f}", va="center", fontsize=11, color=INK)
    bx.set_xticks(range(2)); bx.set_xticklabels(["nothing added\nto the inputs", "0.35 m added\nto the inputs"], fontsize=11); bx.set_xlim(-0.6, 1.7); bx.set_ylim(0, 3400); bx.set_ylabel("the same land deeper than 0.3 m (km$^2$)"); bx.set_title(f"Mapping model, {D.valid_utc.nunique()} forecast times without a storm\n(14 November to 4 December 2026)", fontsize=13.5, loc="left")
    for a_ in (ax, bx):
        a_.spines[["top", "right"]].set_visible(False); a_.tick_params(length=3)
    fig.tight_layout(w_pad=2); fig.savefig(O / "trial_mapping_model_quiet_hours.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


def where_whole_grid() -> None:
    D = DATA.parent / "p2m_leveed_areas_check_v1"; z = np.load(D / "source_400m_whole_grid_without_mask.npz"); lev = np.load(D / "fields_400m_for_figure.npz")["leveed"] >= 0.5; c = np.load(DATA / "map_v3_map_coarse.npz"); cp = pd.read_csv(S / "p2m_paper_too_dry_level_offsets.csv")
    src, lat, lon = z["source"], z["lat"], z["lon"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; FW = "#7b5aa6"; k = np.select([src == 1, src == 2, src == 6, np.isin(src, (4, 5, 7))], [1.0, 2.0, 3.0, 4.0], np.nan)
    fig, ax = plt.subplots(figsize=(12.6, 5.6)); ax.set_facecolor(DRY); ax.imshow(k, extent=ext, origin="lower", cmap=ListedColormap([MARSH, MAPPING, FW, WATER]), vmin=1, vmax=4, aspect="auto", interpolation="nearest", alpha=0.9)
    ax.contour(lon, lat, lev.astype(float), levels=[0.5], colors="#444444", linewidths=0.5); ax.scatter(c["site_lon"], c["site_lat"], s=6, color="white", edgecolor=INK, linewidth=0.45, zorder=4); ax.scatter(cp.lon, cp.lat, s=42, marker="^", color=INK, zorder=5)
    ax.set_xlim(lon[0], lon[-1]); ax.set_ylim(lat[0], lat[-1]); ax.set_aspect(1 / np.cos(np.deg2rad(29.9))); ax.xaxis.set_major_formatter(lambda v, p: f"{-v:.0f}°W"); ax.yaxis.set_major_formatter(lambda v, p: f"{v:.1f}°N"); ax.tick_params(labelsize=11, length=3)
    ax.legend(handles=[Patch(fc=MARSH, alpha=0.9, label="water level fitted on observations (11,796 km$^2$)"), Patch(fc=MAPPING, alpha=0.9, label="mapping model after Bao et al. (2025) (28,954 km$^2$)"), Patch(fc=FW, alpha=0.9, label="Atchafalaya floodway: level of its gauges (652 km$^2$)"),
                       Patch(fc=WATER, label="water with a water level (62,707 km$^2$)"), Patch(fc=DRY, ec="0.6", label="no map: land without a mapping model, sea beyond the 200 m isobath"), Line2D([], [], color="#444444", lw=0.8, label="outline of the leveed areas (drawn like the land around)"),
                       Line2D([], [], marker="o", ls="", mfc="white", mec=INK, mew=0.6, ms=4.5, label="marsh gauge (CRMS), 330"), Line2D([], [], marker="^", ls="", color=INK, ms=7, label="control point of the mapping model, 30")],
              loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False, fontsize=10.5, handletextpad=0.5)
    fig.savefig(O / "trial_where_each_is_used_whole_grid.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


if __name__ == "__main__":
    workflow(); hourly(); quiet(); where_whole_grid(); print("->", O)
