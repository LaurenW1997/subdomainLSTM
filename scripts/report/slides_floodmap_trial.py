"""Deck on the flood map trial: the chain that runs by itself, the models in it, and the results so far (deliverables/35_floodmap.md,
eighteenth round, sections fourteen to twenty-five).

Order: the chain; the water-level model; the two mappings; where each is used; two corrections of the map (trenches of the terrain
beside the levees, no map inside the leveed areas); the third correction (ground of the marsh half from the surveyed gauges); the
check on Hurricane Francine; the check on nine replayed forecast times (product as it runs now); thirteen more picked by a rule; all 22 in one figure; nine storms of the training years,
each left out of the marsh fit; what was tried where the surge is highest; the water-level forecast behind the maps; the trial as it
runs; what can and cannot be said.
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

    n = json.loads((A / "agu_numbers.json").read_text()); ty = n["test_2024_2025"]; f2 = lambda v: f"{v:.2f}"; pc = lambda v: f"{100 * v:.0f}%"; r1 = lambda v: f"{v + 1e-9:.1f}"; sg = lambda v: "0.00" if abs(v) < 0.005 else f"{v:+.2f}"
    fr = pd.read_csv(S / "p2m_with_observation_fit_marsh_summary.csv"); rp = pd.read_csv(S / "floodmap_trial_replays_depth_against_marsh_gauges_ground_from_survey.csv"); rp = rp[rp.lead_h == 6]; rp0 = pd.read_csv(S / "floodmap_trial_replays_depth_against_marsh_gauges_program_in_use.csv"); rp0 = rp0[rp0.lead_h == 6]
    CAP = "surveyed surface within 0.3 m of it, passing to the grid by 0.7 m"; gb = pd.read_csv(S / "marsh_ground_transition_replays.csv"); gb = gb[gb.ground == CAP].assign(t=lambda d: d.forecast_time_utc.astype(str)).set_index("t")      # between the gauges: every gauge corrected from the others
    bf = pd.concat([pd.read_csv(S / "floodmap_trial_backfill_forecast_scores.csv"), pd.read_csv(S / "floodmap_trial_scheduled_forecast_scores.csv")]); nt = bf.forecast_time_utc.nunique(); bm = bf.groupby(["stations", "lead_h"])[["rmse_cm", "mean_error_cm"]].mean()
    cp, mg = "control points of the mapping model", "gauges of the marsh half"; NUM = {4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight"}
    sch = bf[(bf.forecast_time_utc >= "2026-11-30 18:00:00") & (bf.stations == cp) & (bf.lead_h == 6)]; NUM.update({3: "Three", 9: "Nine", 10: "Ten"})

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
        "-  On the grid: a cell takes the level of the 4 nearest marsh gauges; depth = level minus the ground (the surveyed marsh surface between those gauges where the grid is marsh-like, the ground of the grid elsewhere).",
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
        "-  Within 10 km of a marsh gauge: the level fitted on observations. Elsewhere: the mapping model, where a cell has a model. Inside the leveed areas: no map.",
        "-  Land that floods by rainfall (much of the north) is mapped by the mapping model from two storms only and has not been checked.",
    ], size=BODY)

    # ---- 5 two corrections of the map
    sl = new("Two corrections of the map")
    yb = picture(sl, S / "floodmap_trial_trench_beside_levee_new_orleans.png", 0.5, 0.95, 12.3, 3.7)
    text(sl, 0.5, yb + 0.15, 5.9, 0.4, "Trenches of the terrain beside the levees", size=16, bold=True)
    text(sl, 0.5, yb + 0.65, 5.9, 2.2, [
        "-  Beside the levees the ground of the grid has narrow trenches, 4 m and more below the land around. They showed as lines of deep water.",
        "-  Such a cell now takes the depth of the land around it (120 km\u00b2). In the replay of Francine the largest depth of the map falls from 8.3 to 3.5 m.",
    ], size=BODY)
    text(sl, 6.95, yb + 0.15, 5.9, 0.4, "No map inside the leveed areas", size=16, bold=True)
    text(sl, 6.95, yb + 0.65, 5.9, 2.2, [
        "-  On a quiet hour the numerical model has no water inside the levees; the mapping model, fed the same levels, shows 550 km\u00b2 deeper than 0.1 m.",
        "-  Water inside the levees comes from rainfall, which the gauges do not see. These 3,767 km\u00b2 are left without a map.",
    ], size=BODY)

    # ---- the third correction: the ground of the marsh half
    sl = new("Third correction: the ground of the marsh from the surveyed gauges")
    yb = picture(sl, S / "floodmap_trial_ground_from_survey_20240620T12.png", 0.5, 0.9, 12.3, 3.9)
    text(sl, 0.5, yb + 0.1, 12.3, 2.6, [
        "-  At 195 marsh gauges the ground of the grid is more than 0.1 m off the surveyed marsh surface at 55% of them (too high at 37%), and neighbouring gauges differ in it. The map was too dry.",
        "-  Now a cell whose grid ground lies within 0.3 m of the surface between the surveyed gauges takes that surface (8,139 km\u00b2 of 11,910 km\u00b2); 0.7 m or more off it (ridges, banks, high ground: 1,848 km\u00b2) it keeps the ground of the grid; in between (1,924 km\u00b2) the ground passes from one to the other, so no step is added to the terrain.",
        "-  Test with every gauge corrected from the other gauges only, nine storms: hourly depth RMSE 0.22 to 0.19 m; gauge-hours with water 62 to 72% (observed 76%); dry hours shown wet 26 to 25%.",
        "-  In the scheduled runs since 2 December 2026 00 UTC (the run of 1 December 18 UTC had one hard limit at 0.5 m, which put a step of 0.5 m into the ground along 1,400 km of cell edges). The limits of 0.3 and 0.7 m are a choice the gauges cannot test.",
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
        "-  The leveed areas are left blank in all three maps (no map there). Maps and table were made with the ground of the grid, the table before the leveed areas were left out.",
    ], size=BODY)

    # ---- 6 replays
    sl = new("Check on nine replayed forecast times of 2024 and 2025, 6 h ahead")
    text(sl, 0.5, 0.95, 12.3, 0.6, "The marsh gauges are not real-time, so the depth of a map made today cannot be checked today. Past forecast times with observations were run through the program as it runs now.", size=BODY)
    cols = [(0.5, 2.0, L), (2.55, 2.6, L), (5.1, 0.9, R), (6.05, 1.25, R), (7.35, 1.15, R), (8.55, 1.35, R), (9.95, 1.45, R), (11.45, 1.35, R)]
    head = [["Forecast issued", "(UTC)"], ["Situation", ""], ["Marsh", "gauges"], ["Observed:", "with water"], ["Map:", "with water"], ["Map: RMSE", "at the gauges"], ["Map: RMSE", "between gauges"], ["Ground of the", "grid: RMSE"]]; rows = []
    for t0, what in WHAT.items():
        m = rp[(rp.forecast_time_utc == t0) & (rp.depth_from == MAP)].iloc[0]; o = rp0[(rp0.forecast_time_utc == t0) & (rp0.depth_from == MAP)].iloc[0]
        rows.append([t0[:16], what, f"{int(m.marsh_gauges)}", pc(m.observed_share_with_water), pc(m.map_share_with_water), f2(m.rmse_m), f2(gb.loc[t0, "hourly_rmse_m"]), f2(o.rmse_m)])
    yb = table(sl, 1.75, cols, head, rows, size=13, step=0.34)
    text(sl, 0.5, yb + 0.2, 12.3, 1.9, [
        "-  At the gauges the map now stands on the gauge's own surveyed surface, which flatters it. Between the gauges (every gauge corrected from the others): 0.05 to 0.18 m on ordinary and high-water days, 0.40 m four hours before the landfall of Francine.",
        "-  The map is no longer too dry: at high water 92 to 96% of the gauges have water on the map (96 to 98% observed); 82 to 85% with the ground of the grid.",
        "-  On low-water days the marsh is mostly dry, in the observations and on the map; the mapping model alone puts water on 22 to 72% of the gauges.",
    ], size=BODY)

    # ---- thirteen more replays, picked by a rule
    sl = new("Thirteen more forecast times, picked by a rule")
    text(sl, 0.5, 0.95, 12.3, 0.6, "Per day of 2024 and 2025 the hour with the deepest water on the marsh; away from the times already replayed: the five days with the highest water, four high days and four ordinary days (one per half-year). The forecast is issued 6 h before that hour.", size=BODY)
    mt = pd.read_csv(S / "floodmap_trial_more_replay_times.csv").sort_values("mean_observed_depth_m", ascending=False); mp = pd.read_csv(S / "floodmap_trial_more_replays_depth_against_marsh_gauges.csv"); mp = mp[(mp.lead_h == 6) & (mp.depth_from == MAP)].set_index("forecast_time_utc")
    mg_ = pd.read_csv(S / "floodmap_trial_more_replays_ground_between_the_gauges.csv"); mb = mg_[mg_.ground == CAP].set_index("forecast_time_utc").hourly_rmse_m; mo = mg_[mg_.ground.str.startswith("ground of the grid")].set_index("forecast_time_utc").hourly_rmse_m
    short = lambda s_: "highest water" if s_.startswith("highest") else "high water" if s_.startswith("high") else "ordinary day"
    rows = [[t0[:16], short(grp), f"{int(mp.loc[t0, 'marsh_gauges'])}", pc(mp.loc[t0, "observed_share_with_water"]), pc(mp.loc[t0, "map_share_with_water"]), f2(mp.loc[t0, "rmse_m"]), f2(mb[t0]), f2(mo[t0])] for t0, grp in zip(mt.forecast_time_utc, mt.group)]
    yb = table(sl, 1.75, cols, head, rows, size=12.5, step=0.3)
    text(sl, 0.5, yb + 0.15, 12.3, 1.4, [
        f"-  Between the gauges the corrected ground is better than the ground of the grid in {int((mb < mo - 0.005).sum())} of the 13, equal in {int(((mb - mo).abs() <= 0.005).sum())}, worse in {int((mb > mo + 0.005).sum())}: mean RMSE {mo.mean():.2f} to {mb.mean():.2f} m.",
        "-  The largest of the 13 (10 April 2024, 0.23 m) is the water-level forecast: in those six hours the depth on the marsh rose from 0.21 to 0.39 m (median of the gauges), on the map from 0.19 to 0.23 m. The map of the forecast time itself is right to 0.09 m.",
    ], size=BODY)

    # ---- all replays in one figure
    sl = new("All 22 replayed forecast times")
    yb = picture(sl, S / "floodmap_trial_all_replays_ground.png", 0.5, 0.95, 12.3, 4.6)
    text(sl, 0.5, yb + 0.15, 12.3, 1.6, [
        "-  On 19 of the 22 the RMSE of the depth between the gauges is 0.05 to 0.18 m.",
        "-  The three above are times when the water rose fast: Francine before and after landfall (0.40 and 0.25 m) and 10 April 2024 (0.23 m). There the 6 h water-level forecast lags, and the ground makes little difference.",
    ], size=BODY)

    # ---- storms of the training years, each left out of the fit
    sl = new("More storms: nine of the training years, each left out of the marsh fit in turn")
    text(sl, 0.5, 0.95, 12.3, 0.6, "The marsh level is fitted again without the storm and put through the map; the ground of the cells of a gauge is corrected from the other gauges only. Inputs: the observed levels of the real-time gauges, so the error of the water-level forecast is not in these numbers.", size=BODY)
    lo = pd.read_csv(S / "marsh_ground_transition_storms.csv"); lo = lo[lo.ground == CAP]; hc, nh = "core_mean_error_m", "core_gauges"
    cols = [(0.5, 3.4, L), (4.0, 0.8, R), (4.9, 1.3, R), (6.3, 1.5, R), (7.9, 1.3, R), (9.3, 1.4, R), (10.8, 2.0, R)]
    head = [["Storm", ""], ["Marsh", "gauges"], ["Hourly depth:", "RMSE (m)"], ["With water:", "observed / map"], ["Largest depth:", "RMSE (m)"], ["Largest depth:", "mean error (m)"], ["Observed above 1.2 m:", "mean error (gauges)"]]
    rows = [[r.storm.replace(" (after the training years, nothing left out)", ", after the training years"), f"{int(r.marsh_gauges)}", f2(r.hourly_rmse_m), f"{pc(r.observed_share_with_water)} / {pc(r.map_share_with_water)}", f2(r.largest_depth_rmse_m), sg(r.largest_depth_mean_error_m),
             f"{sg(r[hc])}  ({int(r[nh])})" if r[nh] > 0 else "none"] for _, r in lo.iterrows()]
    yb = table(sl, 1.75, cols, head, rows, size=13, step=0.33)
    text(sl, 0.5, yb + 0.2, 12.3, 1.7, [
        "-  Francine is not a special case: its RMSE lies inside the range of the nine storms left out.",
        "-  Where the surge is highest the map is low in six of the seven storms that have such gauges, by 0.2 to 0.6 m (Francine 0.76 m). The corrected ground does not change that: it is the level.",
        "-  With the ground of the grid the hourly RMSE was 0.18 to 0.28 m and the map too dry in every storm (water in 50 to 74% of the gauge-hours, 64 to 89% observed).",
    ], size=BODY)

    # ---- where the surge is highest: what was tried
    sl = new("Where the surge is highest: what was tried")
    yb = picture(sl, S / "marsh_more_inputs_storms.png", 0.5, 0.9, 12.3, 3.9)
    text(sl, 0.5, yb + 0.1, 12.3, 2.6, [
        "-  More inputs for the marsh level (wind field over the whole coast, longer wind memory, rainfall): the shortfall goes from 0.46 to 0.39 m over nine storms, 0.78 to 0.72 m in Francine. Not adopted.",
        "-  The shortfall is scatter, not a uniform lack. Where the map says more than 1.2 m it is right on average; but it has only 43% of the gauges that really went above 1.2 m. It does not go with the distance to a real-time gauge.",
        "-  A second map, the depth that could be reached (level plus the 90th percentile of the error in storms left out), halves the shortfall (Francine 0.76 to 0.38 m with the corrected ground). Not in the product.",
        "-  That map is built to hold nine times in ten. On the map it holds in 69 to 78% of the gauge-hours with water (54 to 65% with the ground of the grid; 83 to 96% for the level alone). Its cost: marsh deeper than 0.3 m grows by a third to double in storms, and several times over on ordinary days.",
        "-  Figure and first two points: with the ground of the grid.",
    ], size=BODY)

    # ---- 7 the forecast behind the maps
    sl = new("The water-level forecast behind the maps")
    picture(sl, T / "trial_forecast_rmse_by_lead.png", 0.5, 1.1, 7.0, 5.6); v = lambda grp, h, k="rmse_cm": bm.loc[(grp, h), k]
    text(sl, 7.9, 1.3, 5.0, 5.2, [
        "-  What goes into the maps can be checked a few hours later, once the forecast hours have been observed.",
        "",
        f"-  {NUM[nt]} forecast times, 29 November to 1 December 2026: RMSE at the 30 control points {v(cp, 1):.1f} cm at 1 h, {v(cp, 3):.1f} cm at 3 h, {v(cp, 6):.1f} cm at 6 h; at the 146 gauges behind the marsh level {v(mg, 1):.1f}, {v(mg, 3):.1f} and {v(mg, 6):.1f} cm.",
        "",
        f"-  At the control points the forecast is slightly low, by {-v(cp, 6, 'mean_error_cm'):.1f} cm at 6 h.",
        "",
        f"-  {NUM[len(sch)]} of them were issued by the schedule in real time (30 November 18 UTC to 1 December 06 UTC): {sch.rmse_cm.min():.1f} to {sch.rmse_cm.max():.1f} cm at 6 h at the control points. The others were made afterwards, with the readings complete.",
        "",
        "-  Every scheduled forecast is now scored by itself, 7 h 20 min after it is issued.",
    ], size=BODY)

    # ---- 8 the trial
    sl = new("The trial: every 6 hours, unattended, until 14 December")
    yb = picture(sl, T / "trial_two_days.png", 0.5, 0.95, 12.3, 4.2)
    text(sl, 0.5, yb + 0.1, 12.3, 2.3, [
        "-  At 00, 06, 12 and 18 UTC: the water-level model, then the map (depth on the 100 m grid, 1 to 6 h ahead).",
        "-  A gauge without a forecast or with an implausible level is left out and its value taken from the other gauges; the run says so.",
        "-  The schedule has started by itself four times so far (30 November 18 UTC to 1 December 12 UTC), 3 to 4 minutes each. Once 7 of the 30 control points had no reading at the forecast time; the run said so and the map was made.",
        "-  Both maps: with the ground of the marsh from the surveyed gauges.",
        "-  Everything is kept (maps, inputs, scores), so the two weeks can be set against the marsh observations once they are published.",
    ], size=BODY)

    # ---- 9 what can be said
    sl = new("What can be said, and what cannot")
    text(sl, 0.5, 1.05, 5.9, 0.4, "Holds", size=16, bold=True)
    text(sl, 0.5, 1.6, 5.9, 5.3, [
        "-  The chain from the gauges to a map runs by itself and survives missing and bad readings.",
        "",
        "-  On the marsh the RMSE of the depth is 0.05 to 0.18 m between the gauges on 19 of 22 replayed forecast times, and the map is no longer too dry.",
        "",
        "-  In Hurricane Francine, 6 h ahead, the RMSE of the depth is 0.16 to 0.40 m (three forecast times around landfall).",
        "",
        "-  Ten storms through the marsh half (nine left out of the fit in turn, and Francine): RMSE of the largest depth 0.15 to 0.54 m.",
        "",
        "-  The water levels fed to the maps are forecast to a few centimetres.",
    ], size=BODY)
    text(sl, 6.95, 1.05, 5.9, 0.4, "Open", size=16, bold=True)
    text(sl, 6.95, 1.6, 5.9, 5.3, [
        "-  Where the surge is highest the map is too low: 0.8 to 1 m in Francine, 0.2 to 0.6 m in six of the seven storms left out of the fit. More inputs and a second, upper map remove a part of it only.",
        "",
        "-  When the water rises fast the 6 h water-level forecast lags (Francine before landfall, 10 April 2024): RMSE 0.23 to 0.40 m.",
        "",
        "-  Only the marsh has observations. On land that floods by rainfall nothing has been checked; inside the levees there is no map.",
        "",
        "-  The corrected ground of the marsh rests on limits of 0.3 and 0.7 m that the gauges cannot test. On quiet days the mapping-model part shows shallow water that cannot be judged.",
        "",
        "-  The depth of today's map cannot be checked today.",
        "",
        "-  The mapping-model part has one unseen storm (Francine). Louisiana only; the Texas and Galveston grids are not started.",
    ], size=BODY)

    prs.save(a.out); print("->", a.out, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
