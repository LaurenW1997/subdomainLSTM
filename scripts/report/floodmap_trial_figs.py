"""Figures for the deck on the flood map trial (slides_floodmap_trial.py): the chain, where each mapping is used, and the error
of the water-level forecast behind the maps.

Input : data/p2m_combined/fields_for_slides_program_in_use.npz (where each mapping is used and two maps, from floodmap.nc of the
        program in use), data/p2m_combined/map_v3_map_coarse.npz (land, water, marsh gauges), deliverables/35_floodmap/
        p2m_paper_too_dry_level_offsets.csv (control points), floodmap_trial_backfill_forecast_scores.csv and
        floodmap_trial_scheduled_forecast_scores.csv (floodmap_score_summary.py)
Output: deliverables/38_floodmap_trial/ trial_chain.png, trial_where_each_is_used.png, trial_forecast_rmse_by_lead.png,
        trial_francine_three_maps.png, trial_two_days.png
Usage : python floodmap_trial_figs.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch

REPO = Path(__file__).resolve().parents[2]
S = REPO / "deliverables" / "35_floodmap"; O = REPO / "deliverables" / "38_floodmap_trial"; DATA = REPO / "data" / "p2m_combined"
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 13, "mathtext.fontset": "stix"})
INK, MARSH, MAPPING, LEVEED, DRY, WATER = "#1a1a1a", "#2f6fb5", "#d2691e", "#8f8f89", "#f5f4f0", "#dfe6ee"


def box(ax, x, y, w, h, head, lines, edge=INK, face="white", lw=1.4):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=face, ec=edge, lw=lw)); ax.text(x + w / 2, y + h - 0.3, head, ha="center", va="top", fontsize=14.5, fontweight="bold", color=INK)
    ax.text(x + w / 2, y + h - 0.78, "\n".join(lines), ha="center", va="top", fontsize=12.5, color=INK, linespacing=1.45)


def arrow(ax, p, q):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=16, lw=1.5, color=INK, shrinkA=2, shrinkB=2))


def chain() -> None:
    fig, ax = plt.subplots(figsize=(13.2, 4.3)); ax.set_xlim(0, 13.2); ax.set_ylim(0, 4.3); ax.axis("off")
    box(ax, 0.1, 1.25, 2.55, 1.8, "Gauges", ["water level observed", "in real time"]); box(ax, 3.15, 1.25, 2.75, 1.8, "Water-level model", ["mean of five LSTMs:", "level at every gauge,", "1 to 6 h ahead"])
    box(ax, 6.5, 2.3, 3.75, 1.85, "Near the marsh gauges", ["water level fitted on the", "observations of 2016 to 2023,", "minus the ground of the grid"], edge=MARSH, face="#edf3fb", lw=1.8)
    box(ax, 6.5, 0.15, 3.75, 1.85, "Elsewhere", ["mapping model after Bao et al.", "(2025), trained on runs of", "the numerical model"], edge=MAPPING, face="#fdf0e6", lw=1.8)
    box(ax, 10.85, 1.25, 2.25, 1.8, "Flood map", ["water depth on land,", "100 m grid,", "1 to 6 h ahead"])
    arrow(ax, (2.68, 2.15), (3.12, 2.15)); arrow(ax, (5.93, 2.35), (6.47, 3.1)); arrow(ax, (5.93, 1.95), (6.47, 1.2)); arrow(ax, (10.28, 3.1), (10.82, 2.4)); arrow(ax, (10.28, 1.2), (10.82, 1.9))
    fig.savefig(O / "trial_chain.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


def where() -> None:
    z = np.load(DATA / "fields_for_slides_program_in_use.npz"); c = np.load(DATA / "map_v3_map_coarse.npz"); lat, lon = z["lat"], z["lon"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; water = c["water_frac"] >= 0.5; cp = pd.read_csv(S / "p2m_paper_too_dry_level_offsets.csv")
    k = np.where(z["source_marsh"] >= 0.5, 1.0, np.where(z["source_mapping"] >= 0.5, 2.0, np.where(z["source_leveed"] >= 0.5, 3.0, np.nan))); fig, ax = plt.subplots(figsize=(12.6, 5.3)); a2 = lambda q: f"{q.sum() * 0.16:,.0f} km$^2$"
    ax.imshow(np.where(water, 1.0, 0.0), extent=ext, origin="lower", cmap=ListedColormap([DRY, WATER]), vmin=0, vmax=1, aspect="auto", interpolation="nearest")
    ax.imshow(np.where(water, np.nan, k), extent=ext, origin="lower", cmap=ListedColormap([MARSH, MAPPING, LEVEED]), vmin=1, vmax=3, aspect="auto", interpolation="nearest", alpha=0.85)
    ax.scatter(c["site_lon"], c["site_lat"], s=7, color="white", edgecolor=INK, linewidth=0.5, zorder=4); ax.scatter(cp.lon, cp.lat, s=46, marker="^", color=INK, zorder=5)
    ax.set_xlim(-94.1, -88.4); ax.set_ylim(28.85, 30.75); ax.set_aspect(1 / np.cos(np.deg2rad(29.7))); ax.xaxis.set_major_formatter(lambda v, p: f"{-v:.0f}°W"); ax.yaxis.set_major_formatter(lambda v, p: f"{v:.1f}°N"); ax.tick_params(labelsize=11, length=3)
    ax.legend(handles=[Patch(fc=MARSH, alpha=0.85, label=f"water level fitted on observations ({a2(z['source_marsh'])})"), Patch(fc=MAPPING, alpha=0.85, label=f"mapping model after Bao et al. (2025) ({a2(z['source_mapping'])})"),
                       Patch(fc=LEVEED, alpha=0.85, label=f"inside a leveed area: no map ({a2(z['source_leveed'])})"), Patch(fc=DRY, ec="0.6", label="no map"),
                       Line2D([], [], marker="o", ls="", mfc="white", mec=INK, mew=0.6, ms=4.5, label="marsh gauge (CRMS), 330"), Line2D([], [], marker="^", ls="", color=INK, ms=7, label="control point of the mapping model, 30")],
              loc="lower left", frameon=True, framealpha=0.95, edgecolor="none", fontsize=11, handletextpad=0.5)
    fig.savefig(O / "trial_where_each_is_used.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


def rmse() -> None:
    t = pd.concat([pd.read_csv(S / "floodmap_trial_backfill_forecast_scores.csv"), pd.read_csv(S / "floodmap_trial_scheduled_forecast_scores.csv")]); n = t.forecast_time_utc.nunique(); fig, ax = plt.subplots(figsize=(6.2, 4.1))
    for g, col, lab in (("control points of the mapping model", MAPPING, "30 control points of the mapping model"), ("gauges of the marsh half", MARSH, "146 gauges behind the marsh level")):
        x = t[t.stations == g].groupby("lead_h").rmse_cm; m = x.mean(); ax.fill_between(m.index, x.min(), x.max(), color=col, alpha=0.12, lw=0); ax.plot(m.index, m, "-o", color=col, lw=2, ms=5, label=lab)
    ax.set_xlabel("Hours ahead"); ax.set_ylabel("RMSE of the water-level forecast (cm)"); ax.set_xticks(range(1, 7)); ax.set_ylim(0, None); ax.grid(alpha=0.3); ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=11, loc="upper left")
    d = pd.to_datetime(t.forecast_time_utc); ax.set_title(f"{n} forecast times, {d.min().day} {d.min():%B} to {d.max().day} {d.max():%B} {d.max().year} (line: mean; band: lowest to highest)", fontsize=11, loc="left")
    fig.savefig(O / "trial_forecast_rmse_by_lead.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0, 20]


def maps(panels, name, dots=None, width=13.2, xlim=(-92.5, -88.4), ylim=(28.85, 30.6)) -> None:
    """Depth maps side by side with one colour bar; panels = [(title, field)]; dots = (lon, lat, observed depth) drawn on every map."""
    c = np.load(DATA / "map_v3_map_coarse.npz"); lat, lon = c["lat"], c["lon"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; water = c["water_frac"] >= 0.5; dcm = ListedColormap(DEPTH); dn = matplotlib.colors.BoundaryNorm(DEPTH_B, dcm.N)
    asp = 1 / np.cos(np.deg2rad(29.7)); h = (width - 1.0) / len(panels) * (ylim[1] - ylim[0]) * asp / (xlim[1] - xlim[0]) + 1.75; fig, axs = plt.subplots(1, len(panels), figsize=(width, h), squeeze=False)
    for k, (ax, (title, f)) in enumerate(zip(axs[0], panels)):
        ax.imshow(np.where(water, 1.0, 0.0), extent=ext, origin="lower", cmap=ListedColormap([DRY, WATER]), vmin=0, vmax=1, aspect="auto", interpolation="nearest")
        im = ax.imshow(np.where(~water & (np.nan_to_num(f) > DEPTH_B[0]), f, np.nan), extent=ext, origin="lower", cmap=dcm, norm=dn, aspect="auto", interpolation="nearest")
        if dots is not None:
            x, y, o = dots; ax.scatter(x, y, c=np.where(o > DEPTH_B[0], o, np.nan), cmap=dcm, norm=dn, s=17, edgecolor=INK, linewidth=0.45, zorder=5, plotnonfinite=False); ax.scatter(x[o <= DEPTH_B[0]], y[o <= DEPTH_B[0]], c=DRY, s=17, edgecolor=INK, linewidth=0.45, zorder=5)
        ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_aspect(asp); ax.set_title(title, loc="left", fontsize=13, pad=5, linespacing=1.2); ax.tick_params(labelsize=10.5, length=3); ax.set_xticks(np.arange(np.ceil(xlim[0]), xlim[1], 1)); ax.set_yticks(np.arange(29, ylim[1], 0.5))
        ax.xaxis.set_major_formatter(lambda v, p: f"{-v:.0f}°W"); ax.yaxis.set_major_formatter((lambda v, p: f"{v:.1f}°N") if k == 0 else (lambda v, p: ""))
    fig.subplots_adjust(left=0.05, right=0.995, top=0.87, bottom=0.33, wspace=0.05); cax = fig.add_axes([0.33, 0.17, 0.34, 0.04]); cb = fig.colorbar(im, cax=cax, ticks=DEPTH_B[:-1], spacing="uniform", orientation="horizontal"); cb.ax.tick_params(labelsize=11, length=2)
    cb.set_label("water depth on land (m)" + ("; dots: observed at the marsh gauges" if dots is not None else ""), fontsize=12, labelpad=3); fig.savefig(O / name, dpi=200); plt.close(fig)


def francine() -> None:
    zp = np.load(S / "p2m_level_zero_plus_0.35_ida11_operational_francine_with_input_error_coarse_francine_leads.npz"); zo = np.load(DATA / "map_v3_map_coarse.npz"); fp = zp["peak | francine_lead6"]; fo = zo["peak | from observations, inputs forecast 6 h before"]; cover = zo["cover_frac"] > 0
    a = pd.read_csv(S / "marsh_map_sites.csv"); a = a[a.field.str.startswith("the site's own fit") & a.field.str.endswith("6 h before")].dropna(subset=["storm_observed_largest_depth_m"]); lev = np.load(DATA / "fields_for_slides_program_in_use.npz")["source_leveed"] > 0      # every 400 m block that touches a leveed area is left blank, in all three maps
    maps([("Mapping model after Bao et al. (2025)", np.where(lev, np.nan, fp)), ("Marsh water level fitted on observations", np.where(lev | ~cover, np.nan, fo)), ("Both on one map", np.where(lev, np.nan, np.where(cover, fo, fp)))], "trial_francine_three_maps.png", dots=(a.lon.to_numpy(), a.lat.to_numpy(), a.storm_observed_largest_depth_m.to_numpy()))


def two_days() -> None:
    z = {**np.load(DATA / "low_water_20261201T12_ground_from_survey.npz"), "replay_20240911T18": np.load(DATA / "ground_from_survey_fields_for_figure.npz")["20240911T18_survey"]}      # both with the ground of the marsh from the surveyed gauges
    maps([("A low-water day: forecast of 1 December 2026 12 UTC, 6 h ahead", z["low_water_20261201T12"]), ("A hurricane: forecast of 11 September 2024 18 UTC, 6 h ahead\n(replay, 4 h before the landfall of Francine)", z["replay_20240911T18"])], "trial_two_days.png", width=12.6)


if __name__ == "__main__":
    O.mkdir(parents=True, exist_ok=True); chain(); where(); rmse(); francine(); two_days(); print("->", O)
