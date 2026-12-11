"""Deck on the flood map trial: the product as it runs, from the readings of the gauges to the map, and what it is worth.

Order: the chain; the whole workflow (what is fitted once, what runs every 6 hours); the water-level model; its forecasts in the
trial; the two checks of the readings; the two mappings; where each is used; a map of the product; the Atchafalaya floodway from
its own gauges; the inside of the leveed areas; the mapping model against the numerical model in the form of Bao et al. (2025)
(Hurricane Ida, Hurricane Francine, Francine hour by hour, days without a storm); the map against observations (22 replayed
forecast times on the marsh; nine storms of the training years, each left out of the marsh fit; the error at the gauges by kind
of day and type of station); the error analysis, one line per link of the chain; the page to read the map; what can and cannot
be said. Only the product as scheduled is shown (whole grid, every cell of the mapping model with all 30 control points, leveed
areas drawn); nothing on earlier fits or on what was tried.
Same style as the other decks: white background, black Times New Roman, no title page, no page numbers.
Input : deliverables/38_floodmap_trial/ (floodmap_trial_figs.py, floodmap_whole_grid_figs.py; trial_page_whole_grid.png is a
        picture of the page deliverables/35_floodmap/floodmap_click_time_series.html), deliverables/35_floodmap/ (tables and
        figures of scripts/p2m), deliverables/37_agu/ (diagram of the network and numbers of the water-level model, agu_figs.py)
Output: deliverables/38_floodmap_trial.pptx
Usage : python slides_floodmap_trial.py [--out FILE]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

from slides_figures import picture, text
from slides_partners import L, R, table

REPO = Path(__file__).resolve().parents[2]
S = REPO / "deliverables" / "35_floodmap"; T = REPO / "deliverables" / "38_floodmap_trial"; A = REPO / "deliverables" / "37_agu"
BODY = 14; C = PP_ALIGN.CENTER


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(REPO / "deliverables" / "38_floodmap_trial.pptx")); a = ap.parse_args()
    assert not (Path(a.out).parent / ("~$" + Path(a.out).name)).exists(), "the deck is open in PowerPoint"
    prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5); blank = prs.slide_layouts[6]

    def new(title):
        sl = prs.slides.add_slide(blank); text(sl, 0.5, 0.3, 12.3, 0.5, title, size=20, bold=True); return sl

    n = json.loads((A / "agu_numbers.json").read_text()); ty = n["test_2024_2025"]; f2 = lambda v: f"{v:.2f}"; pc = lambda v: f"{100 * v:.0f}%"; r1 = lambda v: f"{v + 1e-9:.1f}"; sg = lambda v: "0.00" if abs(v) < 0.005 else f"{v:+.2f}"; sg1 = lambda v: "0.0" if abs(v) < 0.05 else f"{v:+.1f}"
    CAP = "surveyed surface within 0.3 m of it, passing to the grid by 0.7 m"; gb = pd.read_csv(S / "marsh_ground_transition_replays.csv"); gb = gb[gb.ground == CAP].set_index("forecast_time_utc").hourly_rmse_m      # the 22 replayed times: depth between the gauges
    bf = pd.concat([pd.read_csv(S / "floodmap_trial_backfill_forecast_scores.csv"), pd.read_csv(S / "floodmap_trial_scheduled_forecast_scores.csv")]); nt = bf.forecast_time_utc.nunique(); bm = bf.groupby(["stations", "lead_h"])[["rmse_cm", "mean_error_cm"]].mean()
    cp, mg = "control points of the mapping model", "gauges of the marsh half"; NUM = dict(enumerate("Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen Twenty".split())); NUM.update({20 + k: f"Twenty-{NUM[k].lower()}" for k in range(1, 10)}); day = lambda t: f"{pd.Timestamp(t).day} {pd.Timestamp(t):%B}"
    v = lambda grp, h, k="rmse_cm": bm.loc[(grp, h), k]
    # the mapping model (every cell with all 30 control points) against the numerical model
    OBS = "fed with observed levels"; ENT, LND = "entire area (land and water)", "land"; AREA = "the area the control points surround"; LIN, LOUT = f"land inside {AREA}", f"land outside {AREA}"; km = lambda q: f"{q:,.0f}"; f3 = lambda q: f"{q:.3f}"; LD = [f"{k}-h" for k in range(1, 7)]
    paper = lambda storm: (lambda d: d[d.cells == "cells with a mapping model"])(pd.read_csv(S / f"as_in_the_paper_{storm}_whole_grid_all_30_control_points_shallow_water_with_a_model_metrics.csv"))
    fp, ip = paper("francine_lstm_forecasts"), paper("ida_observed_levels"); pm = lambda d, grp, inp, k="rmse_m": float(d[(d.group == grp) & (d.input == inp)][k].iloc[0]); PKN, PKM = "averaged_flood_peak_numerical_model_m", "averaged_flood_peak_mapping_model_m"
    ID = lambda grp, k="rmse_m": pm(ip, grp, OBS, k); FR = lambda grp, k="rmse_m": [pm(fp, grp, l_, k) for l_ in LD]; F3 = lambda grp: " / ".join(f2(pm(fp, grp, l_)) for l_ in ("1-h", "3-h", "6-h")); rng = lambda q: f"{f2(min(q))} to {f2(max(q))}"
    hf = pd.read_csv(S / "trial_mapping_models_francine_hour_by_hour.csv"); hf = hf[hf.mapping_model == "all 30 control points"]; qh = pd.read_csv(S / "trial_mapping_models_quiet_hours_of_the_numerical_model.csv"); HO, H6 = "observed levels", "forecasts 6 h ahead"
    qd = pd.read_csv(S / "trial_mapping_models_quiet_forecast_times.csv"); qd = qd[(qd.mapping_model == "all 30 control points") & (qd.inputs == "as it is")]

    def hr(zone, inp=HO):                            # RMSE of the depth over all hours and cells of Hurricane Francine
        d = hf[hf.inputs == inp]; return float((d[zone + "_sum_of_squares"].sum() / d[zone + "_cells"].sum()) ** 0.5)

    # ---- the chain
    sl = new("From the water-level forecast to a flood map: a chain that runs by itself")
    yb = picture(sl, T / "trial_chain.png", 0.5, 1.0, 12.3, 3.7)
    text(sl, 0.5, yb + 0.25, 12.3, 2.6, [
        "-  Every 6 hours (00, 06, 12, 18 UTC) the water-level model is run and a flood map for the next 1 to 6 hours is made from it, unattended, on our own server: depth on land and water level on the water, on the 100 m grid of the numerical model. A run takes about 4 minutes; no run of the numerical model is in it.",
        "-  Two ways turn the levels at the gauges into water on the map. Each is used where it has something to stand on.",
        "-  A gauge without a forecast or with an implausible level is left out and its value taken from the other gauges; the run says so. Everything is kept (maps, inputs, scores).",
        "-  Trial product for the Louisiana grid, scheduled until 14 December 2026; not connected to the operational system.",
    ], size=BODY)

    # ---- the whole workflow: fitted once / every 6 hours
    sl = new("The whole workflow: what is fitted once, and what runs every 6 hours")
    picture(sl, T / "trial_workflow_fitted_once_and_run_every_6_hours.png", 0.4, 1.0, 8.5, 5.9)
    text(sl, 9.1, 1.1, 3.8, 6.2, [
        "-  Fitted once, beforehand: the water-level model (records of the gauges), the level of the marsh (observations of the marsh), the mapping model (hours of the numerical model). None of them is fitted again while the product runs.",
        "",
        "-  Every 6 hours: readings, two checks of the readings, the forecast 1 to 6 h ahead, the two mappings, one map.",
        "",
        "-  The map covers the whole grid of the numerical model; the sea is cut at the 200 m isobath.",
    ], size=BODY)

    # ---- the water-level model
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

    # ---- the forecast behind the maps
    sl = new("The water-level forecast behind the maps")
    picture(sl, T / "trial_forecast_rmse_by_lead.png", 0.5, 1.1, 7.0, 5.6)
    WR = "2026-12-02 12:00:00"; RAIN = ("2026-12-04 00:00:00", "2026-12-05 00:00:00"); h6 = bf[bf.lead_h == 6].pivot(index="forecast_time_utc", columns="stations", values="rmse_cm")
    rn = h6[(h6.index >= RAIN[0]) & (h6.index <= RAIN[1])]; calm = h6[(h6.index != WR) & ~h6.index.isin(rn.index)]; w = lambda h: bf[(bf.stations == mg) & (bf.lead_h == h) & (bf.forecast_time_utc != WR) & ~bf.forecast_time_utc.isin(rn.index)].rmse_cm.mean()
    text(sl, 7.9, 1.2, 5.0, 6.0, [
        "-  What goes into the maps can be checked a few hours later, once the forecast hours have been observed. Each forecast is scored by itself, 7 h 20 min after it is issued.",
        "",
        f"-  {NUM[nt]} forecast times, {day(bf.forecast_time_utc.min())} to {day(bf.forecast_time_utc.max())} 2026: RMSE at the 30 control points {v(cp, 1):.1f} cm at 1 h, {v(cp, 3):.1f} cm at 3 h, {v(cp, 6):.1f} cm at 6 h, with no bias ({sg1(v(cp, 6, 'mean_error_cm'))} cm at 6 h). At the 146 gauges behind the marsh level {w(1):.1f}, {w(3):.1f} and {w(6):.1f} cm on the {len(calm)} forecast times outside the two cases below.",
        "",
        f"-  Rain, 4 December: rivers in Mississippi rose 1 to 2.8 m within 6 hours (Wolf River near Landon from 1.6 to 4.4 m) and the forecast followed only part of the rise. RMSE at 6 h at the gauges behind the marsh level {rn[mg].min():.0f} to {rn[mg].max():.0f} cm on {NUM[len(rn)].lower()} forecast times; at the control points, on the coast, {rn[cp].min():.0f} to {rn[cp].max():.0f} cm.",
        "",
        f"-  The upper edge of the blue band is one forecast (2 December 12 UTC) that started from a wrong reading of a river gauge, 12.7 m instead of 5.9 m: {h6.loc[WR, mg]:.0f} cm at 6 h. The checks of the readings (next slide) take such a gauge out of the map.",
    ], size=BODY)

    # ---- the two checks of the readings
    sl = new("Two checks of the readings before the map")
    text(sl, 0.5, 1.05, 5.9, 0.4, "What runs", size=16, bold=True)
    text(sl, 0.5, 1.6, 5.9, 5.6, [
        "-  Single spikes are removed before the model: a reading more than 0.5 m from both its neighbours, while those two agree.",
        "",
        "-  The jump check: a gauge is marked when, in the 72 h before the forecast time, its hourly level rose or fell within one hour by more than twice the largest rise (fall) of its own record of 2010 to 2023, and by more than 0.5 m. A marked gauge counts as missing; its value on the map comes from the other gauges.",
        "",
        "-  The map is made from the checked copy; the forecast is kept and scored as the model made it.",
        "",
        "-  Records of 2024 to 2026, 153 gauges: the rule marks 1 event, a sensor that failed in Hurricane Francine. In the 35 forecasts kept since 18 November 2026: two gauges marked, both with wrong readings; no real change marked.",
    ], size=BODY)
    text(sl, 6.95, 1.05, 5.9, 0.4, "What it costs, and what it does not catch", size=16, bold=True)
    text(sl, 6.95, 1.6, 5.9, 5.6, [
        "-  A real rise faster than twice the fastest of 14 years (a levee breach, a gate) would take the gauge out of the map for 72 hours.",
        "",
        "-  A marked gauge stays out until its jump is 72 hours old, also when the reading came back after an hour.",
        "",
        "-  Not caught: a sensor that sticks or drifts slowly, a jump across missing hours, a jump older than 72 hours.",
        "",
        "-  A gauge whose own record holds wrong readings has loose limits (two navigation locks of the Pearl River: 3.9 m in an hour).",
        "",
        "-  The four settings (twice, 0.5 m, 72 hours, limits from 2010 to 2023) are first choices: one failed sensor and two wrong readings are all they have met.",
    ], size=BODY)

    # ---- the two mappings
    sl = new("Two mappings from the gauges to the land")
    text(sl, 0.5, 1.05, 5.9, 0.4, "Water level of the marsh, fitted on observations", size=16, bold=True)
    text(sl, 0.5, 1.6, 5.9, 5.3, [
        "-  For each of 330 marsh gauges (CRMS): its level as a linear function of the levels at 146 gauges with real-time data, and of the wind.",
        "",
        "-  Fitted on the hourly observations of 2016 to 2023, which hold several hurricanes (Laura, Delta, Zeta and Ida among them).",
        "",
        "-  On the grid: a cell takes the level of the 4 nearest marsh gauges; depth = level minus the ground (the surveyed marsh surface between those gauges where the grid is marsh-like, the ground of the grid elsewhere).",
        "",
        "-  No numerical model in it. The marsh gauges are not real-time, so they are targets, never inputs.",
    ], size=BODY)
    text(sl, 6.95, 1.05, 5.9, 0.4, "Mapping model after Bao et al. (2025)", size=16, bold=True)
    text(sl, 6.95, 1.6, 5.9, 5.3, [
        "-  For every 100 m cell: its depth (on the water: its level) as a function of the levels at 30 control points, gauges the numerical model follows.",
        "",
        "-  Per cell the best of three simple regressions, chosen by cross-validation.",
        "",
        "-  Trained on 5,946 hours of the numerical model: eleven runs of Hurricane Ida, operational forecasts of July to November 2026, the hindcast of Hurricane Francine.",
        "",
        "-  The numerical model lacks 0.35 m of sea level; 0.35 m is added to the levels before the mapping.",
    ], size=BODY)

    # ---- where each is used
    sl = new("Where each mapping is used")
    yb = picture(sl, T / "trial_where_each_is_used_whole_grid.png", 0.5, 0.95, 12.3, 4.3)
    text(sl, 0.5, yb + 0.2, 12.3, 2.0, [
        "-  The map: the whole grid of the numerical model, the sea cut at the 200 m isobath.",
        "-  Within 10 km of a marsh gauge, east of 92.5°W: the level fitted on observations. Elsewhere: the mapping model, where a cell has a model; the leveed areas are drawn like the land around them. West of 92.5°W the marsh has gauges too, but the level fitted on observations covers the area the control points surround only; there the marsh is drawn by the mapping model.",
        "-  Land that floods by rainfall (the north, the inside of the levees) is mapped from the levels at the coast, which do not carry the rain; it has not been checked against any observation.",
    ], size=BODY)

    # ---- a map of the product
    sl = new("A map of the product: forecast of 4 December 2026 18 UTC")
    yb = picture(sl, S / "trial_product_map_20261204T18_whole_grid_all_30_control_points_leveed_areas_drawn.png", 0.5, 0.9, 12.3, 3.4)
    text(sl, 0.5, yb + 0.15, 12.3, 3.2, [
        "-  A day without a storm, 1, 3 and 6 h ahead. Blue: depth on land (41,400 km² of land have a depth). Green: water level on rivers, lakes, bays and the sea, m NAVD88 (62,700 km²).",
        "-  The water: the level of the mapping model, tied to the gauges. At each gauge standing in the water the fixed difference between the observed level and the mapping model (median of 22 replayed forecast times) is carried along the water to the cells, weight 1 / (distance + 1 km)²; away from the gauges it fades to the median of all (20 km, a choice). 43 gauges and 106 marsh gauges that stand in the water.",
        "-  Narrow trenches of the terrain beside the levees (4 m and more below the land around) take the depth of the land around them (142 km²).",
        "-  Land deeper than 0.3 m on this day: 3,286 km², about 940 km² of it inside the leveed areas and about 2,000 km² outside the area the control points surround (slides on the leveed areas and on days without a storm).",
        "-  Straight edges on the sea: the 0.25 m step of the colour scale crossing a flat surface (neighbouring cells differ by 0.02 m at most). They are not steps of the level.",
    ], size=13)

    # ---- the Atchafalaya floodway
    lo6 = pd.read_csv(S / "floodway_trial_left_out_gauges.csv").set_index("gauge")
    sl = new("Atchafalaya floodway: the water level from its own gauges")
    picture(sl, S / "floodway_in_the_product_whole_grid.png", 0.4, 1.0, 7.7, 6.2)
    text(sl, 8.3, 1.1, 4.6, 6.2, [
        "-  The Louisiana grid has no inflow on the Atchafalaya: the numerical model has no river stage in the floodway, and neither has a mapping model trained on it.",
        "",
        "-  Between 29.70 and 30.00°N (652 km² of land, 90 km² of water) the level comes from the forecasts of the water-level model at 8 gauges of the floodway, weight 1 / distance². Land: depth = level minus ground. Made when at least 6 of the 8 have a forecast (98% of the hours of 2024 and 2025).",
        "",
        f"-  A gauge of the zone left out and made from the others: {f2(lo6.loc['Chicot Pass', 'rmse_m'])} and {f2(lo6.loc['Buffalo Cove', 'rmse_m'])} m over the records since 2016; 0.12 and 0.14 m with the hourly forecasts of 2024 and 2025.",
        "",
        "-  North of 30.0°N the backwater lakes stand higher than the channel beside them, and a gauge of one says nothing of the other (0.65 to 1.42 m). There the map has no river stage: 1 to 2 m low at high river, with a step along that line.",
        "",
        "-  Not verified: the depth on the land of the floodway (no gauge stands on it); the east side, which has no gauge with a known datum.",
    ], size=13)

    # ---- the inside of the leveed areas
    sl = new("Inside the leveed areas: what the depth there is worth")
    yb = picture(sl, S / "floodmap_trial_whole_grid_leveed_areas_drawn.png", 0.5, 0.9, 12.3, 4.3)
    lq = pd.read_csv(S / "leveed_areas_against_numerical_model_quiet_hours.csv"); lq = lq[lq.mapping_model.str.contains("all 30")]; lqn = lq[lq.what.str.startswith("numerical model")]["deeper_than_0.3_m_km2"]
    lk = pd.read_csv(S / "leveed_areas_against_numerical_model_francine_largest_depth.csv"); lk = lk[lk.mapping_model.str.contains("all 30") & (lk.inputs == "observed levels")].iloc[0]
    text(sl, 0.5, yb + 0.1, 12.3, 2.3, [
        "-  The leveed areas (National Levee Database, outlined) are drawn like the land around them, from the mapping model. Left: a day without a storm. Right: a forecast time of Hurricane Francine.",
        f"-  The water inside the levees is rain. On hours without a storm the numerical model has {km(lqn.min())} to {km(round(lqn.max(), -1))} km² deeper than 0.3 m there ({len(lqn)} hours of its runs), by the rain of the days before. The mapping model shows 944 km² on this quiet day, whatever the rain.",
        f"-  Hurricane Francine hour by hour against the numerical model ({int(lk.hours)} hours, observed levels): RMSE {f2(lk.rmse_all_hours_m)} m, bias {lk.bias_all_hours_m:+.2f} m, flooded land {100 * lk.area_ratio_median:.0f}% of the numerical model's. On the other land of the mapping model: 0.18 to 0.19 m.",
        "-  No observation of depth exists inside the levees. The depth there is what the numerical model has on average at such water levels, not a measurement of today's rain.",
    ], size=13)

    # ---- the mapping model against the numerical model, as in Bao et al. (2025): Hurricane Ida
    sl = new("Mapping model against the numerical model, reported as in Bao et al. (2025): Hurricane Ida")
    yb = picture(sl, S / "as_in_the_paper_ida_observed_levels_whole_grid_all_30_control_points_shallow_water_with_a_model_peak_maps_and_difference.png", 0.5, 0.95, 12.3, 3.85)
    text(sl, 0.5, yb + 0.15, 12.3, 2.6, [
        "-  How the mapping model is judged: can it give back the flood of the numerical model it was fitted on? In the form of the paper: the largest depth of the storm in both, their difference (colour scale of its Fig. 4), and NSE, RMSE, averaged flood peak and flooded areas over the cells that have a mapping model.",
        f"-  Area: the whole grid of the numerical model, the ocean cut at the 200 m isobath (145,372 km², of which {km(ID(ENT, 'area_km2'))} km² have a mapping model). Nothing is added to the inputs here.",
        "-  Ida lies in the training years of the water-level model, so the mapping model is fed with the levels observed at the control points. The hindcast of Ida is not in the training of the mapping model; eleven other runs of the same storm are.",
        f"-  Entire area: NSE {f2(ID(ENT, 'nse'))}, RMSE {f2(ID(ENT))} m (paper: 0.98 to 0.99 and 0.26 to 0.29 m, in 432 km²). Land alone: NSE {f2(ID(LND, 'nse'))}, RMSE {f2(ID(LND))} m; averaged flood peak {f2(ID(LND, PKN))} m in the numerical model, {f2(ID(LND, PKM))} m in the mapping model; deeper than 0.5 m {km(ID(LND, 'above_0.5m_numerical_model_km2'))} against {km(ID(LND, 'above_0.5m_mapping_model_km2'))} km².",
    ], size=BODY)

    # ---- the same for Hurricane Francine: the peak maps
    sl = new("The same for Hurricane Francine: mapping model fed with the forecasts 1 to 6 h ahead")
    picture(sl, S / "as_in_the_paper_francine_lstm_forecasts_whole_grid_all_30_control_points_shallow_water_with_a_model_peak_maps.png", 0.4, 0.95, 8.7, 6.0)
    text(sl, 9.3, 1.1, 3.6, 6.2, [
        "-  As Fig. 3 of the paper: on top the numerical model, below it the mapping model fed with the forecasts of the water-level model 1 to 6 h ahead. Largest value within 5 days of the landfall (233 hours).",
        "",
        "-  Francine lies outside the training years of the water-level model: this is the whole chain, forecast and mapping.",
        "",
        "-  The hindcast of Francine itself is in the training of the mapping model (241 of its 5,946 hours).",
        "",
        "-  Shallow bays that fall dry in a few hours of a storm (1,103 km², off Terrebonne Bay most of all) have a mapping model too: the three models of the paper, chosen over all five folds.",
    ], size=BODY)

    # ---- Francine: the differences and the table
    sl = new("Hurricane Francine: mapping model minus numerical model, and the table of the paper")
    picture(sl, S / "as_in_the_paper_francine_lstm_forecasts_whole_grid_all_30_control_points_shallow_water_with_a_model_peak_differences.png", 0.5, 0.9, 7.4, 3.6); pk = FR(LND, PKM); pk0 = pm(fp, LND, "1-h", PKN); po = FR(LOUT, PKM); po0 = pm(fp, LOUT, "1-h", PKN)
    text(sl, 8.1, 1.0, 4.8, 3.5, [
        "-  West of the Mississippi (Atchafalaya, Terrebonne) the mapping model is low; east of it (Breton Sound, Lake Pontchartrain) it is high, more so at the longer leads. It puts water where Ida put it.",
        "",
        f"-  Entire area, as in the paper: RMSE {rng(FR(ENT))} m (paper: 0.26 to 0.29 m). The NSE is 1.00 because the area holds deep sea; it says little.",
        "",
        f"-  Land alone: RMSE {rng(FR(LND))} m, NSE {rng(FR(LND, 'nse'))}, the averaged flood peak {100 * min(pk) / pk0:.0f} to {100 * max(pk) / pk0:.0f}% of that of the numerical model. Land deeper than 1 m goes from too little at 1 h to too much at 6 h.",
    ], size=13)
    cols = [(0.5, 4.2, L), (4.75, 1.7, R)] + [(6.6 + 1.05 * k, 0.95, R) for k in range(6)]; head = ["Cells with a mapping model", "Numerical model"] + [f"{k} h" for k in range(1, 7)]
    rows = [["Entire area: RMSE (m)", "-"] + [f2(q) for q in FR(ENT)], ["Land: NSE", "-"] + [f2(q) for q in FR(LND, "nse")], ["Land: RMSE (m)", "-"] + [f2(q) for q in FR(LND)], ["Land: averaged flood peak (m)", f2(pk0)] + [f2(q) for q in pk]]
    rows += [[f"Land deeper than {d_} m (km²)", km(pm(fp, LND, "1-h", f"above_{d_}m_numerical_model_km2"))] + [km(q) for q in FR(LND, f"above_{d_}m_mapping_model_km2")] for d_ in ("0.5", "1.0")]
    yb = table(sl, 4.7, cols, head, rows, size=13, step=0.31)
    text(sl, 0.5, yb + 0.1, 12.3, 0.6, f"-  Land inside the area the control points surround: RMSE {rng(FR(LIN))} m. Outside it: {rng(FR(LOUT))} m, and the mapping model has about two thirds of the water of the numerical model (averaged flood peak {rng(po)} against {f2(po0)} m): river valleys in the north and west, fed by rainfall, which the levels at the coast do not carry.", size=13)

    # ---- hour by hour through Francine
    sl = new("Hour by hour through Hurricane Francine")
    yb = picture(sl, T / "trial_mapping_model_francine_hour_by_hour.png", 0.5, 0.95, 12.3, 3.9); hc = hf.iloc[0]; ho = hf[hf.inputs == HO]; sh = lambda zone: 100 * float((ho[f"{zone}_mapping_model_deeper_than_0.3_m_km2"] / ho[f"{zone}_numerical_model_deeper_than_0.3_m_km2"]).median())
    text(sl, 0.5, yb + 0.15, 12.3, 2.6, [
        f"-  The largest depth says nothing of the hours. Here every hour from {-int(hf.hours_from_landfall.min())} h before to {int(hf.hours_from_landfall.max())} h after the landfall, on the land the product maps with the mapping model (one cell per 400 m; {km(0.16 * hc.inside_cells)} km² inside the area the control points surround, {km(0.16 * hc.outside_cells)} km² outside). Nothing added to the inputs.",
        f"-  RMSE of the depth over all hours: {f3(hr('inside'))} m inside the area and {f3(hr('outside'))} m outside, fed with observed levels; {f3(hr('inside', H6))} and {f3(hr('outside', H6))} m fed with the forecasts 6 h ahead. The mapping sets this error, not the water-level forecast.",
        f"-  The mapping model has less flooded land than the numerical model at every hour, also days before the storm: {sh('inside'):.0f}% of it inside the area, {sh('outside'):.0f}% outside (median of the hours). On average it is {-ho.inside_bias_m.mean():.2f} m shallow inside and {-ho.outside_bias_m.mean():.2f} m outside.",
        "-  It follows the rise and the fall of the storm at the right hours; fed with the forecasts 6 h ahead the peak of the flooded land is sharper.",
    ], size=BODY)

    # ---- days without a storm
    qn = qh["outside_numerical_model_deeper_than_0.3_m_km2"]; qo = qd["outside_deeper_than_0.3_m_km2"]
    sl = new("Days without a storm: is the water on land wrong?")
    yb = picture(sl, T / "trial_mapping_model_quiet_hours.png", 0.5, 0.95, 12.3, 4.2)
    text(sl, 0.5, yb + 0.15, 12.3, 2.2, [
        f"-  On a day without a storm the map shows water on the land outside the area the control points surround: {km(qo.min())} to {km(qo.max())} km² deeper than 0.3 m in {len(qo)} forecast times, median {km(qo.median())} km². About 40% of it lies north of 30.3°N (river valleys); most of the rest is coastal marsh west of 92.5°W.",
        f"-  The numerical model itself has water on that land at hours without a storm: {km(qn.min())} to {km(round(qn.max(), -2))} km² in {len(qn)} such hours of its runs, {km(round(qn.quantile(0.25), -2))} to {km(round(qn.quantile(0.75), -2))} km² in the middle half. It depends on the rain of the days before.",
        "-  So the water of the map on a quiet day lies within what the numerical model has; the mapping does not make up a flood. What it cannot do: tell a dry spell from the days after rain. It sees water levels only.",
        "-  The 0.35 m added to the inputs stands for sea level the numerical model lacks; far inland it has no physical reason, and it raises the water there. In none of the forecast times was a control point outside the range of its training hours.",
    ], size=BODY)

    # ---- the marsh against observations: 22 replayed forecast times
    gs = gb.sort_values(); hi3 = gs.iloc[-3:]
    sl = new("On the marsh, against observations: 22 replayed forecast times, 6 h ahead")
    yb = picture(sl, S / "floodmap_trial_all_replays_product.png", 0.5, 0.95, 12.3, 4.3)
    text(sl, 0.5, yb + 0.1, 12.3, 2.2, [
        "-  The marsh gauges are not real-time, so the depth of a map made today cannot be checked today. 22 past forecast times of 2024 and 2025 with observations were run through the program of the product: three of Hurricane Francine, the highest and high days, ordinary and low-water days.",
        f"-  Between the gauges the RMSE of the depth is {f2(gs.iloc[0])} to {f2(gs.iloc[-4])} m on 19 of the 22. At the gauges themselves the map stands on the gauge's own surveyed surface, which flatters it.",
        f"-  The three above are times when the water rose fast: Francine before and after the landfall ({f2(hi3.iloc[-1])} and {f2(hi3.iloc[-2])} m) and 10 April 2024 ({f2(hi3.iloc[0])} m). There the 6 h water-level forecast lags.",
        "-  At high water 92 to 96% of the gauges have water on the map (96 to 98% observed); on low-water days the marsh is mostly dry, in the observations and on the map.",
    ], size=BODY)

    # ---- storms of the training years, each left out of the fit
    sl = new("More storms: nine of the training years, each left out of the marsh fit in turn")
    text(sl, 0.5, 0.95, 12.3, 0.6, "The marsh level is fitted again without the storm and put through the map; the ground at a gauge is taken from the other gauges only. Inputs: the observed levels of the real-time gauges, so the error of the water-level forecast is not in these numbers.", size=BODY)
    lo = pd.read_csv(S / "marsh_ground_transition_storms.csv"); lo = lo[lo.ground == CAP]; hc, nh = "core_mean_error_m", "core_gauges"
    cols = [(0.5, 3.4, L), (4.0, 0.8, R), (4.9, 1.3, R), (6.3, 1.5, R), (7.9, 1.3, R), (9.3, 1.4, R), (10.8, 2.0, R)]
    head = [["Storm", ""], ["Marsh", "gauges"], ["Hourly depth:", "RMSE (m)"], ["With water:", "observed / map"], ["Largest depth:", "RMSE (m)"], ["Largest depth:", "mean error (m)"], ["Observed above 1.2 m:", "mean error (gauges)"]]
    rows = [[r.storm.replace(" (after the training years, nothing left out)", ", after the training years"), f"{int(r.marsh_gauges)}", f2(r.hourly_rmse_m), f"{pc(r.observed_share_with_water)} / {pc(r.map_share_with_water)}", f2(r.largest_depth_rmse_m), sg(r.largest_depth_mean_error_m),
             f"{sg(r[hc])}  ({int(r[nh])})" if r[nh] > 0 else "none"] for _, r in lo.iterrows()]
    yb = table(sl, 1.75, cols, head, rows, size=13, step=0.33); st9 = lo[~lo.storm.str.startswith("Francine")]
    text(sl, 0.5, yb + 0.2, 12.3, 1.7, [
        f"-  Hourly depth: RMSE {f2(st9.hourly_rmse_m.min())} to {f2(st9.hourly_rmse_m.max())} m in the nine storms left out. Francine is not a special case: its RMSE lies inside that range.",
        "-  Where the surge is highest (gauges with more than 1.2 m observed) the map is low in six of the seven storms that have such gauges, by 0.2 to 0.6 m, and by 0.76 m in Francine. This is the largest error of the product.",
    ], size=BODY)

    # ---- error at the gauges by kind of day and type of station
    et = pd.read_csv(S / "floodmap_trial_error_by_kind_of_day_and_type_of_station_whole_grid.csv"); pick = lambda k, t: et[(et.kind_of_day == k) & (et.type_of_station == t)].iloc[0]
    TYPE = [("marsh", "Marsh"), ("tide gauge", "Tide gauge"), ("estuary / tidal channel", "Estuary / tidal channel"), ("lake", "Lake"), ("river / canal", "River / canal"), ("gauges in the water, all types", "All gauges in the water")]; ALLW = TYPE[5][0]
    K3 = [("ordinary days", "Ordinary days"), ("high water without a hurricane", "High water, no hurricane"), ("Francine", "Hurricane Francine")]

    def four(k, t):
        r = pick(k, t); ncp = r.gauges_not_control_points
        return [f"{int(r.gauges)} ({int(r['values']):,})", f2(r.rmse_m), sg(r.mean_error_m), f"{f2(r.rmse_not_control_points_m)} ({int(ncp)})" if ncp == ncp else "-"]

    sl = new("Error of the map at the gauges, by kind of day and type of station")
    text(sl, 0.5, 0.9, 12.3, 0.6, "Level of the map minus the level observed afterwards, 6 h ahead, at the 22 replayed forecast times of 2024 and 2025. Types of station as in the evaluation of the water-level model. Marsh: the marsh level at the gauge. In the water: the level of the 400 m block the gauge stands in.", size=13)
    cols = [(0.5, 2.5, L)] + [(3.05 + 3.27 * k + dx, w_, R) for k in range(3) for dx, w_ in ((0.0, 1.0), (1.02, 0.6), (1.64, 0.68), (2.34, 0.88))]
    head = [["Type of station", ""]] + [h_ for _ in K3 for h_ in (["Gauges", "(values)"], ["RMSE", "(m)"], ["Mean", "(m)"], ["Others*", "(gauges)"])]
    for k, (kind, lab) in enumerate(K3):
        text(sl, 3.05 + 3.27 * k, 1.6, 3.22, 0.3, f"{lab} ({int(pick(kind, 'marsh').forecast_times)} times)", size=12.5, bold=True, align=C)
    rows = [[lab] + [c for kind, _ in K3 for c in four(kind, t)] for t, lab in TYPE]
    yb = table(sl, 1.92, cols, head, rows, size=12.5, step=0.3)
    calm = [pick(k, t).rmse_m for k, _ in K3[:2] for t, _ in TYPE[:5]]; storm = [pick("Francine", t).rmse_m for t, _ in TYPE[:5]]; ng = [int(pick(k, t).gauges) for k, _ in K3 for t, _ in TYPE[1:5]]
    text(sl, 0.5, yb + 0.15, 12.3, 2.2, [
        f"-  Outside a hurricane {f2(min(calm))} to {f2(max(calm))} m for every type; in Francine {f2(min(storm))} to {f2(max(storm))} m. {min(ng)} to {max(ng)} gauges per type stand in the water, so one gauge moves a number.",
        "-  * Others: the gauges that are not control points of the mapping model, so their own forecast does not drive the map there; RMSE (number of gauges). In the water the level is tied to every gauge with its difference at the other replayed times; the numbers say how steady that difference is, not how good the map is between the gauges.",
    ], size=13)

    # ---- the error analysis: one line per link of the chain
    sl = new("Error analysis: one line per link of the chain")
    cols = [(0.5, 3.0, L), (3.6, 3.3, L), (7.0, 3.2, L), (10.3, 2.6, L)]; head = ["Link of the chain", "Set against", "Error (RMSE unless said otherwise)", "Reading"]; wq = [pick(k, ALLW).rmse_m for k, _ in K3]
    rows = [
        [["1  Water-level forecast", "    (mean of five LSTMs)"], ["levels observed at the 30 control", f"points, {nt} forecast times of the trial"], [f"{v(cp, 1):.1f} / {v(cp, 3):.1f} / {v(cp, 6):.1f} cm", "1 / 3 / 6 h ahead"], ["small; it lags when the", "water rises fast"]],
        [["2  Mapping model alone", "    (fed with observed levels)"], ["numerical model, land, every hour", f"of Hurricane Francine ({hf.time_utc.nunique()} hours)"], [f"{f2(hr('inside'))} m inside the area the", f"control points surround, {f2(hr('outside'))} m outside"], ["the largest term against", "the numerical model"]],
        [["3  Mapping model in the chain", "    (fed with the forecast 6 h ahead)"], ["the same", ""], [f"{f2(hr('inside', H6))} m inside,", f"{f2(hr('outside', H6))} m outside"], ["the forecast adds nothing:", "the mapping is the limit"]],
        [["4  The same, largest depth of the", "    storm (form of Bao et al.)"], ["numerical model, land with a", "mapping model, whole grid"], [f"Ida {f2(ID(LND))} m (observed levels);", f"Francine {F3(LND)} m (1 / 3 / 6 h)"], [f"flood peak {100 * min(pk) / pk0:.0f} to {100 * max(pk) / pk0:.0f}% of", "the numerical model's"]],
        [["5  Numerical model", "    against the gauges"], ["levels observed at the gauges", ""], ["its level zero is 0.35 m low", ""], ["a fixed 0.35 m is added to the", "inputs of the mapping model"]],
        [["6  Map on the marsh (level", "    fitted on observations)"], ["depth observed at the marsh gauges,", "22 replayed forecast times, 6 h ahead"], [f"{f2(gs.iloc[0])} to {f2(gs.iloc[-4])} m on 19 of the 22;", f"{f2(hi3.iloc[0])} to {f2(hi3.iloc[-1])} m when the water rises fast"], ["between the gauges;", "there the forecast lags"]],
        [["7  Map on the water", "    (tied to the gauges)"], ["levels observed at gauges in the", "water, the same 22 times"], [f"{f2(min(wq[:2]))} to {f2(max(wq[:2]))} m outside a hurricane,", f"{f2(wq[2])} m in Francine"], ["how steady a gauge is", "against the mapping model"]],
        [["8  Map where the surge", "    is highest"], ["marsh gauges with more than", "1.2 m observed, ten storms"], ["0.8 m too low in Francine, 0.2 to", "0.6 m in six of seven other storms"], ["the largest error of", "the product"]],
    ]
    yb = table(sl, 1.0, cols, head, rows, size=12.5, step=0.3)
    text(sl, 0.5, yb + 0.15, 12.3, 1.9, [
        "-  Lines 1 to 4 are against the numerical model, lines 6 to 8 against observations. The water-level forecast (centimetres) is not what limits the map; the mapping from the levels to the land is (0.2 m every hour, 0.2 to 0.3 m at the peak), and in a hurricane the level where the surge is highest.",
        "-  No line can be written for: land that floods by rainfall (no observation of depth), the land outside the area the control points surround and the inside of the leveed areas against observations (against the numerical model: 0.18 m and 0.27 m hour by hour through Francine).",
    ], size=13)

    # ---- the page to read the map
    sl = new("A page to read the map: click a place, get its level for the next 6 hours")
    picture(sl, T / "trial_page_whole_grid.png", 0.4, 1.1, 8.2, 6.0)
    text(sl, 8.85, 1.1, 4.1, 6.2, [
        "-  Click a gauge or any place: its water level (on the water) or depth (on land) now and 1 to 6 h ahead.",
        "",
        "-  Dark band, the range: 8 times in 10 the observed level was this close to the map at a gauge left out, over the 22 replayed times. Light band, the envelope: the largest excess and shortfall the gauges around the place have had at those times.",
        "",
        "-  On it: scheduled runs of the trial and five replayed times (Francine, high water, ordinary days, high river).",
        "",
        "-  Circles: the level observed, also after the forecast time where it is known.",
        "",
        "-  A private page of the author, not part of the product. It does not follow the schedule: it is made again by hand when a newer run is wanted.",
    ], size=13)

    # ---- what can be said
    sl = new("What can be said, and what cannot")
    text(sl, 0.5, 1.05, 5.9, 0.4, "Holds", size=16, bold=True)
    text(sl, 0.5, 1.6, 5.9, 5.6, [
        "-  The chain from the gauges to a map runs by itself every 6 hours and survives missing readings.",
        "",
        f"-  The water levels fed to the maps are forecast to a few centimetres ({v(cp, 1):.1f} / {v(cp, 3):.1f} / {v(cp, 6):.1f} cm at 1 / 3 / 6 h at the control points).",
        "",
        f"-  On the marsh the RMSE of the depth is {f2(gs.iloc[0])} to {f2(gs.iloc[-4])} m between the gauges on 19 of 22 replayed forecast times; in Hurricane Francine {f2(gb['2024-09-11 12:00:00'])} to {f2(gb['2024-09-11 18:00:00'])} m (three forecast times around the landfall).",
        "",
        "-  Ten storms through the marsh half (nine left out of the fit in turn, and Francine): RMSE of the largest depth 0.15 to 0.54 m.",
        "",
        f"-  Against the numerical model the mapping model gives the depth on land to {f2(hr('inside'))} m hour by hour through Francine ({rng(FR(LND))} m for the largest depth); fed with the 6 h forecast or with observed levels, the same.",
        "",
        f"-  At the gauges standing in the water the level of the map is right to {f2(min(wq[:2]))} to {f2(max(wq[:2]))} m (RMSE) on ordinary and high-water days, {f2(wq[2])} m in Francine.",
        "",
        "-  Atchafalaya floodway south of 30.0°N: a gauge left out is met to 0.12 to 0.14 m from the others.",
    ], size=13)
    text(sl, 6.95, 1.05, 5.9, 0.4, "Open", size=16, bold=True)
    text(sl, 6.95, 1.6, 5.9, 5.6, [
        "-  Where the surge is highest the map is too low: 0.8 m in Francine, 0.2 to 0.6 m in six of the seven storms left out of the fit.",
        "",
        f"-  When the water rises fast the 6 h water-level forecast lags (Francine around the landfall, 10 April 2024): RMSE {f2(hi3.iloc[0])} to {f2(hi3.iloc[-1])} m.",
        "",
        "-  Only the marsh has observations of depth, and not in real time. The land outside the area the control points surround and the inside of the leveed areas are set against the numerical model only; the map cannot tell a dry spell from the days after rain.",
        "",
        "-  Inland rivers of the north and west: gauges are 1.2 to 3.5 m off the map (the grid does not resolve those channels). Atchafalaya floodway north of 30.0°N: 1 to 2 m low at high river. The marsh west of 92.5°W is drawn by the mapping model, not by the level fitted on observations.",
        "",
        "-  Single cells of the mapping model react strongly to a small change of the inputs: one forecast time made twice, two hours apart, differs by more than 0.3 m on 16 km².",
        "",
        "-  Wrong readings: spikes and jumps are caught, with limits that are first choices; a sensor that sticks or drifts slowly passes.",
        "",
        "-  The mapping-model part has one unseen storm (Francine). Louisiana only; the Texas and Galveston grids are not started.",
    ], size=13)

    prs.save(a.out); print("->", a.out, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
