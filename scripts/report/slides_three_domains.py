"""Deck for the group meeting of 17 December 2026: the flood map of the three domains, as it is.

Order: one forecast, three maps; how the map of each domain is made; the water-level forecast and its error; where the error
comes from; the map against the numerical model in the form of Bao et al. (2025) (Fig. 3, Fig. 4, Table 1) for Louisiana100m
(Hurricane Francine, forecasts 1 to 6 h ahead), Galveston100m (Hurricane Nicholas, not in the fit) and Texas100m (Hurricane
Harvey, the run of the fit); the map against observations; the rivers of Galveston100m and Texas100m between gauges; the map
of Nicholas and the river level between gauges checked at the water-level gauges of Harris County; the
mapping model of Louisiana trained on one storm or on both; the ensemble of atmospheric forecast products (test storms, flood
map of Francine, real time, the page); what can and cannot be said; questions for the group.
Only the product as it is shown on the page of the three domains; nothing on earlier fits or on what was tried.
Same style as the other decks: white background, black Times New Roman, no title page, no page numbers.
Input : deliverables/35_floodmap/, deliverables/39_ensemble/, deliverables/41_forecast_error_analysis.png; the numbers are
        those of deliverables/35_floodmap.md, 39_ensemble.md and 41_forecast_error_analysis.md (the tables in the form of the
        paper are read from the csv files)
Output: deliverables/42_three_domains.pptx (24 pages; on 16 December 2026 written with --out to
        42_three_domains_with_harris_county_gauges.pptx, because the 21-page deck was open in PowerPoint)
Usage : python slides_three_domains.py [--out FILE]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

from slides_figures import picture, text
from slides_partners import L, table

REPO = Path(__file__).resolve().parents[2]
D = REPO / "deliverables"; S = D / "35_floodmap"; E = D / "39_ensemble"
BODY = 14; C = PP_ALIGN.CENTER
FR = "as_in_the_paper_francine_flood_map_product_against_numerical_model_raised_by_0p35m_whole_grid"
GA = "galveston_nicholas_27_control_points_every_cell_uses_all"
TX = "texas_harvey_mapping_model_fitted_on_harvey_18_control_points"


def bullets(lines):
    out = []
    for k, s in enumerate(lines):
        out += ([""] if k else []) + ["-  " + s]
    return out


def paper_table(sl, x, y, f, fed):
    """Table 1 of the paper from metrics.csv of p2m_paper_format.py: entire area and land, cells with a mapping model."""
    m = pd.read_csv(S / f); m = m[m.cells == "cells with a mapping model"]; cols = [(x, 2.25, L), (x + 2.25, 0.95, C), (x + 3.2, 0.95, C), (x + 4.15, 0.95, C)]; km = lambda v: f"{v:,.0f}"
    for grp, name in (("entire area (land and water)", "Entire area (land and water)"), ("land", "Land")):
        a, b = (m[(m.group == grp) & (m.input == i)].iloc[0] for i in fed)
        rows = [["NSE", "-", f"{a.nse:.2f}", f"{b.nse:.2f}"], ["RMSE (m)", "-", f"{a.rmse_m:.2f}", f"{b.rmse_m:.2f}"],
                ["Averaged flood peak (m)", f"{a.averaged_flood_peak_numerical_model_m:.2f}", f"{a.averaged_flood_peak_mapping_model_m:.2f}", f"{b.averaged_flood_peak_mapping_model_m:.2f}"]]
        rows += [[f"Flooded area > {t} m (km²)", km(a[f"above_{t}m_numerical_model_km2"]), km(a[f"above_{t}m_mapping_model_km2"]), km(b[f"above_{t}m_mapping_model_km2"])] for t in ("0.1", "0.5", "1.0", "1.5", "2.0", "3.0")]
        y = table(sl, y, cols, [f"{name} ({a.area_km2:,.0f} km²)", ["Numerical", "model"], ["P2M, model", "levels"], ["P2M, observed", "levels"]], rows, size=10, step=0.235) + 0.12
    return y


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(D / "42_three_domains.pptx")); a = ap.parse_args()
    assert not (Path(a.out).parent / ("~$" + Path(a.out).name)).exists(), "the deck is open in PowerPoint"
    prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5); blank = prs.slide_layouts[6]

    def new(title):
        sl = prs.slides.add_slide(blank); text(sl, 0.5, 0.3, 12.3, 0.5, title, size=20, bold=True); return sl

    # ---- 1 one forecast, three maps
    sl = new("One water-level forecast, three flood maps")
    picture(sl, S / "floodmap_three_domains_demo_page_whole_coast_forecast_of_20261216T12.png", 0.4, 1.0, 6.9, 6.2)
    text(sl, 7.4, 1.15, 5.5, 6.0, bullets([
        "One forecast of the water level at the gauges (LSTM, mean of five models, 1 to 6 h ahead) drives a flood map in each of the three 100 m domains: Louisiana100m, Galveston100m, Texas100m.",
        "In each domain a mapping model (P2M, after Bao et al. 2025) turns the levels at its control points into a map of the whole grid: water depth on land, water level on the water.",
        "Gauges with a forecast / control points: 197 / 30 in Louisiana100m, 142 / 27 in Galveston100m, 80 / 18 in Texas100m.",
        "Where two grids overlap, a cell shows the domain whose grid edge is farther away; the two maps are not blended.",
        "Made by hand for 16 December 2026, 12 and 18 UTC, on a private page. Not an operational product.",
    ]), size=BODY)

    # ---- 2 how the map of each domain is made
    sl = new("How the map of each domain is made")
    cols = [(0.5, 2.6, L), (3.2, 3.3, L), (6.6, 3.2, L), (9.9, 3.0, L)]
    table(sl, 1.15, cols, ["", "Louisiana100m", "Galveston100m", "Texas100m"], [
        ["Numerical runs the mapping model is fitted on", ["Ida, 11 experiments (2,915 h); operational", "forecasts (2,790 h); Francine hindcast (241 h)"], ["Harvey run of Daoyang (1,440 h) and 33", "operational forecast cycles; 3,849 h in all"], ["Harvey run of Ziyan (264 h)", ""]],
        ["Control points", "30", ["27: 18 by the rule of Louisiana and 9 inland", "gauges where run and observations agree"], "18"],
        ["Land with a mapping model", "40,376 km²", "13,161 km²", "7,882 km²"],
        ["Level added back to the inputs", ["0.35 m (the sea of the numerical model", "lies that much below the observed one)"], ["none (the run agrees with the tide", "gauges: median +0.02 m)"], ["0.35 m at the tide gauges", "(the run lies 0.35 m below them)"]],
        ["Water level tied to the gauges", "yes", "yes, 21 gauges", "yes, 18 gauges"],
        ["Marsh", ["level fitted on observations near the", "marsh gauges, on ground below 1 m"], "-", "-"],
        ["Rivers", ["Atchafalaya floodway south of 30.0°N", "from its own gauges"], ["from the gauges up- and downstream,", "on the water line of the terrain"], ["from the gauges up- and downstream,", "on the water line of the terrain"]],
    ], size=12, step=0.42)
    text(sl, 0.5, 5.75, 12.3, 1.3, bullets([
        "Fitted once: the water-level model and the three mapping models. For a forecast time: readings, forecast 1 to 6 h ahead, the three maps, one page.",
        "The steps of Louisiana100m (level added back, water level tied to the gauges) are repeated in the other two domains; the amounts are measured in each domain.",
    ]), size=13)

    # ---- 3 the water-level forecast
    sl = new("The water-level forecast: how large the error is, and where")
    picture(sl, D / "41_forecast_error_analysis.png", 0.35, 1.05, 7.7, 5.6)
    text(sl, 8.3, 1.15, 4.7, 6.0, bullets([
        "Test years 2024 to 2025, 443 gauges with live data; RMSE per gauge, mean / median: 1.6 / 1.2 cm at 1 h, 4.1 / 3.2 cm at 3 h, 6.8 / 5.5 cm at 6 h.",
        "At 6 h by domain: Louisiana100m 5.3 / 4.5 cm, Galveston100m 9.7 / 8.2 cm, Texas100m 5.6 / 4.8 cm. Real time, 11 to 15 December 2026: 7.4 / 5.5 cm.",
        "A few gauges: the 10% with the largest error carry 50% of the squared error; 24 of the worst 30 are in Galveston100m.",
        "A few hours: in the largest 1% of the 6 h changes the RMSE is 46.0 / 38.7 cm at rivers and 83.7 / 85.6 cm at the urban creeks of Houston.",
        "Rises are forecast too low and late: about 70% of the rise, 2.4 h late (urban creeks 3.8 h).",
    ]), size=13)

    # ---- 4 where the error comes from
    sl = new("Where the forecast error comes from, in order of size")
    cols = [(0.5, 3.6, L), (4.2, 8.6, L)]
    table(sl, 1.15, cols, ["Source", "RMSE of the 6 h forecast, all forecasts of the test years"], [
        ["Rain forecast of the next 6 h", "8.38 cm with the rain of HRRR, 6.73 cm with the observed rain (upper limit); hurricanes 28.1 to 17.7 cm"],
        ["What is left with perfect rain", "6.73 cm; rises still 1.37 h late, 82% of the rise forecast: small basins rise faster than 6 h"],
        ["Human control", "about 12 gauges (reservoir releases, locks, pumping); large at the gauge, small in total"],
        ["Gauges that report late", "8.6 cm, and 9.2 / 9.8 / 10.4 cm when the newest 1 / 2 / 3 h are missing"],
        ["Choice of atmospheric product", "small; no product is the best in both test storms"],
        ["Live inputs in place of archived ones", "24.7 against 24.5 cm at 32 past forecast times"],
        ["Random seed of the training", "8.63 to 8.70 cm; mean of five models 8.42 cm"],
    ], size=13, step=0.47)
    text(sl, 0.5, 5.15, 12.3, 1.9, bullets([
        "The rain forecast is the largest part: with the observed rain all forecasts are 20% better, those in the hurricanes 37%.",
        "Little of this reaches the flood map. Louisiana100m, Hurricane Francine, map against 353 gauges: 0.13 / 0.14 / 0.15 m at 1 / 3 / 6 h (mean). Texas100m, Hurricane Beryl: map from the forecasts against map from the observed levels, peak depth on land 0.02 / 0.03 / 0.07 m.",
    ]), size=13)

    # ---- 5 to 7 Louisiana against the numerical model
    sl = new("Louisiana100m against the numerical model, Hurricane Francine: peak maps (as Fig. 3 of the paper)")
    picture(sl, S / f"{FR}_peak_maps.png", 0.4, 0.95, 12.5, 6.35)
    sl = new("Louisiana100m against the numerical model, Hurricane Francine: differences (as Fig. 4 of the paper)")
    picture(sl, S / f"{FR}_peak_differences.png", 0.4, 0.95, 12.5, 5.2)
    text(sl, 0.5, 6.25, 12.3, 1.0, "Product (water-level forecast 1 to 6 h ahead, then the map) minus numerical model; peak over the 91 hours from 10 September 06 UTC to 14 September 00 UTC. The water level of the numerical model is raised by the 0.35 m the product adds to its inputs.", size=13)
    sl = new("Louisiana100m against the numerical model, Hurricane Francine: table (as Table 1 of the paper)")
    picture(sl, S / f"{FR}_table.png", 0.4, 1.0, 8.3, 6.2)
    text(sl, 8.9, 1.2, 4.1, 5.8, bullets([
        "RMSE of the peak depth, entire area (103,231 km²): 0.22 m at 1 h, 0.23 m at 3 h, 0.31 m at 6 h. Land (40,530 km²): 0.28 / 0.28 / 0.31 m.",
        "The paper reports 0.26 to 0.29 m for its entire area of 432 km².",
        "The hindcast of Francine is in the fit of the mapping model, so this is not a fully independent test of the mapping. Francine is outside the training years of the water-level model.",
    ]), size=13)

    # ---- 8, 9 Galveston
    sl = new("Galveston100m against the numerical model, Hurricane Nicholas (not in the fit): peak maps (as Fig. 3)")
    picture(sl, S / f"{GA}_peak_maps.png", 0.4, 0.95, 12.5, 6.35)
    sl = new("Galveston100m, Hurricane Nicholas: differences (as Fig. 4) and table (as Table 1)")
    yb = picture(sl, S / f"{GA}_peak_differences.png", 0.35, 1.05, 7.3, 3.6)
    text(sl, 0.5, yb + 0.2, 7.1, 2.6, bullets([
        "Mapping model fed with the levels at its 27 control points, taken from the numerical model or from the observations; whole grid, cells with a mapping model.",
        "RMSE of the peak depth: entire area 0.67 / 0.68 m, land 0.48 / 0.44 m. In the 432 km² of the paper: 0.23 / 0.38 m (entire), 0.18 / 0.30 m (land).",
        "On land the mapping model floods more than the run: 1,950 against 541 km² deeper than 0.5 m.",
    ]), size=12)
    paper_table(sl, 7.95, 1.05, f"{GA}_metrics.csv", ("model_levels", "observed_levels"))

    # ---- 10, 11 Texas
    sl = new("Texas100m against the numerical model, Hurricane Harvey (the run of the fit): peak maps (as Fig. 3)")
    picture(sl, S / f"{TX}_peak_maps.png", 0.4, 0.95, 12.5, 6.35)
    sl = new("Texas100m, Hurricane Harvey: differences (as Fig. 4) and table (as Table 1)")
    yb = picture(sl, S / f"{TX}_peak_differences.png", 0.35, 1.05, 7.3, 3.6)
    text(sl, 0.5, yb + 0.2, 7.1, 2.6, bullets([
        "Mapping model fed with the levels at its 18 control points, from the numerical model or from the observations.",
        "RMSE of the peak depth: entire area 0.18 / 0.20 m, land 0.09 / 0.19 m.",
        "Harvey is the only run of this domain, and the mapping model is fitted on it: this shows that the map can be rebuilt from 18 points, not how it does in another storm.",
    ]), size=12)
    paper_table(sl, 7.95, 1.05, f"{TX}_metrics.csv", ("fed with model levels", "fed with observed levels"))

    # ---- 12 against observations
    sl = new("The map against observations")
    cols = [(0.5, 5.6, L), (6.2, 1.2, C), (7.5, 2.6, C), (10.2, 2.7, C)]
    y = table(sl, 1.1, cols, ["RMSE of the hourly water level at the gauge, mean / median (m)", "Gauges", ["Map from the", "observed levels"], ["Map from the", "forecast 6 h ahead"]], [
        ["Louisiana100m, Hurricane Francine (outside the training of the forecast)", "353", "-", "0.15 / 0.10"],
        ["Galveston100m, Hurricane Beryl: tide gauges", "8", "0.10 / 0.08", "0.15 / 0.14"],
        ["Galveston100m, Hurricane Beryl: river gauges the water level is tied to", "12", "0.16 / 0.13", "0.31 / 0.25"],
        ["Galveston100m, Hurricane Beryl: river gauges it is not tied to", "29", "2.13 / 1.77", "-"],
        ["Texas100m, Hurricane Beryl: tide gauges", "18", "0.12 / 0.11", "0.13 / 0.14"],
        ["Texas100m, Hurricane Beryl: tide gauges, the gauge itself left out of the tie", "18", "0.18 / 0.14", "0.19 / 0.16"],
        ["Real time, 16 December 2026, 12 UTC, 1 to 6 h ahead: tide gauges of Louisiana, Galveston, Texas", "10 / 6 / 18", "-", "0.10 / 0.08, 0.05 / 0.05, 0.15 / 0.11"],
    ], size=12, step=0.36)
    text(sl, 0.5, y + 0.25, 12.3, 2.6, bullets([
        "Hurricane Beryl (2024) is in no fit of a mapping model and outside the training years of the water-level model; there is no numerical run of it to compare with.",
        "On the sea, the bays and at the tide gauges the map lies 0.1 to 0.2 m from the observations, with observed levels and with the forecast 6 h ahead.",
        "Inland rivers are the weak part: where the water level is not tied to a gauge, the map is metres off. The numerical runs do not match the gauges there (urban creeks of Houston in Harvey: median RMSE 0.75 m, 24 of 30 gauges above 0.5 m) and the mapping model inherits it.",
        "Water depth on land has no observation in real time. Galveston100m, 1,191 high-water marks of Harvey (a storm of the fit), median of map minus mark: +0.72 m fed with model levels, +0.75 m fed with observed levels; the numerical model itself +0.71 m.",
    ]), size=13)

    # ---- 13, 14 rivers
    sl = new("Rivers of Galveston100m and Texas100m: the level between two gauges")
    picture(sl, S / "river_line_between_gauges.png", 0.35, 1.05, 7.9, 5.9)
    text(sl, 8.5, 1.15, 4.5, 6.0, bullets([
        "The grids have no river channel at 72 of 110 river gauges of Galveston100m (65%) and 42 of 46 of Texas100m (91%): the lowest bed of the grid within 300 m of the gauge lies 2.5 m and 5.5 m above the observed low water (median). A mapping model fitted on these runs cannot give the river level.",
        "So the river level comes from the gauges: the river from every USGS river gauge down to the next (137 reaches, 5,109 km), the ordinary water line from the USGS 3DEP terrain, tied to the ordinary levels of the two gauges.",
        "Level of a point = its ordinary level + the forecast rise of the two gauges, carried by river distance.",
        "Check at 108 hidden gauges: ordinary level off by 0.59 / 0.40 m (mean / median), within 1 m at 81%. A straight line between the gauges: 4.03 / 2.77 m.",
    ]), size=13)
    sl = new("Rivers between gauges in the map")
    picture(sl, S / "floodmap_three_domains_demo_page_galveston_rivers_forecast_of_20261216T12.png", 0.4, 1.0, 6.9, 6.2)
    text(sl, 7.4, 1.15, 5.5, 6.0, bullets([
        "129 reaches with a forecast at both gauges (4,468 km), 10,371 river blocks of 400 m. The page colours them by the level above the ordinary level; a click names the two gauges.",
        "Level of the map in the block of a river gauge against the level observed afterwards (16 December 2026, 12 UTC, 171 gauges): RMSE 0.29 / 0.01 m (mean / median). At a gauge the map is the forecast of the gauge; between gauges the accuracy is that of the hidden-gauge check.",
        "Not solved: the river above the first and below the last gauge, rivers without gauges, the land beside the rivers, lakes and reservoirs, four gauges with a datum in doubt.",
        "This step is not in the paper; it is an addition for the two domains whose grids carry no channels.",
    ]), size=BODY)

    # ---- 15 to 17 the gauges of Harris County in Hurricane Nicholas
    sl = new("Galveston100m, Hurricane Nicholas: the map at 160 water-level gauges of Harris County")
    yb = picture(sl, S / "galveston_nicholas_27_control_points_map_against_county_gauges.png", 0.35, 1.0, 12.6, 3.6)
    text(sl, 0.5, yb + 0.2, 12.3, 2.8, bullets([
        "Gauge records of the Harris County Flood Control District, September 2021 (15 minutes), forwarded by Dr. Xue: 199 gauges with a position, all inside the grid; 160 rose 0.3 m or more in Nicholas (median 1.65 m). Nicholas is not in the fit of the mapping model.",
        "Compared is the rise, each series above its own level of the calm days before the storm (7 to 12 September), at the lowest cell of the grid within 200 m of the gauge: no datum is needed.",
        "Highest rise, median share of the observed one: numerical model 34%, mapping model fed with model levels 35%, fed with observed levels 47%; size of its error 1.10 / 0.93, 1.10 / 1.00 and 0.97 / 0.79 m (mean / median). Too low by more than 0.5 m at 121, 115 and 94 of the 160 gauges.",
        "The grid has no channel there: at 136 of 194 gauges the bed of the cell lies above the observed calm level (median 2.25 m). Where it lies at most 1 m above (66 gauges) the map fed with observed levels gives 84% of the rise; elsewhere (94 gauges) 33%. The main channels are met, the small ones are low, as in Daoyang's analysis of these data.",
    ]), size=12)

    sl = new("Rivers between gauges, tested in Hurricane Nicholas on the gauges of Harris County")
    yb = picture(sl, S / "river_line_between_county_gauges_nicholas.png", 0.35, 1.0, 7.7, 4.4)
    cols = [(8.3, 1.85, L), (10.15, 0.95, C), (11.1, 0.9, C), (12.0, 0.95, C)]
    y = table(sl, 1.15, cols, [["RMSE over the storm (m),", "mean / median"], ["River", "line"], ["Rise", "alone"], ["Straight", "line"]], [
        ["All hidden gauges (103)", "0.82 / 0.36", "0.36 / 0.25", "1.54 / 0.80"],
        ["On one stream (48)", "0.47 / 0.35", "0.24 / 0.18", "0.70 / 0.44"],
        ["Across a confluence (55)", "1.13 / 0.37", "0.48 / 0.31", "2.28 / 1.79"],
    ], size=11, step=0.4)
    text(sl, 8.3, y + 0.15, 4.7, 1.9, ["River line: the ordinary level of the hidden place is read from the terrain line. Rise alone: the gauge's own ordinary level is used, only the rise is carried from the two neighbours. Straight line: levels of the two neighbours joined by distance."], size=11)
    text(sl, 0.5, yb + 0.2, 12.3, 1.9, bullets([
        "The same method as for the USGS gauges, with the gauges of the county: 179 reaches between 193 gauges, 1,796 km; a reach is 6.6 km long (median). A gauge with one above and one below is hidden and worked out from the two, hour by hour, 13 to 18 September.",
        "Where the three gauges are on one stream the RMSE of the level is 0.47 / 0.35 m (mean / median) and the peak is not late. The larger part of the error is the ordinary level read from the terrain (0.67 / 0.33 m), not the rise. Worst: the two reservoirs (Addicks, Barker).",
    ]), size=12)

    sl = new("The same 75 gauges three ways: numerical model, flood map, gauge above and gauge below")
    yb = picture(sl, S / "galveston_nicholas_county_gauges_river_line_against_the_flood_map.png", 0.35, 1.0, 7.9, 3.7)
    cols = [(8.45, 1.55, L), (10.0, 0.8, C), (10.8, 1.05, C), (11.85, 1.05, C)]
    y = table(sl, 1.15, cols, [["75 gauges", ""], ["Share of", "the rise"], ["Error of", "the peak (m)"], ["RMSE of the", "level (m)"]], [
        ["Numerical model", "37%", "1.30 / 1.14", "2.42 / 1.36"],
        ["Flood map, observed levels", "63%", "1.07 / 0.77", "2.27 / 1.08"],
        ["River line from the two neighbours", "92%", "0.61 / 0.38", "0.71 / 0.36"],
    ], size=11, step=0.5)
    text(sl, 8.45, y + 0.1, 4.5, 1.0, "Share of the observed highest rise: median. Error of the highest rise (its size) and RMSE of the hourly level: mean / median over the gauges. The gauge itself is not used for the river line.", size=11)
    text(sl, 0.5, yb + 0.25, 12.3, 2.6, bullets([
        "On the small rivers of Houston the numerical model and the mapping model fitted on it give a third to a half of the rise, because the 100 m grid has no channels there. More control points would not change this.",
        "Where the gauges are dense, the gauge above and the gauge below give nine tenths of the rise of the gauge between them, and its level with an RMSE of 0.71 / 0.36 m: the river level between gauges holds in a real flood.",
        "Not a forecast yet: the neighbours are observed levels. These gauges are not in the water-level model, so nothing of this is in the product. It would need their records of several years and their live data (both public) and a new training.",
        "One storm; ordinary level from six calm days; the datum of the county's own gauges is checked against the terrain line only; the land beside the rivers is not solved.",
    ]), size=13)

    # ---- 18 training storms
    sl = new("Louisiana100m: the mapping model fitted on Ida only, on Francine only, or on both")
    yb = picture(sl, S / "trial_p2m_trained_on_ida_only_francine_only_or_both.png", 0.35, 1.0, 6.6, 3.6)
    cols = [(7.2, 2.5, L), (9.7, 1.5, C), (11.2, 1.8, C)]
    table(sl, 1.1, cols, [["Fitted on", ""], ["Ida, entire", "/ land"], ["Francine, entire", "1 / 3 / 6 h"]], [
        ["Ida", "0.16 / 0.17", "0.25 / 0.25 / 0.29"],
        ["Francine", "0.51 / 0.66", "0.18 / 0.18 / 0.18"],
        ["Ida + Francine", "0.17 / 0.18", "0.23 / 0.23 / 0.26"],
        ["Ida + operational forecasts", "0.28 / 0.23", "0.22 / 0.23 / 0.27"],
        ["All three (the product)", "0.28 / 0.23", "0.21 / 0.21 / 0.25"],
    ], size=12, step=0.36)
    text(sl, 7.2, 3.55, 5.8, 0.6, "RMSE of the peak depth (m) against the numerical model, on the cells with a mapping model in all five fits (84,073 km², sampled every 400 m). Ida: fed with observed levels. Francine: fed with the forecasts.", size=11)
    text(sl, 0.5, max(yb, 4.2) + 0.25, 12.3, 2.6, bullets([
        "The fit of the product uses the 11 experiments of Ida (2,915 h), operational forecasts (2,790 h) and the hindcast of Francine (241 h).",
        "The storm matters, and not in the same way both ways: fitted on Ida alone, Francine is mapped with 0.25 to 0.29 m; fitted on Francine alone, Ida is not usable (0.51 m, land 0.66 m). These two are the only independent tests.",
        "Fitted on both storms, each storm stays close to its own best. With the operational forecasts in the fit more land gets a mapping model (40,329 against 37,116 km²), and Ida becomes worse (0.17 to 0.28 m).",
    ]), size=13)

    # ---- 19 to 22 ensemble
    sl = new("Ensemble: the same forecast with the wind and rain of several atmospheric products")
    yb = picture(sl, E / "four_products_Louisiana100m_five_fixed_stations_member_lines_6h.png", 0.35, 1.0, 8.0, 4.1)
    cols = [(8.6, 1.5, L), (10.1, 1.4, C), (11.5, 1.4, C)]
    table(sl, 1.15, cols, [["RMSE at 6 h (cm),", "mean / median"], ["Beryl,", "214 gauges"], ["Francine,", "220 gauges"]], [
        ["HRRR", "23.3 / 15.0", "9.7 / 8.0"], ["RAP", "25.9 / 15.3", "9.5 / 7.6"], ["NAM", "24.8 / 15.9", "11.6 / 8.5"], ["GFS", "22.4 / 13.6", "12.8 / 8.6"], ["Mean of the four", "23.1 / 14.3", "10.0 / 7.9"],
    ], size=12, step=0.34)
    text(sl, 0.5, yb + 0.25, 12.3, 2.0, bullets([
        "As in Daoyang's approach: the water-level model and the readings are the same, a member takes the wind and rain of the next 6 h from one atmospheric forecast product. 6 h ahead only.",
        "No product is the best in both storms; the mean of the members is about as good as the best single member.",
        "The members differ near the landfall only (within about 1 degree); HRRR and RAP are low there, NAM and GFS high, in both storms.",
    ]), size=13)

    sl = new("Ensemble flood map of Hurricane Francine (Louisiana100m, four members)")
    yb = picture(sl, E / "floodmap_francine_peak_members.png", 0.35, 1.1, 12.6, 2.9)
    text(sl, 0.5, yb + 0.35, 12.3, 3.0, bullets([
        "Every member goes through the same mapping; 8 forecast times, every 6 h from 11 September 00 UTC to 12 September 18 UTC.",
        "Peak depth of 0.5 m or more: HRRR 12,448 km², RAP 12,315, NAM 13,124, GFS 13,527; in all four members 12,151 km², in at least one 13,839 km².",
        "The largest difference is at the forecast time before landfall (11 September 18 UTC): 5,988 / 5,284 / 8,031 / 8,969 km² deeper than 0.5 m; the members differ by more than 0.25 m on 5,266 km².",
        "Against the depth observed at the marsh gauges, 6 h ahead: RMSE 0.20 m (HRRR, RAP) and 0.19 m (NAM, GFS).",
    ]), size=BODY)

    sl = new("Ensemble in real time: 11 to 15 December 2026, three members")
    yb = picture(sl, E / "realtime_december_2026_three_products_Louisiana100m_five_fixed_stations_member_lines_6h.png", 0.35, 1.0, 8.0, 4.1)
    cols = [(8.6, 2.2, L), (10.8, 1.9, C)]
    table(sl, 1.15, cols, [["409 gauges,", "96 forecast times"], ["RMSE at 6 h (cm),", "mean / median"]], [
        ["HRRR", "7.4 / 5.5"], ["RAP", "7.6 / 5.6"], ["GFS", "6.7 / 5.2"], ["Mean of the three", "6.8 / 5.4"],
    ], size=12, step=0.34)
    text(sl, 0.5, yb + 0.25, 12.3, 2.0, bullets([
        "NAM is not in the public archive after 3 November 2026: in real time the members are HRRR, RAP and GFS.",
        "The members lie closer to each other than to the observation: 2.9 cm between the members against an error of 4.2 cm at 6 h; the observed level is inside their range in 13% of the cases. The range of the members is not an error range.",
        "On 14 December the peaks west of the Mississippi were forecast 0.19 to 0.31 m too low by all three members: the choice of the atmospheric product is not the cause.",
    ]), size=13)

    sl = new("Ensemble on the page: one map per member, their mean and their difference")
    picture(sl, S / "floodmap_three_domains_demo_page_ensemble_members_at_a_gauge.png", 0.4, 1.0, 7.4, 6.1)
    text(sl, 8.0, 1.15, 5.0, 6.0, bullets([
        "Buttons above the map: forecast of the product, HRRR, RAP, GFS, mean of the three, difference between the three. The chart draws one line per member, their range, their mean and the observed level.",
        "16 December 2026 was calm: 0 mm of rain in all three products, the members differ by the wind only. At 403 gauges, 6 h ahead: 0.4 cm between the members on average, 8 cm at most (Vermilion Bay).",
        "Maps, 6 h ahead: 44 and 79 km² of land differ by more than 0.25 m between the members.",
        "Those are cells of the mapping model that first decide dry or wet and then take a linear depth: near the step, 1 cm in the inputs moves a cell from 0 to metres. It is a property of the mapping, not an uncertainty of the weather.",
    ]), size=13)

    # ---- 23 what can and cannot be said
    sl = new("What can and cannot be said")
    text(sl, 0.5, 1.15, 12.3, 6.0, bullets([
        "One forecast now gives a map of the whole grid in all three domains, made the same way, with the ensemble of three atmospheric products on the same page.",
        "The error of the map grows little from 1 h to 6 h: the water-level forecast is not what limits the map.",
        "Coast, bays and tide gauges: 0.1 to 0.2 m from the observations in the three domains.",
        "Galveston100m and Texas100m rest on one hurricane run each. Texas100m has no independent test against a numerical run; the terrain of its Harvey run differs from the operational grid at 3.55% of the cells.",
        "Inland rivers: the grids have no channels there. Between two gauges the level now comes from the gauges (in Nicholas, on the dense gauges of Harris County, RMSE 0.71 / 0.36 m, mean / median); the land beside the rivers and rivers without gauges are not solved.",
        "Urban creeks of Houston: the numerical run does not match the gauges (a third of the rise at 160 gauges of Harris County in Nicholas), the forecast is weakest there too (83.7 cm in the fastest rises).",
        "Water depth on land cannot be checked in real time: the marsh gauges are not live, the other domains have none.",
        "The range of the ensemble is smaller than the error; it shows where the atmospheric products disagree, not how wrong the map may be.",
        "Galveston100m and Texas100m have no checks of the readings yet (range, jumps) and are not scheduled.",
    ]), size=BODY)

    # ---- 24 questions
    sl = new("Questions for the group")
    text(sl, 0.5, 1.15, 12.3, 6.0, bullets([
        "Texas100m (Ziyan): which terrain will the operational system use, the one of the Harvey run or the operational grid? Are the 70 operational forecast cycles to be added to the fit, as in Galveston100m?",
        "Galveston100m (Daoyang): may the other runs (Nicholas with five forcings, the Beryl cycle) be used for the fit or as a test?",
        "Louisiana100m: keep the operational forecasts in the fit of the mapping model? They add land with a model and make Ida worse.",
        "Rivers: the level between gauges comes from the gauges and the terrain, which is outside the paper. Is this acceptable for the product, or should the channels go into the grids?",
        "Gauges of Harris County: may they be used beyond this check (water-level model, river level between gauges), and how does that fit with Daoyang's work on these data?",
        "Mapping model: cells at the step between dry and wet jump by metres for 1 cm of input. Smoothing the step would depart from the paper; should it be done?",
        "Ensemble: do the five seeds of the water-level model count as members next to the three products? Is the share of observations inside the range to be reported next to the RMSE?",
        "Water-level forecast: partner gauges as inputs lower the 6 h error by 4.6% (hurricanes 28.7 to 26.0 cm); switch the model in use?",
    ]), size=BODY)

    prs.save(a.out); print("->", a.out, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
