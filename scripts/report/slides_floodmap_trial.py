"""Deck on the flood map trial: the chain that runs by itself, the models in it, and the results so far (deliverables/35_floodmap.md,
eighteenth round, sections fourteen to twenty-five).

Order: the chain; the whole workflow (what is fitted once, what runs every 6 hours); the water-level model; the two mappings; where
each is used; the mapping model against the numerical model in the form of Bao et al. (2025) (Hurricane Ida, Hurricane Francine,
the straight edges, every cell with all 30 control points, the two compared, Francine hour by hour, a day without a storm, the
trial run of the map on the whole grid); two corrections of the map (trenches of the terrain
beside the levees, no map inside the leveed areas); the third correction (ground of the marsh half from the surveyed gauges); the
check on Hurricane Francine; the check on nine replayed forecast times (product as it runs now); thirteen more picked by a rule; all 22 in one figure; nine storms of the training years,
each left out of the marsh fit; what was tried where the surge is highest; the water level on the water, tied to the gauges; the
error of the map at the gauges by kind of day and type of station (three kinds of day, then the five the times were picked by);
the Atchafalaya floodway from its own gauges, its checks, and the first scheduled map with it; the page to read the map; a
scheduled map set against the level observed afterwards at the gauges in the water; the water-level forecast behind the maps; a
wrong reading that went into two maps and the jump check tried for it; the two checks of the readings in the scheduled runs; the
error analysis, one line per link of the chain; the trial as it runs; what can and cannot be said.
Same style as the other decks: white background, black Times New Roman, no title page, no page numbers.
Input : deliverables/38_floodmap_trial/ (floodmap_trial_figs.py; the two scheduled maps of 3 December 2026 from floodmap.png of the
        product and floodway_product_fig.py; trial_page_scheduled_run_opened.png is a picture of the page
        deliverables/35_floodmap/floodmap_click_time_series.html with the run of 3 December 06 UTC opened at the gauge USGS 07381355),
        deliverables/35_floodmap/ (tables and figures of scripts/p2m), deliverables/38_floodmap_trial/trial_workflow_*.png and
        trial_mapping_models_*.png (floodmap_whole_grid_figs.py),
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
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

from slides_figures import picture, text
from slides_partners import L, R, table

REPO = Path(__file__).resolve().parents[2]
S = REPO / "deliverables" / "35_floodmap"; T = REPO / "deliverables" / "38_floodmap_trial"; A = REPO / "deliverables" / "37_agu"
BODY = 14; C = PP_ALIGN.CENTER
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
    cp, mg = "control points of the mapping model", "gauges of the marsh half"; NUM = dict(enumerate("Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen Twenty".split()))
    sch = bf[(bf.forecast_time_utc >= "2026-11-30 18:00:00") & (bf.stations == cp) & (bf.lead_h == 6)]; day = lambda t: f"{pd.Timestamp(t).day} {pd.Timestamp(t):%B}"; dh = lambda t: f"{day(t)} {pd.Timestamp(t):%H} UTC"
    # the mapping model of the whole grid against the numerical model: the cell with its 8 nearest control points, and with all 30
    N8, N30 = "8 nearest control points", "all 30 control points"; OBS = "fed with observed levels"; ENT, LND = "entire area (land and water)", "land"; AREA = "the area the control points surround"; km = lambda q: f"{q:,.0f}"; f3 = lambda q: f"{q:.3f}"

    def paper(storm):
        d = pd.concat([pd.read_csv(S / f"as_in_the_paper_{storm}_whole_grid{k}_metrics.csv").assign(model=m) for k, m in (("", N8), ("_all_30_control_points", N30))]); return d[d.cells == "cells with a mapping model"]

    fp, ip = paper("francine_lstm_forecasts"), paper("ida_observed_levels"); pm = lambda d, grp, inp, mod, k="rmse_m": float(d[(d.group == grp) & (d.input == inp) & (d.model == mod)][k].iloc[0])
    hf = pd.read_csv(S / "trial_mapping_models_francine_hour_by_hour.csv"); qh = pd.read_csv(S / "trial_mapping_models_quiet_hours_of_the_numerical_model.csv"); qd = pd.read_csv(S / "trial_mapping_models_quiet_forecast_times.csv"); HO, H6 = "observed levels", "forecasts 6 h ahead"

    def hr(zone, mod, inp=HO):                       # RMSE over all hours and cells of Hurricane Francine
        d = hf[(hf.mapping_model == mod) & (hf.inputs == inp)]; return float((d[zone + "_sum_of_squares"].sum() / d[zone + "_cells"].sum()) ** 0.5)

    def hw(zone, inp=HO):                            # hours in which all 30 control points have the lower RMSE
        p = hf[hf.inputs == inp].pivot(index="time_utc", columns="mapping_model", values=zone + "_rmse_m"); return int((p[N30] < p[N8]).sum())

    def qa(mod, inp, zone="outside", how="median", first=False):   # land deeper than 0.3 m on days without a storm (km2)
        d = qd[(qd.mapping_model == mod) & (qd.inputs == inp)]; d = d[d.valid_utc == qd.valid_utc.iloc[0]] if first else d; return float(d[zone + "_deeper_than_0.3_m_km2"].agg(how))

    # ---- 1 the chain
    sl = new("From the water-level forecast to a flood map: the chain now runs by itself")
    yb = picture(sl, T / "trial_chain.png", 0.5, 1.0, 12.3, 3.9)
    text(sl, 0.5, yb + 0.3, 12.3, 2.2, [
        "-  Every 6 hours the water-level model is run and a flood map for the next 1 to 6 hours is made from it, unattended, on our own server.",
        "-  Two ways turn the levels at the gauges into water depth on land. Each is used where it has something to stand on.",
        "-  Trial product for the Louisiana grid: checked against observations on the marsh; not connected to the operational system.",
    ], size=BODY)

    # ---- the whole workflow: fitted once / every 6 hours
    sl = new("The whole workflow: what is fitted once, and what runs every 6 hours")
    picture(sl, T / "trial_workflow_fitted_once_and_run_every_6_hours.png", 0.4, 1.0, 8.5, 5.9)
    text(sl, 9.1, 1.1, 3.8, 6.2, [
        "-  Fitted once, beforehand: the water-level model (records of the gauges), the level of the marsh (observations of the marsh), the mapping model (hours of the numerical model). None of them is fitted again while the product runs.",
        "",
        "-  Every 6 hours: readings, two checks of the readings, the forecast 1 to 6 h ahead, the two mappings, one map. No run of the numerical model is in it.",
        "",
        "-  In the schedule: the mapping model in which a cell uses its 8 nearest of the 30 control points, mapped inside the area the control points surround.",
        "",
        "-  Fitted and tried, not in the schedule: a mapping model for the whole grid in which every cell uses all 30 control points (slides after).",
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

    # ---- the mapping model against the numerical model, as in Bao et al. (2025): Hurricane Ida
    sl = new("Mapping model against the numerical model, reported as in Bao et al. (2025): Hurricane Ida")
    yb = picture(sl, S / "as_in_the_paper_ida_observed_levels_whole_grid_peak_maps_and_difference.png", 0.5, 0.95, 12.3, 3.85); I8 = lambda grp, k="rmse_m": pm(ip, grp, OBS, N8, k)
    text(sl, 0.5, yb + 0.15, 12.3, 2.6, [
        "-  How the mapping model is judged: can it give back the flood of the numerical model it was fitted on? In the form of the paper: the largest depth of the storm in both, their difference (colour scale of its Fig. 4), and NSE, RMSE, averaged flood peak and flooded areas over the cells that have a mapping model.",
        "-  Area: the whole grid of the numerical model, the ocean cut at the 200 m isobath (145,372 km², of which 103,328 km² have a mapping model). Mapping model as in the product: a cell uses its 8 nearest control points. Nothing is added to the inputs here.",
        "-  Ida lies in the training years of the water-level model, so the mapping model is fed with the levels observed at the control points. The hindcast of Ida is not in the training of the mapping model; eleven other runs of the same storm are.",
        f"-  Entire area: NSE {f2(I8(ENT, 'nse'))}, RMSE {f2(I8(ENT))} m (paper: 0.98 to 0.99 and 0.26 to 0.29 m, in 432 km²). Land alone: NSE {f2(I8(LND, 'nse'))}, RMSE {f2(I8(LND))} m; averaged flood peak {f2(I8(LND, 'averaged_flood_peak_numerical_model_m'))} m in the numerical model, {f2(I8(LND, 'averaged_flood_peak_mapping_model_m'))} m in the mapping model; deeper than 0.5 m {km(I8(LND, 'above_0.5m_numerical_model_km2'))} against {km(I8(LND, 'above_0.5m_mapping_model_km2'))} km².",
    ], size=BODY)

    # ---- the same for Hurricane Francine: the peak maps
    sl = new("The same for Hurricane Francine: mapping model fed with the forecasts 1 to 6 h ahead")
    picture(sl, S / "as_in_the_paper_francine_lstm_forecasts_whole_grid_peak_maps.png", 0.4, 0.95, 8.7, 6.0)
    text(sl, 9.3, 1.1, 3.6, 6.2, [
        "-  As Fig. 3 of the paper: on top the numerical model, below it the mapping model fed with the forecasts of the water-level model 1 to 6 h ahead. Largest value within 5 days of the landfall (233 hours).",
        "",
        "-  Francine lies outside the training years of the water-level model: this is the whole chain, forecast and mapping.",
        "",
        "-  The hindcast of Francine itself is in the training of the mapping model (241 of its 5,946 hours).",
        "",
        "-  The pattern is the same in all seven maps. White patch off Terrebonne Bay: shallow water without a mapping model (low flood risk by the rule of the paper; 1,103 km² in all).",
    ], size=BODY)

    # ---- Francine: the differences and the table
    sl = new("Hurricane Francine: mapping model minus numerical model, and the table of the paper")
    picture(sl, S / "as_in_the_paper_francine_lstm_forecasts_whole_grid_peak_differences.png", 0.5, 0.9, 7.4, 3.6); LD = [f"{k}-h" for k in range(1, 7)]; F8 = lambda grp, k="rmse_m": [pm(fp, grp, l_, N8, k) for l_ in LD]; pk = F8(LND, "averaged_flood_peak_mapping_model_m"); pk0 = pm(fp, LND, "1-h", N8, "averaged_flood_peak_numerical_model_m")
    text(sl, 8.1, 1.0, 4.8, 3.5, [
        "-  West of the Mississippi (Atchafalaya, Terrebonne) the mapping model is 0.25 to 1 m low; east of it (Breton Sound, east of Barataria) it is high, more so at the longer leads. It puts water where Ida put it.",
        "",
        f"-  Entire area, as in the paper: RMSE {f2(min(F8(ENT)))} to {f2(max(F8(ENT)))} m (paper: 0.26 to 0.29 m). The NSE is 1.00 because the area holds deep sea; it says little.",
        "",
        f"-  Land alone: RMSE 0.3 m, NSE {f2(min(F8(LND, 'nse')))} to {f2(max(F8(LND, 'nse')))}, the averaged flood peak {100 * min(pk) / pk0:.0f} to {100 * max(pk) / pk0:.0f}% of that of the numerical model.",
    ], size=13)
    cols = [(0.5, 4.2, L), (4.75, 1.7, R)] + [(6.6 + 1.05 * k, 0.95, R) for k in range(6)]; head = ["Cells with a mapping model, 8 nearest control points", "Numerical model"] + [f"{k} h" for k in range(1, 7)]
    rows = [["Entire area: RMSE (m)", "-"] + [f2(q) for q in F8(ENT)], ["Land: NSE", "-"] + [f2(q) for q in F8(LND, "nse")], ["Land: RMSE (m)", "-"] + [f2(q) for q in F8(LND)], ["Land: averaged flood peak (m)", f2(pk0)] + [f2(q) for q in pk]]
    rows += [[f"Land deeper than {d_} m (km²)", km(pm(fp, LND, "1-h", N8, f"above_{d_}m_numerical_model_km2"))] + [km(q) for q in F8(LND, f"above_{d_}m_mapping_model_km2")] for d_ in ("0.5", "1.0")]
    yb = table(sl, 4.7, cols, head, rows, size=13, step=0.31)
    text(sl, 0.5, yb + 0.1, 12.3, 0.6, "-  Land outside the area the control points surround: the mapping model has about half of the water of the numerical model (river valleys in the north and west, fed by rainfall, which the levels at the coast do not carry).", size=13)

    # ---- the straight edges
    sl = new("The straight edges: borders between sets of the 8 nearest control points")
    yb = picture(sl, S / "as_in_the_paper_ida_observed_levels_whole_grid_difference_with_borders_of_control_point_sets.png", 0.5, 0.95, 12.3, 4.1)
    text(sl, 0.5, yb + 0.15, 12.3, 2.3, [
        "-  Cells that share the same 8 nearest control points form a patch (169 patches). Each patch has its own regressions; far from the control points two neighbouring patches give different levels, and the border shows as a straight edge.",
        "-  One border offshore at 28.9°N: two places 15 km apart share 7 of their 8 control points. West of the border the eighth is Calcasieu Pass (highest observed level in Ida 0.35 m), east of it Caminada Pass beside Grand Isle (1.88 m), both 170 km away. Numerical model: 0.15 and 0.16 m. Mapping model: 0.18 and 0.65 m.",
        "-  They do not come from fitting the marsh and the numerical model apart: there is no marsh data in these figures. The paper has 8 control points in 432 km² and every cell uses all 8, so it has no such borders. Taking the 8 nearest of 30 was our own step.",
    ], size=BODY)

    # ---- every cell with all 30 control points
    sl = new("Every cell with all 30 control points: the straight edges go")
    yb = picture(sl, S / "as_in_the_paper_ida_observed_levels_whole_grid_all_30_control_points_peak_maps_and_difference.png", 0.5, 0.95, 12.3, 3.85); I2 = lambda grp, k="rmse_m": f"{f2(pm(ip, grp, OBS, N8, k))} to {f2(pm(ip, grp, OBS, N30, k))}"
    text(sl, 0.5, yb + 0.15, 12.3, 2.6, [
        "-  The mapping model fitted again for the whole grid, every cell with all 30 control points, as the paper does with its 8. Same program, same 5,946 hours of the numerical model, same settings; no run of the numerical model.",
        "-  The straight edges are gone: the step across a former border, exceeded at one border cell in ten, falls from 0.20 to 0.004 m (Ida, offshore, on a sample of one cell per 400 m).",
        f"-  Hurricane Ida, fed with observed levels, 8 nearest to all 30: land RMSE {I2(LND)} m, NSE {I2(LND, 'nse')}, averaged flood peak {I2(LND, 'averaged_flood_peak_mapping_model_m')} m (numerical model {f2(pm(ip, LND, OBS, N8, 'averaged_flood_peak_numerical_model_m'))} m); water RMSE {I2('water')} m.",
        "-  The cost: a wrong reading at one control point now reaches every cell of the map, not only the cells near it.",
    ], size=BODY)

    # ---- 8 nearest or all 30: the error against the numerical model
    sl = new("8 nearest or all 30 control points: error against the numerical model")
    yb = picture(sl, T / "trial_mapping_models_error_against_numerical_model.png", 0.5, 0.95, 12.3, 3.8); GI, GO = f"inside {AREA}", f"outside {AREA}"; F3 = lambda grp, mod: " / ".join(f2(pm(fp, grp, l_, mod)) for l_ in ("1-h", "3-h", "6-h")); a1 = lambda mod: km(pm(fp, LND, "6-h", mod, "above_1.0m_mapping_model_km2"))
    text(sl, 0.5, yb + 0.15, 12.3, 2.7, [
        "-  RMSE of the largest depth of the storm, cells with a mapping model, split into land and water, inside and outside the area the control points surround.",
        f"-  Hurricane Ida (observed levels): all 30 are better in all four groups, most on land (inside {I2('land ' + GI)} m, outside {I2('land ' + GO)} m).",
        f"-  Hurricane Francine (forecasts 1 / 3 / 6 h ahead): better on land outside the area ({F3('land ' + GO, N8)} to {F3('land ' + GO, N30)} m) and on the water outside it ({F3('water ' + GO, N8)} to {F3('water ' + GO, N30)} m); the water inside changes little.",
        f"-  Not better on the land inside the area in Francine: {F3('land ' + GI, N8)} to {F3('land ' + GI, N30)} m. Land deeper than 1 m, 6 h ahead: {km(pm(fp, LND, '6-h', N8, 'above_1.0m_numerical_model_km2'))} km² in the numerical model, {a1(N8)} km² with the 8 nearest, {a1(N30)} km² with all 30 (from too little to too much).",
        "-  Both mapping models have the hindcast of Francine in their training; Ida only as eleven other runs of the storm.",
    ], size=BODY)

    # ---- hour by hour through Francine
    sl = new("Hour by hour through Hurricane Francine")
    picture(sl, T / "trial_mapping_models_francine_hour_by_hour.png", 0.4, 1.0, 8.6, 6.0); hc = hf.iloc[0]; nh = hf.time_utc.nunique(); ar = lambda zone, who, mod=N8: (lambda d: f"{km(d.min())} to {km(d.max())}")(hf[(hf.mapping_model == mod) & (hf.inputs == HO)][f"{zone}_{who}_deeper_than_0.3_m_km2"])
    text(sl, 9.2, 1.05, 3.75, 6.3, [
        f"-  The largest depth says nothing of the hours. Here every hour from {-int(hf.hours_from_landfall.min())} h before to {int(hf.hours_from_landfall.max())} h after the landfall, on the land the product maps with the mapping model (one cell per 400 m; {km(0.16 * hc.inside_cells)} km² inside the area the control points surround, {km(0.16 * hc.outside_cells)} km² outside).",
        "",
        f"-  RMSE of the depth over all hours, fed with observed levels: inside {f3(hr('inside', N8))} m (8 nearest) and {f3(hr('inside', N30))} m (all 30), all 30 lower in {'every one' if hw('inside') == nh else hw('inside')} of the {nh} hours; outside {f3(hr('outside', N8))} and {f3(hr('outside', N30))} m ({hw('outside')} of {nh}).",
        "",
        f"-  North of 30.3°N the 8 nearest are better: {f3(hr('outside_north_of_30.3N', N8))} against {f3(hr('outside_north_of_30.3N', N30))} m.",
        "",
        f"-  Fed with the forecasts 6 h ahead the numbers hardly move (inside {f3(hr('inside', N8, H6))} and {f3(hr('inside', N30, H6))} m): the mapping sets this error, not the water-level forecast.",
        "",
        f"-  Both have less flooded land than the numerical model at every hour, also days before the storm (outside: {ar('outside', 'numerical_model')} km² against {ar('outside', 'mapping_model')} and {ar('outside', 'mapping_model', N30)} km²). All 30 are closer.",
    ], size=13)

    # ---- a day without a storm
    Q1 = lambda mod, inp, zone="outside": km(qa(mod, inp, zone, "max", first=True)); AS, NO = "as it is", "nothing added"
    sl = new("A day without a storm: water on land in the mapping model")
    picture(sl, S / "trial_quiet_day_whole_grid_all_30_or_8_nearest_control_points_with_and_without_0.35m.png", 0.4, 1.0, 8.7, 6.0)
    text(sl, 9.3, 1.1, 3.6, 6.2, [
        "-  Forecast of 4 December 2026 12 UTC, 6 h ahead; no storm. Depth on the land the product would map with the mapping model, for the two mapping models, with and without the 0.35 m added to the inputs.",
        "",
        f"-  Land deeper than 0.3 m outside the area the control points surround: {Q1(N30, AS)} km² with all 30 and the 0.35 m, {Q1(N8, AS)} km² with the 8 nearest; without the 0.35 m {Q1(N30, NO)} and {Q1(N8, NO)} km².",
        "",
        f"-  Inside the area: {Q1(N30, AS, 'inside')}, {Q1(N8, AS, 'inside')}, {Q1(N30, NO, 'inside')} and {Q1(N8, NO, 'inside')} km².",
        "",
        "-  About 40% of the water outside lies north of 30.3°N (river valleys); most of the rest is coastal marsh west of 92.5°W.",
    ], size=BODY)

    # ---- is that water wrong: the numerical model at hours without a storm
    qn = qh["outside_numerical_model_deeper_than_0.3_m_km2"]; QM = lambda mod, inp: km(qa(mod, inp))
    sl = new("Is that water wrong? The numerical model at hours without a storm")
    yb = picture(sl, T / "trial_mapping_models_quiet_hours.png", 0.5, 0.95, 12.3, 4.2)
    text(sl, 0.5, yb + 0.15, 12.3, 2.2, [
        f"-  The numerical model itself has water on that land at hours without a storm: {km(qn.min())} to {km(round(qn.max(), -2))} km² deeper than 0.3 m in {len(qn)} such hours of its runs, {km(round(qn.quantile(0.25), -2))} to {km(round(qn.quantile(0.75), -2))} km² in the middle half. It depends on the rain of the days before.",
        "-  So the water of the mapping model on a quiet day lies within what the numerical model has; the mapping does not make up a flood. What it cannot do: tell a dry spell from the days after rain. It sees water levels only.",
        f"-  The 0.35 m added to the inputs is the largest term (median of 18 forecast times: {QM(N30, AS)} against {QM(N30, NO)} km² with all 30, {QM(N8, AS)} against {QM(N8, NO)} km² with the 8 nearest). It stands for sea level the numerical model lacks; far inland it has no physical reason.",
        "-  In none of the 18 forecast times was a control point outside the range of its training hours.",
    ], size=BODY)

    # ---- the map of the whole grid: one trial run
    sl = new("The map on the whole grid with all 30 control points: tried once, not in the schedule")
    yb = picture(sl, S / "trial_product_map_20261204T12_as_scheduled_8_nearest_control_points.png", 0.4, 0.95, 8.3, 2.4); picture(sl, S / "trial_product_map_20261204T12_all_30_control_points_whole_grid_not_in_the_schedule.png", 0.4, yb + 0.15, 8.3, 2.4)
    text(sl, 8.9, 1.0, 4.05, 3.6, [
        "-  The same forecast (4 December 2026 12 UTC). Top: the map as scheduled. Bottom: the trial, whole grid, ocean cut at the 200 m isobath. It ran through in 94 s (17 s as scheduled), no warning.",
        "",
        "-  Where both have a map: the marsh half is the same (0.02 m at most); land of the mapping model +0.02 m on average; water -0.005 m (1st to 99th percentile -0.14 to +0.13 m).",
    ], size=13)
    text(sl, 0.5, yb + 2.75, 12.3, 1.9, [
        "-  New on the trial map and not verified against any observation: the land outside the area the control points surround. Inland river gauges there are 1.2 to 3.5 m off the map (three gauges); the grid does not resolve those channels.",
        "-  Straight edges on the sea of the trial map: the 0.25 m step of the colour scale crossing a flat surface (neighbouring cells differ by 0.02 m at most). They are not steps of the level.",
        "-  The schedule still runs the map of the top row. The mapping model of the bottom row, its tie to the gauges and the program are ready on the server; nothing calls them.",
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

    # ---- the water on the map
    sl = new("Water on the map: the level of rivers, lakes and bays, tied to the gauges")
    yb = picture(sl, T / "trial_scheduled_map_20261203T00.png", 0.5, 0.9, 12.3, 3.4)
    text(sl, 0.5, yb + 0.15, 12.3, 3.0, [
        "-  Until 2 December the map showed the depth on land only. Now the cells of water carry a water level (m NAVD88) from the mapping model: 4,525 km\u00b2 on the side of the land model (rivers, lakes, channels; the Mississippi is there) and 15,839 km\u00b2 on the side of the ocean model (bays, the sea near the shore).",
        "-  Tied to the gauges: at each gauge standing in the water the fixed difference between the observed level and the mapping model (median of the 22 replayed times) is carried along the water to the cells, weight 1 / (distance + 1 km)\u00b2; away from the gauges it fades to the median of all (20 km, a choice). About 27 gauges and 63 marsh gauges that stand in the water.",
        "-  Check at three replayed times, a gauge left out and its difference brought from the others: the mean error goes from 0.10 to 0.16 m too low to within 0.06 m; the RMSE of a gauge stays where it was (0.13 to 0.15 m, median of the gauges). The differences are local.",
        "-  The difference is fixed, not that of the hour. On the ocean side half of the cells lie more than 13 km from a gauge used; nothing can check them.",
        "-  In the scheduled runs since 2 December 2026 18 UTC.",
    ], size=BODY)

    # ---- error at the gauges by kind of day and type of station (three kinds of day)
    et = pd.read_csv(S / "floodmap_trial_error_by_kind_of_day_and_type_of_station_floodway_from_its_gauges.csv"); eb = pd.read_csv(S / "floodmap_trial_error_by_kind_of_day_and_type_of_station.csv"); pick = lambda d, k, t: d[(d.kind_of_day == k) & (d.type_of_station == t)].iloc[0]
    TYPE = [("marsh", "Marsh"), ("tide gauge", "Tide gauge"), ("estuary / tidal channel", "Estuary / tidal channel"), ("lake", "Lake"), ("river / canal", "River / canal"), ("gauges in the water, all types", "All gauges in the water")]; RC, ALLW = TYPE[4][0], TYPE[5][0]
    NOCP = "river / canal without Chicot Pass near Myette Point near Charenton, LA"; K3 = [("ordinary days", "Ordinary days"), ("high water without a hurricane", "High water, no hurricane"), ("Francine", "Hurricane Francine")]

    def four(d, k, t):
        r = pick(d, k, t); ncp = r.gauges_not_control_points
        return [f"{int(r.gauges)} ({int(r['values']):,})", f2(r.rmse_m), sg(r.mean_error_m), f"{f2(r.rmse_not_control_points_m)} ({int(ncp)})" if ncp == ncp else "-"]

    sl = new("Error of the map at the gauges, by kind of day and type of station")
    text(sl, 0.5, 0.9, 12.3, 0.6, "Level of the map minus the level observed afterwards, 6 h ahead, at the 22 replayed forecast times of 2024 and 2025. Types of station as in the evaluation of the water-level model. Marsh: the marsh level at the gauge. In the water: the level of the 400 m block the gauge stands in.", size=13)
    cols = [(0.5, 2.5, L)] + [(3.05 + 3.27 * k + dx, w, R) for k in range(3) for dx, w in ((0.0, 1.0), (1.02, 0.6), (1.64, 0.68), (2.34, 0.88))]
    head = [["Type of station", ""]] + [h_ for _ in K3 for h_ in (["Gauges", "(values)"], ["RMSE", "(m)"], ["Mean", "(m)"], ["Others*", "(gauges)"])]
    for k, (kind, lab) in enumerate(K3):
        text(sl, 3.05 + 3.27 * k, 1.6, 3.22, 0.3, f"{lab} ({int(pick(et, kind, 'marsh').forecast_times)} times)", size=12.5, bold=True, align=C)
    rows = [[lab] + [c for kind, _ in K3 for c in four(et, kind, t)] for t, lab in TYPE]
    rows += [["Before the floodway change:"] + [""] * 12] + [[lab] + [c for kind, _ in K3 for c in four(eb, kind, t)] for t, lab in TYPE[4:]]
    yb = table(sl, 1.92, cols, head, rows, size=12.5, step=0.3)
    now = [pick(et, k, RC).rmse_m for k, _ in K3]; bef = [pick(eb, k, RC).rmse_m for k, _ in K3]; now1 = [pick(et, k, NOCP).rmse_m for k, _ in K3]; bef1 = [pick(eb, k, NOCP).rmse_m for k, _ in K3]
    calm = [pick(et, k, t).rmse_m for k, _ in K3[:2] for t, _ in TYPE[:5]]; storm = [pick(et, "Francine", t).rmse_m for t, _ in TYPE[:5]]; lk = pick(et, "Francine", "lake")
    text(sl, 0.5, yb + 0.12, 12.3, 1.9, [
        f"-  Floodway change: the Atchafalaya floodway takes the level of its own gauges (3 December 2026, slides after). River / canal on ordinary and high-water days: {f2(bef[0])} to {f2(now[0])} m. All of it is one gauge, Chicot Pass in the Atchafalaya floodway (1.20 to 0.09 m). It is now one of the gauges that give the level there, so this is not an independent check; without it {f2(bef1[0])} to {f2(now1[0])} m and {f2(bef1[1])} to {f2(now1[1])} m. Nothing else changed.",
        f"-  Outside a hurricane {f2(min(calm))} to {f2(max(calm))} m for every type; in Francine {f2(min(storm))} to {f2(max(storm))} m. The lakes are worst ({lk.largest_at.split(' (')[0]}: {abs(lk.largest_error_m):.2f} m too low before the landfall). 5 to 10 gauges per type stand in the water, so one gauge moves a number.",
        "-  * Others: the gauges that are not control points of the mapping model, so their own forecast does not drive the map there; RMSE (number of gauges). In the water the level is tied to every gauge with its difference at the other replayed times; the numbers say how steady that difference is, not how good the map is between the gauges.",
    ], size=13)

    # ---- the same, the forecast times split the way they were picked (five kinds of day)
    e5 = pd.read_csv(S / "floodmap_trial_error_by_kind_of_day_and_type_of_station_five_kinds_floodway_from_its_gauges.csv")
    K5 = [("ordinary (median of the days)", "Ordinary days"), ("picked by date across the seasons", "Picked by date"), ("high water (85th percentile of the days)", "High water"), ("highest water", "Highest water"), ("Francine", "Francine")]
    sl = new("The same error, the 22 forecast times split the way they were picked")
    text(sl, 0.5, 0.9, 12.3, 0.6, "Ordinary: four days at the median of the daily water on the marsh. High water: four days at its 85th percentile. Highest water: the five highest days away from the times already replayed. Picked by date: the six of the first nine replays that are not of Francine (high water, low water, a summer day). 6 h ahead, level of the map minus observed.", size=13)
    cols = [(0.5, 2.45, L)] + [(3.0 + 1.97 * k + dx, w, R) for k in range(5) for dx, w in ((0.0, 0.62), (0.64, 0.6), (1.26, 0.66))]
    head = [["Type of station", ""]] + [h_ for _ in K5 for h_ in (["Values", ""], ["RMSE", "(m)"], ["Mean", "(m)"])]
    for k, (kind, lab) in enumerate(K5):
        text(sl, 3.0 + 1.97 * k, 1.75, 1.92, 0.3, f"{lab} ({int(pick(e5, kind, 'marsh').forecast_times)} times)", size=12.5, bold=True, align=C)
    rows = [[lab] + [c for kind, _ in K5 for c in (f"{int(pick(e5, kind, t)['values']):,}", f2(pick(e5, kind, t).rmse_m), sg(pick(e5, kind, t).mean_error_m))] for t, lab in TYPE]
    yb = table(sl, 2.07, cols, head, rows, size=12.5, step=0.32); mx = max(abs(pick(e5, k, t).mean_error_m) for k, _ in K5 for t, _ in TYPE); m5 = [pick(e5, k, "marsh").rmse_m for k, _ in K5]; w5 = [pick(e5, k, ALLW).rmse_m for k, _ in K5]
    text(sl, 0.5, yb + 0.2, 12.3, 2.2, [
        f"-  On the marsh the error grows with the water: {f2(m5[0])} m on ordinary days, {f2(m5[2])} m at high water, {f2(m5[3])} m on the highest days, {f2(m5[4])} m in Francine.",
        f"-  In the water it does not, outside a hurricane: {f2(min(w5[:4]))} to {f2(max(w5[:4]))} m in the four groups, {f2(w5[4])} m in Francine. There the map is tied to the gauges, and what is left is how much a gauge moves against the mapping model from one day to another.",
        f"-  The mean error stays within {mx:.2f} m in every group and type: the map is not low or high as a whole. Where it is low is where the surge is highest (slides before), which a mean over all gauges does not show.",
        "-  Values: gauge times forecast time. With the Atchafalaya floodway taking the level of its gauges; one gauge across a flood gate from the water of its block is not compared.",
    ], size=BODY)

    # ---- the Atchafalaya floodway: why and what
    sl = new("Atchafalaya floodway: the water level from its own gauges")
    picture(sl, S / "floodway_in_the_product_before_and_after.png", 0.5, 0.95, 5.6, 6.4)
    text(sl, 6.3, 1.1, 6.55, 6.2, [
        "-  The Louisiana grid has no inflow on the Atchafalaya. The numerical model has no river stage in the floodway, and neither has the mapping model trained on it: at Chicot Pass the map was 1.45 m off (mean 1.26 m too low; hourly forecasts of 2024 and 2025).",
        "",
        "-  Now, between 29.70 and 30.00\u00b0N (742 km\u00b2: 652 km\u00b2 of land, 90 km\u00b2 of water), the level comes from the forecasts of the water-level model at 8 gauges of the floodway with a NAVD88 datum, weight 1 / distance\u00b2. Land: depth = level minus ground. Made when at least 6 of the 8 have a forecast (98% of the hours of 2024 and 2025).",
        "",
        "-  High river of 7 June 2025, 6 h ahead (top): land of the zone deeper than 0.3 m 60 to 650 km\u00b2, median depth 0.10 to 1.76 m; the two gauges in the zone read 2.7 and 3.1 m. Francine (bottom): 54 to 47 km\u00b2; the river was low.",
        "",
        "-  In the scheduled product since 3 December 2026 00 UTC. Nothing changes outside the zone.",
        "",
        "-  North of 30.0\u00b0N the map is as before, 1 to 2 m low at high river, so there is a step along that line. Reason on the next slide.",
    ], size=BODY)

    # ---- the floodway: the checks
    lo6 = pd.read_csv(S / "floodway_trial_left_out_gauges.csv").set_index("gauge"); rt = pd.read_csv(S / "floodway_real_time_scored_forecasts.csv"); rt = rt[rt.observed_m.notna()]; rms = lambda x: float((x ** 2).mean() ** 0.5); nrt = rt.forecast_time.nunique(); rows = []; own6 = []; out6 = {}
    for _, g in rt.drop_duplicates("gauge").sort_values("lat", ascending=False).iterrows():
        s = rt[rt.gauge == g.gauge]; own = [100 * rms(s[s.lead_h == h_].forecast_m - s[s.lead_h == h_].observed_m) for h_ in (1, 3, 6)]; s6 = s[s.lead_h == 6]; e = s6.from_the_other_gauges_m - s6.observed_m; own6.append(own[2]); out6[g.gauge] = rms(e)
        rows.append([g.gauge, "north of the zone" if g.lat > 30.0 else "in the zone" if g.lat > 29.7 else "outlet, south edge"] + ([f2(lo6.loc[g.gauge, "rmse_m"]), sg(lo6.loc[g.gauge, "mean_error_m"])] if g.gauge in lo6.index else ["-", "-"]) + [f"{v:.1f}" for v in own] + [f2(rms(e)), sg(e.mean())])
    sl = new("The floodway: what a gauge left out says")
    text(sl, 0.5, 0.9, 12.3, 0.6, "A gauge is left out and its level made from the other gauges, as for a cell between the gauges. Left: hourly records since 2016, observed levels, all stages of the river. Right: the scheduled forecasts of the trial that have been scored, a low river.", size=13)
    cols = [(0.5, 2.2, L), (2.75, 2.0, L), (5.0, 0.9, R), (5.95, 0.9, R), (7.45, 0.75, R), (8.25, 0.75, R), (9.05, 0.75, R), (10.5, 0.95, R), (11.5, 0.95, R)]
    head = [["Gauge", "(north to south)"], ["Where", ""], ["RMSE", "(m)"], ["Mean", "(m)"], ["1 h", "(cm)"], ["3 h", "(cm)"], ["6 h", "(cm)"], ["RMSE", "(m)"], ["Mean", "(m)"]]
    for x, w, lab in ((4.2, 2.7, "Left out, records since 2016"), (6.9, 2.95, f"Trial: its own forecast, {nrt} times"), (9.9, 2.6, "Trial: left out, 6 h ahead")):
        text(sl, x, 1.6, w, 0.3, lab, size=12.5, bold=True, align=R)
    yb = table(sl, 1.92, cols, head, rows, size=13, step=0.32)
    text(sl, 0.5, yb + 0.2, 12.3, 2.3, [
        f"-  The two gauges inside the zone are met from the others to {f2(lo6.loc['Chicot Pass', 'rmse_m'])} and {f2(lo6.loc['Buffalo Cove', 'rmse_m'])} m over the records since 2016; with the hourly forecasts of 2024 and 2025 to 0.12 and 0.14 m, the same at 1, 3 and 6 h; in the trial to {f2(out6['Chicot Pass'])} and {f2(out6['Buffalo Cove'])} m.",
        "-  North of 30.0\u00b0N they are not (0.65 to 1.42 m): the backwater lakes (Lake Pelba, Arm of Grand Lake) stand higher than the channel beside them (Butte La Rose, Bayou Darby), and a gauge of one says nothing of the other. That is why the zone ends at 30.0\u00b0N; the line itself is a choice.",
        f"-  The forecast at the gauges themselves is not the limit: {min(own6):.1f} to {max(own6):.1f} cm at 6 h.",
        "-  Not verified: the depth on the land of the floodway (no gauge stands on it; level minus the ground of the grid); the east side, which has no gauge with a known datum; real time at high river.",
    ], size=BODY)

    # ---- the first scheduled map with the floodway, and the page
    sl = new("The first scheduled map with the floodway")
    picture(sl, T / "trial_floodway_first_scheduled_map.png", 0.5, 1.0, 7.6, 5.9)
    text(sl, 8.35, 1.2, 4.5, 6.0, [
        "-  Forecast of 3 December 2026 00 UTC: started by the schedule, map ready 3 minutes later, no warning, all 8 gauges of the floodway at every lead.",
        "",
        "-  In the zone, 6 h ahead: water level 0.34 to 0.56 m (the run before: -0.20 to 1.82 m); at Chicot Pass 0.48 m against 0.11 m. The river is low, so the land stays dry in both: 4.5 km\u00b2 deeper than 0.3 m.",
        "",
        "-  North of 30.0\u00b0N the map is as before (the mapping model): there it is still 1 to 2 m low when the river is high.",
    ], size=BODY)

    # ---- the page to read the map
    sl = new("A page to read the map: click a place, get its level for the next 6 hours")
    picture(sl, T / "trial_page_scheduled_run_opened.png", 0.4, 1.1, 8.2, 6.0)
    text(sl, 8.85, 1.1, 4.1, 6.2, [
        "-  Click a gauge or any place: its water level (on the water) or depth (on land) now and 1 to 6 h ahead.",
        "",
        "-  Dark band, the range: 8 times in 10 the observed level was this close to the map at a gauge left out, over the 22 replayed times. Light band, the envelope: the largest excess and shortfall the gauges around the place have had at those times.",
        "",
        "-  On it: the newest scheduled run, the last scheduled run that can be compared with observations, and five replayed times (Francine, high water, ordinary days, high river).",
        "",
        "-  Circles: the level observed, also after the forecast time where it is known (here Company Canal near Lockport, forecast of 3 December 06 UTC).",
        "",
        "-  A private page of the author, not part of the product. It does not follow the schedule: it is made again by hand when a newer run is wanted.",
    ], size=13)

    # ---- a scheduled map against the level observed afterwards
    ob = pd.read_csv(S / "floodmap_page_scheduled_20261203T06_level_against_observed.csv", dtype={"station_id": str}); rm = lambda q: float((q ** 2).mean() ** 0.5); oo, oc = ob[~ob.control_point], ob[ob.control_point]; g6 = oo.groupby("station_id").error_m; one = lambda sid: oo[oo.station_id == sid].error_m
    sl = new("A scheduled map checked the same day: forecast of 3 December 2026 06 UTC")
    picture(sl, T / "trial_scheduled_map_against_observed_levels.png", 0.5, 1.1, 7.2, 5.9)
    text(sl, 8.0, 1.2, 4.9, 6.0, [
        "-  The marsh gauges are not real-time, so the depth on the marsh cannot be checked the same day. The gauges standing in the water can: the readings of the next run are the observation.",
        "",
        f"-  {oo.station_id.nunique()} gauges that are not control points, now to 6 h ahead ({len(oo)} values): RMSE {rm(oo.error_m):.2f} m, mean error {oo.error_m.mean():+.2f} m, median gauge {g6.apply(rm).median():.2f} m. At {oc.station_id.nunique()} control points {rm(oc.error_m):.2f} m; the map is tied to them.",
        "",
        f"-  At most gauges the error hardly changes with the hours ahead: it belongs to the place more than to the forecast (two drift: Bayou Teche at Calumet, Caillou Lake). Largest: Wilkinson Bayou {one('292939089544400').mean():+.2f} m, Lake Cataouatche {one('2951190901217').mean():+.2f} m, Northeast Bay Gardene {one('07374527').mean():+.2f} m.",
        "",
        "-  One run, on a quiet day with low water: it shows that the chain gives the level of an ordinary day at places it was not tied to. It says nothing about a storm.",
    ], size=BODY)

    # ---- 7 the forecast behind the maps
    sl = new("The water-level forecast behind the maps")
    picture(sl, T / "trial_forecast_rmse_by_lead.png", 0.5, 1.1, 7.0, 5.6); v = lambda grp, h, k="rmse_cm": bm.loc[(grp, h), k]
    WR = "2026-12-02 12:00:00"; w = lambda h: bf[(bf.stations == mg) & (bf.lead_h == h) & (bf.forecast_time_utc != WR)].rmse_cm.mean(); bad = bf[(bf.stations == mg) & (bf.lead_h == 6) & (bf.forecast_time_utc == WR)].rmse_cm.iloc[0]
    rs = pd.read_csv(S / "floodmap_trial_forecast_score_20261202T00_scored_a_day_later.csv"); rs = rs[(rs.lead_h == 6) & (rs.stations == mg)].set_index("gauges").rmse_cm
    text(sl, 7.9, 1.05, 5.0, 6.2, [
        "-  What goes into the maps can be checked a few hours later, once the forecast hours have been observed.",
        "",
        f"-  {NUM[nt]} forecast times, {day(bf.forecast_time_utc.min())} to {day(bf.forecast_time_utc.max())} 2026: RMSE at the 30 control points {v(cp, 1):.1f} cm at 1 h, {v(cp, 3):.1f} cm at 3 h, {v(cp, 6):.1f} cm at 6 h; at the 146 gauges behind the marsh level {w(1):.1f}, {w(3):.1f} and {w(6):.1f} cm without the forecast of 2 December 12 UTC (with it, the blue line: {v(mg, 6):.1f} cm at 6 h).",
        "",
        f"-  That one started from a wrong reading of a river gauge (Tickfaw River at Holden: 12.7 m instead of 5.9 m) and was 6.6 m off there at 6 h. That alone puts the RMSE of the 146 at {bad:.0f} cm (the upper edge of the band).",
        "",
        f"-  The forecast of 2 December 00 UTC was right and is scored against the wrong reading: {rs['as scored']:.0f} cm as scored, {rs['without USGS 07376000']:.1f} cm without that gauge. It was scored a day later (the data service did not answer at its time) and is not in the figure.",
        "",
        f"-  At the control points the forecast is slightly low, by {-v(cp, 6, 'mean_error_cm'):.1f} cm at 6 h.",
        "",
        f"-  {NUM[len(sch)]} of them were issued by the schedule in real time ({dh(sch.forecast_time_utc.min())} to {dh(sch.forecast_time_utc.max())}): {sch.rmse_cm.min():.1f} to {sch.rmse_cm.max():.1f} cm at 6 h at the control points. The others were made afterwards, with the readings complete. Each is scored by itself, 7 h 20 min after it is issued.",
    ], size=13)

    # ---- a wrong reading in two maps, and the jump check tried for it
    sl = new("A wrong reading went into two scheduled maps; a check for it")
    picture(sl, S / "reading_jump_check_trial.png", 0.4, 1.0, 7.9, 6.2)
    text(sl, 8.5, 1.1, 4.4, 6.2, [
        "-  (a) 2 December 2026: a river gauge read 12.7 m instead of 5.85 m for 13 hours. The river has been that high, so the check of the map program let it pass at 11 of the 14 lead times of the runs of 06 and 12 UTC.",
        "",
        "-  (c) On those maps the marsh level moved by up to 0.19 m; the land deeper than 0.1 m was 8 to 12 % less than without the gauge (run of 12 UTC: 1,173 to 1,340 km\u00b2 against 1,277 to 1,474 km\u00b2).",
        "",
        "-  Rule tried: a gauge is marked when, in the 72 h before the forecast time, its hourly level rose or fell within one hour by more than twice the largest rise (fall) of its own record of 2010 to 2023, and by more than 0.5 m. A marked gauge counts as missing; its value comes from the other gauges.",
        "",
        "-  (b) Records of 2024 to 2026, 153 gauges: the rule marks 1 event, a sensor that failed in Francine. With 1.5 times it marks 3, one of them a real flood; one limit of 1 m for all gauges marks 105.",
    ], size=13)

    # ---- the two checks of the readings in the scheduled runs
    sl = new("Two checks of the readings in the scheduled runs, from the forecast of 3 December 18 UTC")
    text(sl, 0.5, 1.05, 5.9, 0.4, "What runs", size=16, bold=True)
    text(sl, 0.5, 1.6, 5.9, 5.6, [
        "-  Single spikes are removed before the model: a reading more than 0.5 m from both its neighbours, while those two agree. In the runs tried: 9 to 10 readings at 3 to 5 gauges, the forecast changes at 2 to 4 stations by up to 0.03 m.",
        "",
        "-  Then the jump check. The map is made from the checked copy; the forecast is kept and scored as the model made it. If the check fails, the map is made from the forecast as it is and the log says so.",
        "",
        "-  On the saved forecast of 2 December 12 UTC the gauge is marked (+4.23 m in an hour, limit +1.55 m) and the map equals, cell by cell, the one made by hand without the gauge.",
        "",
        "-  The 35 forecasts kept since 18 November: two gauges marked, both with wrong readings (Tickfaw River at Holden, Wolf River near Landon); no real change marked.",
        "",
        "-  The first scheduled run with both checks is that of 3 December 18 UTC, after this deck was made.",
    ], size=BODY)
    text(sl, 6.95, 1.05, 5.9, 0.4, "What it costs, and what it does not catch", size=16, bold=True)
    text(sl, 6.95, 1.6, 5.9, 5.6, [
        "-  A real rise faster than twice the fastest of 14 years (a levee breach, a gate) would take the gauge out of the map for 72 hours.",
        "",
        "-  A marked gauge stays out until its jump is 72 hours old, also when the reading came back after an hour: Tickfaw River at Holden is out until 5 December 02 UTC, although its reading has been right since 2 December 16 UTC.",
        "",
        "-  Not caught: a sensor that sticks or drifts slowly, a jump across missing hours, a jump older than 72 hours.",
        "",
        "-  A gauge whose own record holds wrong readings has loose limits (two navigation locks of the Pearl River: 3.9 m in an hour).",
        "",
        "-  The four settings (twice, 0.5 m, 72 hours, limits from 2010 to 2023) are first choices, not tuned: one failed sensor and two wrong readings are all they have met.",
    ], size=BODY)

    # ---- the error analysis: one line per link of the chain
    sl = new("Error analysis: one line per link of the chain")
    cols = [(0.5, 3.0, L), (3.6, 3.3, L), (7.0, 3.2, L), (10.3, 2.6, L)]; head = ["Link of the chain", "Set against", "Error (RMSE unless said otherwise)", "Reading"]
    rows = [
        [["1  Water-level forecast", "    (mean of five LSTMs)"], ["levels observed at the 30 control", f"points, {nt} forecast times of the trial"], [f"{v(cp, 1):.1f} / {v(cp, 3):.1f} / {v(cp, 6):.1f} cm", "1 / 3 / 6 h ahead"], ["small; it lags when the", "water rises fast"]],
        [["2  Mapping model alone", "    (fed with observed levels)"], ["numerical model, land, every hour", f"of Hurricane Francine ({hf.time_utc.nunique()} hours)"], [f"{f2(hr('inside', N8))} m inside the area the", f"control points surround, {f2(hr('outside', N8))} m outside"], ["the largest term against", "the numerical model"]],
        [["3  Mapping model in the chain", "    (fed with the forecast 6 h ahead)"], ["the same", ""], [f"{f2(hr('inside', N8, H6))} m inside,", f"{f2(hr('outside', N8, H6))} m outside"], ["the forecast adds nothing:", "the mapping is the limit"]],
        [["4  The same, largest depth of the", "    storm (form of Bao et al.)"], ["numerical model, land with a", "mapping model, whole grid"], [f"Ida {f2(pm(ip, LND, OBS, N8))} m (observed levels);", f"Francine {F3(LND, N8)} m (1 / 3 / 6 h)"], ["flood peak 60 to 70% of", "the numerical model's"]],
        [["5  Numerical model", "    against the gauges"], ["levels observed at the gauges", ""], ["its level zero is 0.35 m low", ""], ["a fixed 0.35 m is added to the", "inputs of the mapping model"]],
        [["6  Map on the marsh (level", "    fitted on observations)"], ["depth observed at the marsh gauges,", "22 replayed forecast times, 6 h ahead"], ["0.05 to 0.18 m on 19 of the 22;", "0.23 to 0.40 m when the water rises fast"], ["between the gauges;", "there the forecast lags"]],
        [["7  Map on the water", "    (tied to the gauges)"], ["levels observed at gauges in the", "water, the same 22 times"], [f"{f2(pick(et, K3[1][0], ALLW).rmse_m)} to {f2(pick(et, K3[0][0], ALLW).rmse_m)} m outside a hurricane,", f"{f2(pick(et, 'Francine', ALLW).rmse_m)} m in Francine"], ["how steady a gauge is", "against the mapping model"]],
        [["8  Map where the surge", "    is highest"], ["marsh gauges with more than", "1.2 m observed, ten storms"], ["0.8 to 1 m too low in Francine, 0.2 to", "0.6 m in six of seven other storms"], ["the largest error of", "the product"]],
    ]
    yb = table(sl, 1.0, cols, head, rows, size=12.5, step=0.3)
    text(sl, 0.5, yb + 0.15, 12.3, 1.9, [
        "-  Lines 1 to 4 are against the numerical model, lines 6 to 8 against observations. The water-level forecast (centimetres) is not what limits the map; the mapping from the levels to the land is (0.2 m every hour, 0.3 m at the peak), and in a hurricane the level where the surge is highest (up to 1 m).",
        f"-  With all 30 control points for every cell line 2 becomes {f2(hr('inside', N30))} and {f2(hr('outside', N30))} m, line 4 {f2(pm(ip, LND, OBS, N30))} m for Ida and {F3(LND, N30)} m for Francine. Not in the schedule.",
        "-  No line can be written for: land that floods by rainfall (no observation of depth), the land outside the area the control points surround against observations, the inside of the leveed areas (no map).",
    ], size=13)

    # ---- 8 the trial
    sl = new("The trial: every 6 hours, unattended, until 14 December")
    yb = picture(sl, T / "trial_two_days.png", 0.5, 0.9, 12.3, 3.5)
    text(sl, 0.5, yb + 0.1, 12.3, 3.0, [
        "-  At 00, 06, 12 and 18 UTC: the water-level model, then the map (depth on land and water level on the water, 100 m grid, 1 to 6 h ahead).",
        "-  A gauge without a forecast or with an implausible level is left out and its value taken from the other gauges; the run says so.",
        "-  The schedule has started by itself twelve times so far (30 November 18 UTC to 3 December 12 UTC), 2 to 6 minutes each. Once 7 of the 30 control points had no reading at the forecast time; the run said so and the map was made.",
        "-  A wrong reading passed that check: on 2 December a river gauge read 12.7 m instead of 5.9 m for 13 hours, a level this river has reached. In two runs the marsh level moved by up to 0.2 m. From the forecast of 3 December 18 UTC single spikes of the readings are removed and a gauge whose level jumps as it never did in 2010 to 2023 is left out.",
        "-  Added while it runs: the ground of the marsh from the surveyed gauges (2 December 00 UTC), the water level on the water (2 December 18 UTC), the Atchafalaya floodway from its gauges (3 December 00 UTC), the two checks of the readings (3 December 18 UTC). The two maps above: depth on land only.",
        "-  Everything is kept (maps, inputs, scores), so the two weeks can be set against the marsh observations once they are published.",
    ], size=BODY)

    # ---- 9 what can be said
    sl = new("What can be said, and what cannot")
    text(sl, 0.5, 1.05, 5.9, 0.4, "Holds", size=16, bold=True)
    text(sl, 0.5, 1.6, 5.9, 5.6, [
        "-  The chain from the gauges to a map runs by itself (twelve scheduled runs so far) and survives missing readings.",
        "",
        "-  On the marsh the RMSE of the depth is 0.05 to 0.18 m between the gauges on 19 of 22 replayed forecast times, and the map is no longer too dry.",
        "",
        "-  In Hurricane Francine, 6 h ahead, the RMSE of the depth is 0.16 to 0.40 m (three forecast times around landfall).",
        "",
        "-  Ten storms through the marsh half (nine left out of the fit in turn, and Francine): RMSE of the largest depth 0.15 to 0.54 m.",
        "",
        "-  The water levels fed to the maps are forecast to a few centimetres.",
        "",
        f"-  Against the numerical model the mapping model gives the depth on land to {f2(hr('inside', N8))} m hour by hour through Francine ({f2(pm(fp, LND, '6-h', N8))} to {f2(pm(fp, LND, '1-h', N8))} m for the largest depth); fed with the 6 h forecast or with observed levels, the same.",
        "",
        f"-  At the gauges standing in the water the level of the map is right to {f2(pick(et, K3[1][0], ALLW).rmse_m)} to {f2(pick(et, K3[0][0], ALLW).rmse_m)} m (RMSE) on ordinary and high-water days, {f2(pick(et, 'Francine', ALLW).rmse_m)} m in Francine; on a scheduled map checked the same day (3 December 06 UTC, {oo.station_id.nunique()} gauges that are not control points) to {rm(oo.error_m):.2f} m.",
        "",
        "-  Atchafalaya floodway south of 30.0°N: a gauge left out is met to 0.12 to 0.14 m from the others (map before: 1.45 m at Chicot Pass).",
    ], size=13)
    text(sl, 6.95, 1.05, 5.9, 0.4, "Open", size=16, bold=True)
    text(sl, 6.95, 1.6, 5.9, 5.3, [
        "-  Where the surge is highest the map is too low: 0.8 to 1 m in Francine, 0.2 to 0.6 m in six of the seven storms left out of the fit. More inputs and a second, upper map remove a part of it only.",
        "",
        "-  When the water rises fast the 6 h water-level forecast lags (Francine before landfall, 10 April 2024): RMSE 0.23 to 0.40 m.",
        "",
        "-  Only the marsh has observations of depth, and not in real time: the depth of today's map cannot be checked today. On land that floods by rainfall nothing has been checked; inside the levees there is no map.",
        "",
        "-  The corrected ground of the marsh rests on limits of 0.3 and 0.7 m that the gauges cannot test. On quiet days the mapping-model part shows water on land within what the numerical model has on such days; it cannot tell a dry spell from the days after rain.",
        "",
        "-  Atchafalaya floodway: north of 30.0°N the map is still 1 to 2 m low at high river, with a step along that line; the depth on its land is not verified; in real time only a low river has been seen.",
        "",
        "-  Wrong readings: single spikes and jumps are caught from 3 December 18 UTC, with limits that are first choices (two wrong readings met so far, no real fast rise). A sensor that sticks or drifts slowly still passes.",
        "",
        "-  The mapping-model part has one unseen storm (Francine). Louisiana only; the Texas and Galveston grids are not started.",
    ], size=13)

    prs.save(a.out); print("->", a.out, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
