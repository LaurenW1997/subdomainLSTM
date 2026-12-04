"""Figures of the deck on the flood map trial that belong to the mapping model of the whole grid (4 December 2026):
  trial_workflow_fitted_once_and_run_every_6_hours.png      the whole chain: what is fitted beforehand, what runs every 6 hours
  trial_mapping_models_error_against_numerical_model.png    RMSE of the peak depth against the numerical model, the mapping model
                                                            with the 8 nearest control points and with all 30: Hurricane Ida fed
                                                            with observed levels, Hurricane Francine fed with observed levels
                                                            and with the forecasts 1 to 6 h ahead
  trial_mapping_models_francine_hour_by_hour.png            Hurricane Francine hour by hour: flooded land and RMSE, both mapping
                                                            models (columns) against the numerical model
  trial_mapping_models_quiet_hours.png                      land outside the area the control points surround deeper than 0.3 m
                                                            at hours without a storm: the numerical model and the mapping models
Input : deliverables/35_floodmap/as_in_the_paper_*_whole_grid[_all_30_control_points]_metrics.csv (p2m_paper_format.py),
        deliverables/35_floodmap/trial_mapping_models_quiet_forecast_times.csv (quiet_days.csv of p2m_quiet_day_trial.py),
        deliverables/35_floodmap/trial_mapping_models_francine_hour_by_hour.csv, trial_mapping_models_quiet_hours_of_the_numerical_model.csv
        (hourly_francine.csv and quiet_hours.csv of p2m_quiet_day_hourly_check.py)
Output: deliverables/38_floodmap_trial/
Usage : python scripts/report/floodmap_whole_grid_figs.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from floodmap_trial_figs import INK, MAPPING, MARSH, O, S, arrow, box, plt

C8, C30, NM = "#2166ac", "#c8452f", "#111111"; N8, N30 = "8 nearest control points", "all 30 control points"
IN, OUT = "inside the area the control points surround", "outside the area the control points surround"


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


def both(storm):
    a = pd.read_csv(S / f"as_in_the_paper_{storm}_whole_grid_metrics.csv").assign(model=N8); b = pd.read_csv(S / f"as_in_the_paper_{storm}_whole_grid_all_30_control_points_metrics.csv").assign(model=N30); d = pd.concat([a, b]); return d[d.cells == "cells with a mapping model"]


def errors() -> None:
    fr, ida = both("francine_lstm_forecasts"), both("ida_observed_levels"); G = [("land " + IN, "Land inside the area\nthe control points surround"), ("land " + OUT, "\nLand outside it"), ("water " + IN, "\nWater inside it"), ("water " + OUT, "\nWater outside it")]
    order = ["fed with observed levels", "1-h", "2-h", "3-h", "4-h", "5-h", "6-h"]; lab = ["obs.", "1", "2", "3", "4", "5", "6"]; fig, axs = plt.subplots(1, 5, figsize=(15.6, 4.6), gridspec_kw={"width_ratios": [1.25, 1, 1, 1, 1]})
    ax = axs[0]; x = np.arange(4)
    for k, (nm, col) in enumerate(((N8, C8), (N30, C30))):
        v = [float(ida[(ida.group == g) & (ida.model == nm)].rmse_m.iloc[0]) for g, _ in G]; ax.bar(x + (k - 0.5) * 0.36, v, 0.34, color=col)
        for xi, vi in zip(x, v):
            ax.text(xi + (k - 0.5) * 0.36, vi + 0.006, f"{vi:.2f}", ha="center", va="bottom", fontsize=10.5, color=INK)
    ax.set_xticks(x); ax.set_xticklabels(["land\ninside", "land\noutside", "water\ninside", "water\noutside"], fontsize=11.5); ax.set_title("Hurricane Ida,\nfed with observed levels", fontsize=12.5, loc="left"); ax.set_ylabel("RMSE of the peak against the numerical model (m)", fontsize=12)
    for ax, (g, title) in zip(axs[1:], G):
        for nm, col in ((N8, C8), (N30, C30)):
            d = fr[(fr.group == g) & (fr.model == nm)].set_index("input").rmse_m.reindex(order); ax.plot(range(1, 7), d.values[1:], "-o", color=col, lw=2, ms=5, label=nm); ax.plot([0], d.values[:1], "o", color=col, ms=7, mfc="white", mew=1.8)
        ax.set_xticks(range(7)); ax.set_xticklabels(lab, fontsize=11.5); ax.set_title(title, fontsize=12.5, loc="left")
    for a_ in axs:
        a_.set_ylim(0, 0.46); a_.spines[["top", "right"]].set_visible(False); a_.grid(axis="y", color="#dddddd", lw=0.7); a_.set_axisbelow(True); a_.tick_params(length=3)
    for a_ in axs[2:]:
        a_.set_yticklabels([])
    axs[1].set_ylabel("Hurricane Francine: RMSE of the peak (m)", fontsize=12); axs[1].legend(frameon=False, fontsize=11.5, loc="lower left"); fig.tight_layout(w_pad=1.3)
    fig.text(0.62, 0.0, "Hurricane Francine: mapping model fed with the observed levels (obs.) or with the forecast this many hours ahead", ha="center", va="top", fontsize=12); fig.savefig(O / "trial_mapping_models_error_against_numerical_model.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


def hourly() -> None:
    R = pd.read_csv(S / "trial_mapping_models_francine_hour_by_hour.csv"); fig, axs = plt.subplots(3, 2, figsize=(13.2, 8.3), sharex=True); OB, F6 = "observed levels", "forecasts 6 h ahead"
    for c, (nm, col) in enumerate(((N8, C8), (N30, C30))):
        g = R[R.mapping_model == nm]; o = g[g.inputs == OB].set_index("hours_from_landfall"); f = g[g.inputs == F6].set_index("hours_from_landfall")
        for r, (q, what) in enumerate((("inside", "inside the area"), ("outside", "outside the area"))):
            ax = axs[r, c]; ax.plot(o.index, o[f"{q}_numerical_model_deeper_than_0.3_m_km2"], color=NM, lw=2, label="numerical model"); ax.plot(o.index, o[f"{q}_mapping_model_deeper_than_0.3_m_km2"], color=col, lw=2, label="mapping model fed with observed levels")
            ax.plot(f.index, f[f"{q}_mapping_model_deeper_than_0.3_m_km2"], color=col, lw=1.6, ls=(0, (4, 2)), label="mapping model fed with the forecasts 6 h ahead"); ax.set_ylabel(f"land deeper than 0.3 m,\n{what} (km$^2$)", fontsize=11.5); ax.set_ylim(0, 3900)
        ax = axs[2, c]
        for q, ls, what in (("inside", "-", "inside"), ("outside", (0, (1, 1.5)), "outside")):
            ax.plot(o.index, o[f"{q}_rmse_m"], color=col, lw=2, ls=ls, label=f"{what}, fed with observed levels")
        ax.set_ylim(0, 0.36); ax.set_ylabel("RMSE of the depth against\nthe numerical model (m)", fontsize=11.5); ax.set_xlabel("hours from the landfall of Hurricane Francine (11 September 2024 22 UTC)"); axs[0, c].set_title(("Mapping model with the " if c == 0 else "Mapping model with ") + nm, fontsize=14, loc="left")
        ax.legend(frameon=False, fontsize=11, loc="upper left", ncol=2); axs[0, c].legend(frameon=False, fontsize=10.5, loc="upper left")
    for ax in axs.ravel():
        ax.axvline(0, color="#999999", lw=0.8); ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#dddddd", lw=0.7); ax.set_axisbelow(True); ax.set_xlim(-114, 120); ax.set_xticks(range(-96, 121, 24))
    fig.tight_layout(h_pad=0.8, w_pad=1.5); fig.savefig(O / "trial_mapping_models_francine_hour_by_hour.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


def quiet() -> None:
    H = pd.read_csv(S / "trial_mapping_models_quiet_hours_of_the_numerical_model.csv"); D = pd.read_csv(S / "trial_mapping_models_quiet_forecast_times.csv"); col = "outside_numerical_model_deeper_than_0.3_m_km2"; H = H.sort_values(col).reset_index(drop=True)
    def short(t):
        if t.startswith("operational run "):
            d = pd.Timestamp(t.split()[2].rstrip(",")) + pd.Timedelta(hours=36); return f"operational forecast, {d.day} {d:%B %Y}"
        return {"Hurricane Ida hindcast, first hour of the window": "Ida hindcast, 5 days before landfall", "Hurricane Ida hindcast, 24 h later": "Ida hindcast, 4 days before landfall", "run without a storm (drought river), hour 100": "run without storm and rainfall",
                "Hurricane Francine run, 5 days before landfall": "Francine run, 5 days before landfall", "Hurricane Francine run, 2 days before landfall": "Francine run, 2 days before landfall"}[t]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(13.2, 4.9), gridspec_kw={"width_ratios": [1.15, 1]}); y = np.arange(len(H)); ax.barh(y, H[col], color="#8c8c8c", height=0.62)
    for yi, v in zip(y, H[col]):
        ax.text(v + 30, yi, f"{v:,.0f}", va="center", fontsize=10.5, color=INK)
    lab = [short(t) for t in H.numerical_model]
    ax.set_yticks(y); ax.set_yticklabels(lab, fontsize=10.5); ax.set_xlabel("land outside the area the control points surround deeper than 0.3 m (km$^2$)"); ax.set_title("Numerical model at hours without a storm", fontsize=13.5, loc="left"); ax.set_xlim(0, 3400)
    V = [(N8, "nothing added", C8, 0.45), (N8, "as it is", C8, 1.0), (N30, "nothing added", C30, 0.45), (N30, "as it is", C30, 1.0)]; names = ["8 nearest,\nnothing added", "8 nearest,\n0.35 m added", "all 30,\nnothing added", "all 30,\n0.35 m added"]
    for k, (nm, vn, c, al) in enumerate(V):
        v = D[(D.mapping_model == nm) & (D.inputs == vn)]["outside_deeper_than_0.3_m_km2"]; bx.bar(k, v.median(), 0.62, color=c, alpha=al); bx.plot([k, k], [v.min(), v.max()], color=INK, lw=1.3); bx.scatter(np.full(len(v), k) + np.linspace(-0.2, 0.2, len(v)), np.sort(v.values), s=9, color=INK, zorder=3); bx.text(k + 0.36, v.median(), f"{v.median():,.0f}", va="center", fontsize=11, color=INK)
    bx.set_xticks(range(4)); bx.set_xticklabels(names, fontsize=11); bx.set_xlim(-0.6, 3.9); bx.set_ylim(0, 3400); bx.set_ylabel("the same land deeper than 0.3 m (km$^2$)"); bx.set_title(f"Mapping model, {D.valid_utc.nunique()} forecast times without a storm\n(14 November to 4 December 2026): median, range, each time", fontsize=13.5, loc="left")
    for a_ in (ax, bx):
        a_.spines[["top", "right"]].set_visible(False); a_.tick_params(length=3)
    fig.tight_layout(w_pad=2); fig.savefig(O / "trial_mapping_models_quiet_hours.png", dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)


if __name__ == "__main__":
    workflow(); errors(); hourly(); quiet(); print("->", O)
