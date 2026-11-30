"""Deck on the flood map trial: the chain that runs by itself, the models in it, and the results so far (deliverables/35_floodmap.md,
eighteenth round, sections fourteen to nineteen).

Order: the chain; the water-level model; the two mappings; where each is used; the check on Hurricane Francine; the check on
nine replayed forecast times; the water-level forecast behind the maps; the trial as it runs; what can and cannot be said.
Same style as the other decks: white background, black Times New Roman, no title page, no page numbers.
Input : deliverables/38_floodmap_trial/ (floodmap_trial_figs.py), deliverables/35_floodmap/ (tables and figures of scripts/p2m),
        deliverables/37_agu/ (diagram of the network and numbers of the water-level model, agu_figs.py)
Output: deliverables/38_floodmap_trial.pptx
Usage : python slides_floodmap_trial.py [--out FILE]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.util import Inches

from slides_figures import picture, text
from slides_partners import L, R, table

REPO = Path(__file__).resolve().parents[2]
S = REPO / "deliverables" / "35_floodmap"; T = REPO / "deliverables" / "38_floodmap_trial"; A = REPO / "deliverables" / "37_agu"
BODY = 14
MAP = "map: marsh level fitted on observations near the gauges, mapping model elsewhere"; ALONE = "mapping model alone"
WHAT = {"2024-06-20 12:00:00": "high water, no hurricane", "2024-11-10 12:00:00": "high water, no hurricane", "2024-09-11 12:00:00": "Francine, 10 h before landfall", "2024-09-11 18:00:00": "Francine, 4 h before landfall",
        "2024-09-12 00:00:00": "Francine, 2 h after landfall", "2024-11-30 12:00:00": "low water", "2025-11-28 12:00:00": "low water", "2025-01-24 12:00:00": "among the lowest days", "2025-07-15 12:00:00": "ordinary summer day"}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(REPO / "deliverables" / "38_floodmap_trial.pptx")); a = ap.parse_args()
    assert not (Path(a.out).parent / ("~$" + Path(a.out).name)).exists(), "the deck is open in PowerPoint"
    prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5); blank = prs.slide_layouts[6]

    def new(title):
        sl = prs.slides.add_slide(blank); text(sl, 0.5, 0.3, 12.3, 0.5, title, size=20, bold=True); return sl

    n = json.loads((A / "agu_numbers.json").read_text()); ty = n["test_2024_2025"]; f2 = lambda v: f"{v:.2f}"; pc = lambda v: f"{100 * v:.0f}%"; r1 = lambda v: f"{v + 1e-9:.1f}"
    fr = pd.read_csv(S / "p2m_with_observation_fit_marsh_summary.csv"); rp = pd.read_csv(S / "floodmap_trial_replays_depth_against_marsh_gauges.csv"); rp = rp[rp.lead_h == 6]
    bf = pd.read_csv(S / "floodmap_trial_backfill_forecast_scores.csv"); bm = bf.groupby(["stations", "lead_h"])[["rmse_cm", "mean_error_cm"]].mean()
    cp, mg = "control points of the mapping model", "gauges of the marsh half"

    # ---- 1 the chain
    sl = new("From the water-level forecast to a flood map: the chain now runs by itself")
    yb = picture(sl, T / "trial_chain.png", 0.5, 1.0, 12.3, 3.9)
    text(sl, 0.5, yb + 0.3, 12.3, 2.2, [
        "-  Every 6 hours the water-level model is run and a flood map for the next 1 to 6 hours is made from it, unattended, on our own server.",
        "-  Two ways turn the levels at the gauges into water depth on land. Each is used where it has something to stand on.",
        "-  Trial product for the Louisiana grid: checked against observations on the marsh; not connected to the operational system.",
    ], size=BODY)

    # ---- 2 the water-level model
    sl = new("The water-level model: the mean of five LSTM networks")
    picture(sl, A / "agu_architecture.png", 0.5, 1.05, 7.9, 5.9)
    text(sl, 8.75, 1.3, 4.1, 5.5, [
        f"-  {n['gauges']:,} gauges in three domains, hourly records since 2010 ({n['observations_all_2010_2025'] / 1e6:.0f} million observations).",
        "",
        "-  Inputs: the past 72 hours of water level, wind, rainfall and river discharge; forecast wind and rainfall for the next 6 hours.",
        "",
        "-  Output: the water level 1 to 6 hours ahead at every gauge with a live data feed (about 416).",
        "",
        f"-  Test years 2024 to 2025, {ty['gauges']} gauges: RMSE {r1(ty['rmse_all_forecasts_cm']['1'])} cm at 1 h, {r1(ty['rmse_all_forecasts_cm']['3'])} cm at 3 h, {r1(ty['rmse_all_forecasts_cm']['6'])} cm at 6 h.",
    ], size=BODY)

    # ---- 3 the two mappings
    sl = new("Two mappings from the gauges to the land")
    text(sl, 0.5, 1.05, 5.9, 0.4, "Water level of the marsh, fitted on observations", size=16, bold=True)
    text(sl, 0.5, 1.6, 5.9, 5.3, [
        "-  For each of 330 marsh gauges (CRMS): its level as a linear function of the levels at 146 gauges with real-time data, and of the wind.",
        "",
        "-  Fitted on the hourly observations of 2016 to 2023, which hold several hurricanes (Laura, Delta, Zeta and Ida among them).",
        "",
        "-  On the grid: a cell takes the level of the 4 nearest marsh gauges; depth = level minus the ground of the grid.",
        "",
        "-  No numerical model in it. The marsh gauges are not real-time, so they are targets, never inputs.",
    ], size=BODY)
    text(sl, 6.95, 1.05, 5.9, 0.4, "Mapping model after Bao et al. (2025)", size=16, bold=True)
    text(sl, 6.95, 1.6, 5.9, 5.3, [
        "-  For every 100 m land cell: its depth as a function of the level at the 8 nearest of 30 control points (gauges the numerical model follows).",
        "",
        "-  Per cell the best of three simple regressions, chosen by cross-validation.",
        "",
        "-  Trained on 5,946 hours of the numerical model: eleven runs of Hurricane Ida, operational forecasts of July to November 2026, the hindcast of Hurricane Francine.",
        "",
        "-  The numerical model lacks 0.35 m of sea level; 0.35 m is added to the levels before the mapping.",
    ], size=BODY)

    # ---- 4 where each is used
    sl = new("Where each mapping is used")
    yb = picture(sl, T / "trial_where_each_is_used.png", 0.5, 0.95, 12.3, 5.2)
    text(sl, 0.5, yb + 0.2, 12.3, 1.1, [
        "-  Within 10 km of a marsh gauge and outside the leveed areas: the level fitted on observations. Elsewhere: the mapping model, where a cell has a model.",
        "-  Land that floods by rainfall (much of the north) is mapped by the mapping model from two storms only and has not been checked.",
    ], size=BODY)

    # ---- 5 Francine
    sl = new("Check on Hurricane Francine: maps from the forecast issued 6 h before, against the marsh gauges")
    yb = picture(sl, T / "trial_francine_three_maps.png", 0.5, 0.9, 12.3, 3.6)
    g = lambda m, k, grp="all": fr[fr["map"].str.startswith(m) & (fr.gauges == grp)].iloc[0][k]; hi = "observed largest depth above 1.2 m"
    cols = [(0.5, 4.6, L), (5.2, 1.1, R), (6.4, 1.5, R), (8.0, 1.4, R), (9.5, 1.6, R), (11.2, 1.6, R)]
    head = [["Largest depth of the storm,", "map against the marsh gauges"], ["Marsh", "gauges"], ["RMSE", "(m)"], ["Correlation", ""], ["Mean error", "(m)"], ["Where above 1.2 m", "was observed (m)"]]
    rows = [[lab, f"{int(g(m, 'n'))}", f2(g(m, "largest_depth_rmse_m")), f2(g(m, "largest_depth_correlation")), f"{g(m, 'largest_depth_mean_error_m'):+.2f}", f"{g(m, 'largest_depth_mean_error_m', hi):+.2f}"]
            for lab, m in (("Mapping model after Bao et al. (2025)", "Mapping model"), ("Marsh water level fitted on observations", "Marsh water level fitted on eight"), ("Both on one map", "Both"))]
    yb = table(sl, yb + 0.15, cols, head, rows, size=13.5, step=0.34)
    text(sl, 0.5, yb + 0.2, 12.3, 1.0, [
        "-  The level fitted on observations does not put the water where Ida put it; the mapping model, trained mostly on Ida, does.",
        "-  Where the surge was highest (dark dots on the coast) every map is 0.8 to 1 m too low.",
    ], size=BODY)

    # ---- 6 replays
    sl = new("Check on nine replayed forecast times of 2024 and 2025, 6 h ahead")
    text(sl, 0.5, 0.95, 12.3, 0.6, "The marsh gauges are not real-time, so the depth of a map made today cannot be checked today. Past forecast times with observations were run through the same program instead.", size=BODY)
    cols = [(0.5, 2.1, L), (2.65, 3.0, L), (5.7, 1.2, R), (7.0, 1.45, R), (8.5, 1.3, R), (9.9, 1.45, R), (11.4, 1.4, R)]
    head = [["Forecast issued", "(UTC)"], ["Situation", ""], ["Marsh", "gauges"], ["Observed:", "with water"], ["Map:", "RMSE (m)"], ["Map:", "with water"], ["Mapping model", "alone: RMSE"]]; rows = []
    for t0, what in WHAT.items():
        m = rp[(rp.forecast_time_utc == t0) & (rp.depth_from == MAP)].iloc[0]; o = rp[(rp.forecast_time_utc == t0) & (rp.depth_from == ALONE)].iloc[0]
        rows.append([t0[:16], what, f"{int(m.marsh_gauges)}", pc(m.observed_share_with_water), f2(m.rmse_m), pc(m.map_share_with_water), f2(o.rmse_m)])
    yb = table(sl, 1.75, cols, head, rows, size=13, step=0.34)
    text(sl, 0.5, yb + 0.25, 12.3, 1.5, [
        "-  Ordinary days and high water: RMSE of the depth 0.05 to 0.22 m. The largest, 0.42 m, is the forecast issued 4 h before the landfall of Francine.",
        "-  On low-water days the marsh is mostly dry, in the observations and on the map; the mapping model alone puts water on a quarter to two thirds of the gauges.",
    ], size=BODY)

    # ---- 7 the forecast behind the maps
    sl = new("The water-level forecast behind the maps")
    picture(sl, T / "trial_forecast_rmse_by_lead.png", 0.5, 1.1, 7.0, 5.6); v = lambda grp, h, k="rmse_cm": bm.loc[(grp, h), k]
    text(sl, 7.9, 1.3, 5.0, 5.2, [
        "-  What goes into the maps can be checked a few hours later, once the forecast hours have been observed.",
        "",
        f"-  Four forecast times of 29 and 30 November 2026: RMSE at the 30 control points {v(cp, 1):.1f} cm at 1 h, {v(cp, 3):.1f} cm at 3 h, {v(cp, 6):.1f} cm at 6 h; at the 146 gauges behind the marsh level {v(mg, 1):.1f}, {v(mg, 3):.1f} and {v(mg, 6):.1f} cm.",
        "",
        f"-  At the control points the forecast is slightly low, by {-v(cp, 6, 'mean_error_cm'):.1f} cm at 6 h.",
        "",
        "-  These four were made afterwards, with the readings complete. From now on every scheduled forecast is scored 7 h 20 min after it is issued.",
    ], size=BODY)

    # ---- 8 the trial
    sl = new("The trial: every 6 hours, unattended, until 14 December")
    yb = picture(sl, T / "trial_two_days.png", 0.5, 0.95, 12.3, 4.2)
    text(sl, 0.5, yb + 0.1, 12.3, 2.3, [
        "-  At 00, 06, 12 and 18 UTC: the water-level model, then the map (depth on the 100 m grid, 1 to 6 h ahead). About 5 minutes.",
        "-  A gauge without a forecast or with an implausible level is left out and its value taken from the other gauges; the run says so.",
        "-  First unattended run (left): 29 of 30 control points and 144 of 146 gauges had a forecast; no warnings.",
        "-  Everything is kept (maps, inputs, scores), so the two weeks can be set against the marsh observations once they are published.",
    ], size=BODY)

    # ---- 9 what can be said
    sl = new("What can be said, and what cannot")
    text(sl, 0.5, 1.05, 5.9, 0.4, "Holds", size=16, bold=True)
    text(sl, 0.5, 1.6, 5.9, 5.3, [
        "-  The chain from the gauges to a map runs by itself and survives missing and bad readings.",
        "",
        "-  On the marsh, on ordinary days and at high water, the RMSE of the depth is 0.05 to 0.22 m (nine replayed forecast times).",
        "",
        "-  In Hurricane Francine, 6 h ahead, the largest depth is off by 0.46 m (RMSE over 181 marsh gauges).",
        "",
        "-  The water levels fed to the maps are forecast to a few centimetres.",
    ], size=BODY)
    text(sl, 6.95, 1.05, 5.9, 0.4, "Open", size=16, bold=True)
    text(sl, 6.95, 1.6, 5.9, 5.3, [
        "-  Where the surge is highest the map is 0.8 to 1 m too low. Few gauges report there in real time, and the numerical model is low there too.",
        "",
        "-  Only the marsh has observations. Inside the levees and on land that floods by rainfall nothing has been checked.",
        "",
        "-  The depth of today's map cannot be checked today.",
        "",
        "-  One storm not seen by the marsh fit (Francine); Louisiana only. The Texas and Galveston grids are not started.",
    ], size=BODY)

    prs.save(a.out); print("->", a.out, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
