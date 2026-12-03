"""Figures for the deck on the flood map trial (slides_floodmap_trial.py): the chain, where each mapping is used, and the error
of the water-level forecast behind the maps.

Input : data/p2m_combined/fields_for_slides_program_in_use.npz (where each mapping is used and two maps, from floodmap.nc of the
        program in use), data/p2m_combined/map_v3_map_coarse.npz (land, water, marsh gauges), deliverables/35_floodmap/
        p2m_paper_too_dry_level_offsets.csv (control points), floodmap_trial_backfill_forecast_scores.csv and
        floodmap_trial_scheduled_forecast_scores.csv (floodmap_score_summary.py; the second is the copy of
        floodmap_trial/verify/summary_all_cycles.csv of the server), data/p2m_combined/floodmap_click_data.json (the data of the
        page, floodmap_click_data.py: a scheduled run with the level observed afterwards at the gauges in the water)
Output: deliverables/38_floodmap_trial/ trial_chain.png, trial_where_each_is_used.png, trial_forecast_rmse_by_lead.png,
        trial_francine_three_maps.png, trial_two_days.png, trial_scheduled_map_against_observed_levels.png;
        deliverables/35_floodmap/floodmap_page_scheduled_20261203T06_level_against_observed.csv
Usage : python floodmap_trial_figs.py [NAME ...]      (names of the functions to run; all without a name)
"""
from __future__ import annotations

import base64
import json
import sys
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
    ax.add_patch(FancyBboxPatch((0.1, 0.12), 5.8, 0.92, boxstyle="round,pad=0.02,rounding_size=0.08", fc="white", ec=INK, lw=1.1, ls=(0, (4, 3))))      # the two checks of the readings, in the scheduled runs from 3 December 2026 18 UTC
    ax.text(3.0, 0.58, "Checks of the readings (from 3 December 2026 18 UTC):\nsingle spikes removed before the model; a gauge whose level\njumps as never in 2010 to 2023 is left out of the map", ha="center", va="center", fontsize=11.5, color=INK, linespacing=1.35)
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


SHORT = {"292939089544400": "Wilkinson Bayou", "07385820": "Bayou Teche at Calumet", "07374527": "Northeast Bay Gardene", "2951190901217": "Lake Cataouatche", "8762482": "Bayou Gauche, Caillou Lake"}


def scheduled_checked(case: str = "20261203T06") -> None:
    """A scheduled map against the level observed afterwards at the gauges standing in the water: level of the 400 m block of the
    page minus the observed hourly level, 0 to 6 h ahead, one line per gauge. The observed levels are the readings of a later run."""
    d = json.loads((DATA / "floodmap_click_data.json").read_text()); c = d["cases"][case]; wb = d["water_blocks"]; pos = {int(b): p for p, b in enumerate(np.frombuffer(base64.b64decode(wb["block"]), "<u4"))}
    base = np.frombuffer(base64.b64decode(c["water"]["base_cm"]), "<i2"); dl = np.frombuffer(base64.b64decode(c["water"]["delta_2cm"]), "i1").reshape(len(base), -1); h0 = c["observed_hours"].index(0); rows = []
    for n, g in enumerate(d["water_gauges"]):
        p = pos[g["block"]]; o = c["water"]["observed"][n][h0:h0 + 7]
        if base[p] != -32768:
            rows += [{"station_id": g["id"], "name": g["name"], "control_point": bool(g["control"]), "lead_h": h, "level_of_the_map_m": round(base[p] / 100 + (dl[p, h - 1] * 0.02 if h else 0.0), 3), "observed_m": v} for h, v in enumerate(o) if v is not None]
    t = pd.DataFrame(rows); t["error_m"] = (t.level_of_the_map_m - t.observed_m).round(3); t.to_csv(S / f"floodmap_page_scheduled_{case}_level_against_observed.csv", index=False)
    r = lambda q: float(np.sqrt((q ** 2).mean())); fig, ax = plt.subplots(figsize=(6.6, 4.9)); issue = pd.Timestamp(c["issue_utc"])
    for ctl, col, lw, z in ((True, MAPPING, 1.3, 2), (False, INK, 1.1, 3)):
        s = t[t.control_point == ctl]; ng = s.station_id.nunique()
        for k, (sid, q) in enumerate(s.groupby("station_id")):
            ax.plot(q.lead_h, q.error_m, "-", color=col, lw=lw, alpha=0.75, zorder=z, label=(f"{ng} control points of the mapping model: RMSE {r(s.error_m):.2f} m" if ctl else f"{ng} other gauges: RMSE {r(s.error_m):.2f} m, mean {s.error_m.mean():+.2f} m") if k == 0 else None)
            if sid in SHORT and not ctl:
                e6 = q.error_m.iloc[-1]; ax.text(6.12, e6 + {"07374527": 0.01, "07385820": -0.012}.get(sid, 0.0), SHORT[sid], va="center", fontsize=10.5, color=INK)
    print(case, {("control points" if k else "other gauges"): (q.station_id.nunique(), len(q), round(r(q.error_m), 3), round(q.error_m.mean(), 3), round(float(q.groupby("station_id").error_m.apply(r).median()), 3)) for k, q in t.groupby("control_point")})
    ax.axhline(0, color="0.5", lw=0.8, zorder=1); ax.set_xlim(-0.15, 8.6); ax.set_xticks(range(7)); ax.set_xticklabels(["now"] + [f"+{h} h" for h in range(1, 7)]); ax.set_ylim(-0.32, 0.32); ax.set_ylabel("level of the map minus observed level (m)")
    ax.set_xlabel("Hours ahead", x=0.36); ax.grid(axis="y", alpha=0.3); ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=10.5, loc="lower left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.2)
    ax.set_title(f"Scheduled forecast of {issue.day} {issue:%B %Y %H} UTC, one line per gauge standing in the water", fontsize=11, loc="left", pad=40)
    fig.savefig(O / "trial_scheduled_map_against_observed_levels.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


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
    O.mkdir(parents=True, exist_ok=True); ALL = {f.__name__: f for f in (chain, where, rmse, francine, two_days, scheduled_checked)}
    for name in (sys.argv[1:] or list(ALL)):
        ALL[name]()
    print("->", O)
