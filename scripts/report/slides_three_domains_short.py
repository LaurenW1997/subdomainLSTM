"""Short deck of the flood map of the three domains, on one line of thought (made anew on 17 December 2026; the long deck
42_three_domains.pptx is the user's own and is not touched).

Order: the product; the two steps (training once, making a map at every forecast time); the data of the water-level model (LSTM);
the data of the three mapping models (P2M); the test in the same form for the three domains (peak depth against the numerical
model, the map driven by observed levels and by the forecast 1, 3, 6 h ahead; one number per cell, the whole grid); one figure per
test in the form of the paper (numerical model, map from the 6 h forecast, difference); the map against observations; the three
storms of Louisiana100m (combinations to train on; gains, losses, sources of uncertainty); the ensemble; what can and cannot be
said; questions for the group.
Words used throughout: water-level model (LSTM), mapping model (P2M), trained on, driven by. No split into land and water.
Style: white background, black Times New Roman, no title page, no page numbers.
Input : deliverables/35_floodmap/ (figures), the metrics.csv of the comparisons with the numerical model (--louisiana DIR with
        compare_<storm>_mapping_model_in_use / _with_bertha, --galveston DIR, --texas DIR; each of p2m_paper_format.py or
        paper_format_packed.py); the other numbers are those of deliverables/35_floodmap.md, 39_ensemble.md, 41_forecast_error_analysis.md
Output: deliverables/43_three_domains_short.pptx
Usage : python slides_three_domains_short.py [--out FILE]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from slides_figures import picture, text

REPO = Path(__file__).resolve().parents[2]
D = REPO / "deliverables"; S = D / "35_floodmap"
L, C = PP_ALIGN.LEFT, PP_ALIGN.CENTER; BLACK = RGBColor(0, 0, 0); GREY = RGBColor(0x55, 0x55, 0x55); FONT = "Times New Roman"
FIG = "same_form_three_domains"


def bullets(lines):
    out = []
    for k, s in enumerate(lines):
        out += ([""] if k else []) + ["-  " + s]
    return out


def grid(sl, y, cols, head, rows, size=13, line=0.235, pad=0.12, rule=True):
    """Table of text boxes: cols = [(x, width, align)]; a cell may be a list of lines; the height of a row follows its longest cell."""
    def lines(c): return len(c) if isinstance(c, list) else 1
    x0, x1 = cols[0][0], cols[-1][0] + cols[-1][1]
    h = max(lines(c) for c in head) * line
    for (x, w, al), c in zip(cols, head):
        text(sl, x, y, w, h, c, size=size, bold=True, align=al)
    y += h + pad
    if rule:
        ln = sl.shapes.add_connector(1, Inches(x0), Inches(y - pad / 2 + 0.04), Inches(x1), Inches(y - pad / 2 + 0.04)); ln.line.color.rgb = BLACK; ln.line.width = Pt(0.75)
    for r in rows:
        h = max(lines(c) for c in r) * line
        for (x, w, al), c in zip(cols, r):
            text(sl, x, y, w, h, c, size=size, align=al)
        y += h + pad
    return y


def box(sl, x, y, w, h, lines, size=13, bold=False, thick=False):
    b = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); b.fill.solid(); b.fill.fore_color.rgb = RGBColor(255, 255, 255); b.line.color.rgb = BLACK; b.line.width = Pt(1.75 if thick else 0.75); b.shadow.inherit = False
    tf = b.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE; tf.margin_left = tf.margin_right = Inches(0.06); tf.margin_top = tf.margin_bottom = Inches(0.03)
    for k, s in enumerate(lines if isinstance(lines, list) else [lines]):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph(); p.alignment = C; r = p.add_run(); r.text = s; r.font.name = FONT; r.font.size = Pt(size); r.font.bold = bold or (thick and k == 0); r.font.color.rgb = BLACK
    return b


def arrow(sl, x, y, w, h=0.22):
    a = sl.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y - h / 2), Inches(w), Inches(h)); a.fill.solid(); a.fill.fore_color.rgb = GREY; a.line.fill.background(); a.shadow.inherit = False


def rmse(d, inputs):
    """RMSE of the peak depth, entire area, cells with a mapping model, for the input series named."""
    m = pd.read_csv(Path(d) / "metrics.csv"); m = m[(m.cells == "cells with a mapping model") & (m.group == "entire area (land and water)")]
    return [float(m[m.input == i].rmse_m.iloc[0]) for i in inputs], float(m.area_km2.iloc[0])


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(D / "43_three_domains_short.pptx"))
    ap.add_argument("--louisiana", default=str(REPO / "data" / "p2m_all_control_points_with_bertha_v1")); ap.add_argument("--galveston", default=str(REPO / "data" / "p2m_forecast_driven_checks_v1" / "nicholas_27_control_points_all_with_forecasts_v1"))
    ap.add_argument("--texas", default=str(REPO / "data" / "p2m_forecast_driven_checks_v1" / "harvey_training_storm_18_control_points_with_forecasts_v1")); a = ap.parse_args()
    assert not (Path(a.out).parent / ("~$" + Path(a.out).name)).exists(), "the deck is open in PowerPoint"
    prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5); blank = prs.slide_layouts[6]

    def new(title):
        sl = prs.slides.add_slide(blank); text(sl, 0.5, 0.3, 12.3, 0.5, title, size=22, bold=True); return sl

    IN = ["fed with observed levels", "1-h", "3-h", "6-h"]; LA = Path(a.louisiana)
    fr, _ = rmse(LA / "compare_francine_mapping_model_in_use", IN); be, _ = rmse(LA / "compare_bertha_mapping_model_in_use", IN); beb, _ = rmse(LA / "compare_bertha_mapping_model_with_bertha", IN)
    frb, _ = rmse(LA / "compare_francine_mapping_model_with_bertha", IN); ga, _ = rmse(a.galveston, IN); tx, _ = rmse(a.texas, IN); f2 = lambda v: f"{v:.2f}"

    # ---- 1 the product
    sl = new("One water-level forecast, three flood maps")
    picture(sl, S / "floodmap_three_domains_demo_page_whole_coast_forecast_of_20261216T12.png", 0.4, 1.0, 6.9, 6.2)
    text(sl, 7.5, 1.2, 5.4, 5.8, bullets([
        "Two models. The water-level model (LSTM) forecasts the water level at the gauges 1 to 6 h ahead. A mapping model (P2M, after Bao et al. 2025) turns the levels at a few gauges, its control points, into a flood map of the whole grid.",
        "One LSTM for all gauges. One mapping model for each domain: Louisiana100m, Galveston100m, Texas100m.",
        "No numerical model runs when a map is made. The numerical model is used once, to train the mapping models.",
        "Made by hand on a private page. Not an operational product.",
    ]), size=16)

    # ---- 2 the two steps
    sl = new("Two steps: training (once) and making a map (every forecast time)")
    text(sl, 0.5, 1.05, 12.3, 0.4, "Step 1. Training, done once", size=17, bold=True)
    box(sl, 0.6, 1.6, 5.0, 0.95, ["Gauge records, wind, rain, river discharge", "July 2014 to 2022"], size=14); arrow(sl, 5.75, 2.075, 0.9); box(sl, 6.8, 1.6, 3.6, 0.95, ["Water-level model (LSTM)", "one for the three domains"], size=14, thick=True)
    box(sl, 0.6, 2.8, 5.0, 0.95, ["Runs of the numerical model:", "hurricanes and operational forecast cycles"], size=14); arrow(sl, 5.75, 3.275, 0.9); box(sl, 6.8, 2.8, 3.6, 0.95, ["Mapping model (P2M)", "one for each domain"], size=14, thick=True)
    text(sl, 0.5, 4.15, 12.3, 0.4, "Step 2. Making a map, at every forecast time", size=17, bold=True)
    xs = [0.6, 3.35, 5.55, 8.5, 10.7]; ws = [2.35, 1.8, 2.55, 1.8, 2.05]; tx_ = [["Latest gauge readings,", "wind and rain"], ["Water-level", "model (LSTM)"], ["Level at the control", "points, 1 to 6 h ahead"], ["Mapping", "model (P2M)"], ["Flood map of", "the whole grid"]]
    for k, (x, w, t) in enumerate(zip(xs, ws, tx_)):
        box(sl, x, 4.7, w, 0.95, t, size=14, thick=k in (1, 3))
        if k < 4: arrow(sl, x + w + 0.05, 5.175, xs[k + 1] - x - w - 0.1)
    text(sl, 0.5, 6.05, 12.3, 1.2, bullets([
        "Two different questions, kept apart on the next pages: which data a model was trained on (Step 1), and what drives the mapping model when a map is made (Step 2).",
        "In a test, the mapping model is driven by the observed levels at the control points, or by the LSTM forecast, as in the product.",
    ]), size=14)

    # ---- 3 data of the water-level model
    sl = new("Data of the water-level model (LSTM): one model for the three domains")
    cols = [(0.5, 3.9, L), (4.5, 4.3, L), (8.9, 4.0, L)]
    y = grid(sl, 1.1, cols, ["Input", "In the training", "In real time"], [
        ["Water level at the gauge, past 72 h", "gauge records of USGS, NOAA and CRMS", "live services of USGS and NOAA"],
        ["Wind, past 72 h and next 6 h", "AORC analysis (1 km)", "HRRR analysis and forecast (3 km)"],
        ["Rain, past 72 h", "AORC analysis, mean of a 15 km box", "MRMS (radar and gauges)"],
        ["Rain, next 6 h", "HRRR forecast, from the archive", "HRRR forecast"],
        ["River discharge upstream, past 72 h", "USGS gauges", "live service of USGS"],
    ], size=14, line=0.25, pad=0.1)
    text(sl, 0.5, y + 0.15, 12.3, 3.6, bullets([
        "Output: the water level 1 to 6 h ahead, every hour, at each gauge. Mean of five models trained the same way.",
        "Gauges: 1,010 in all (CRMS 552, USGS 403, NOAA 54, USACE 1); Louisiana100m 795, Galveston100m 152, Texas100m 80. A forecast in real time only at the USGS and NOAA gauges, about 400: CRMS has no live data.",
        "Training July 2014 to 2022, validation 2023, test 2024 to 2025. Test at 443 gauges with live data: RMSE 6 h ahead 6.8 / 5.5 cm (mean / median).",
        "Storms inside the training years: Harvey (2017), Ida (2021), Nicholas (2021). Outside: Beryl (2024), Francine (2024), Bertha (2026).",
    ]), size=14)

    # ---- 4 data of the mapping models
    sl = new("Data of the three mapping models (P2M): one model for each domain")
    cols = [(0.5, 2.7, L), (3.3, 3.5, L), (6.9, 3.3, L), (10.3, 2.7, L)]
    y = grid(sl, 1.1, cols, ["", "Louisiana100m", "Galveston100m", "Texas100m"], [
        [["Trained on these runs of", "the numerical model"], ["Hurricane Ida 2021, 11 experiments (2,915 h)", "Hurricane Francine 2024 (241 h)", "Operational forecast, 44 cycles,", "July to November 2026 (2,790 h)"],
         ["Hurricane Harvey 2017 (1,440 h)", "Operational forecast, 33 cycles,", "from September 2026 (2,409 h)"], ["Hurricane Harvey 2017 (264 h)"]],
        [["Run kept out of the training,", "for the test"], "Tropical Storm Bertha 2026", "Hurricane Nicholas 2021", "none (Harvey is the only run)"],
        [["Control points: gauges whose", "level drives the map"], "30", "27", "18"],
        ["Land with a mapping model", "40,376 km²", "13,161 km²", "7,882 km²"],
    ], size=13, line=0.235, pad=0.16)
    text(sl, 0.5, y + 0.15, 12.3, 2.8, bullets([
        "Operational forecast cycles: the 72 h numerical forecasts of the operational system of the group (one about every three days), hourly output read from its archive. Ordinary days without a storm.",
        "The same in the three domains when a map is made: the mapping model is driven by the level at its control points, the last observation and the LSTM forecast 1 to 6 h ahead. It gives the water depth on land and the water level on the water at every 100 m cell.",
        "The LSTM is not trained on any numerical run, and the mapping models are not trained on any gauge record: the two meet only at the control points.",
    ]), size=14)

    # ---- 5 the test, the same form for the three domains
    sl = new("The test: flood map against the numerical model, the same form in the three domains")
    text(sl, 0.5, 1.05, 12.3, 0.8, "What is compared: the peak water depth of the flood map and of the numerical model, at every cell of the whole grid; one RMSE (m) per test. This is not a comparison with gauges (that comes on a later page). The four columns on the right differ only in what drives the mapping model at its control points.", size=14)
    text(sl, 8.7, 1.98, 4.4, 0.3, "RMSE against the numerical model (m), map driven by", size=13, bold=True, align=C)
    cols = [(0.5, 1.9, L), (2.45, 1.9, L), (4.35, 2.3, C), (6.6, 2.3, C), (8.9, 1.0, C), (9.9, 1.0, C), (10.9, 1.0, C), (11.9, 1.0, C)]
    row = lambda dom, st, a1, a2, v: [dom, st, a1, a2] + [f2(x) for x in v]
    y = grid(sl, 2.3, cols, ["Domain", "Storm", ["Storm in the training", "of the mapping model"], ["Storm in the training", "years of the LSTM"], ["observed", "levels"], ["forecast", "1 h"], ["forecast", "3 h"], ["forecast", "6 h"]], [
        row("Louisiana100m", "Francine 2024", "yes", "no", fr), row("Louisiana100m", "Bertha 2026", "no", "no", be),
        row("Galveston100m", "Nicholas 2021", "no", "yes", ga), row("Texas100m", "Harvey 2017", "yes", "yes", tx),
    ], size=14, line=0.25, pad=0.14)
    grow = lambda v: f"{v[3] - v[0]:+.2f}"
    text(sl, 0.5, y + 0.2, 12.3, 3.2, bullets([
        f"From observed levels to the forecast 6 h ahead the error of the map changes by {grow(fr)}, {grow(be)}, {grow(ga)} and {grow(tx)} m in the four rows: the water-level forecast is not what limits the map. (In Nicholas and Harvey the LSTM has seen the storm, so its forecast is better there than it would be in a new storm.)",
        f"Bertha in Louisiana100m is the only storm that neither model has seen: {f2(be[3])} m 6 h ahead.",
        f"Galveston100m is the weak one: {f2(ga[3])} to {f2(ga[0])} m in a storm its mapping model has not seen. That mapping model is trained on one hurricane.",
        f"Texas100m has one run only. Its {f2(tx[0])} m is on the storm of the training, not an independent test.",
        "Mapping model alone in the four rows, without the later steps of the product (water level tied to the gauges, marsh level).",
    ]), size=14)

    # ---- 6 to 9 one figure per test, in the form of the paper
    for dom, st, tag, v, note in (("Louisiana100m", "Hurricane Francine", "louisiana_francine", fr, "The storm is in the training of the mapping model and outside the training years of the LSTM."),
                                  ("Louisiana100m", "Tropical Storm Bertha", "louisiana_bertha", be, "The storm is in the training of neither model."),
                                  ("Galveston100m", "Hurricane Nicholas", "galveston_nicholas", ga, "The storm is not in the training of the mapping model; it lies inside the training years of the LSTM. The largest differences lie along the Brazos River, where the mapping model gives deeper water than the run."),
                                  ("Texas100m", "Hurricane Harvey", "texas_harvey", tx, "The storm is in the training of the mapping model and inside the training years of the LSTM.")):
        sl = new(f"{dom}, {st}: numerical model, map from the 6 h forecast, difference")
        yb = picture(sl, S / f"{FIG}_{tag}_map_from_the_6h_forecast_peak_maps_and_difference.png", 0.3, 1.0, 12.7, 5.0)
        text(sl, 0.5, max(yb, 5.2) + 0.15, 12.3, 1.0, f"RMSE of the peak depth against the numerical model, whole grid: {f2(v[3])} m with the map driven by the forecast 6 h ahead ({f2(v[0])} m driven by observed levels). {note}", size=15)

    # ---- 10 against observations
    sl = new("The flood map against observations at the gauges, in storms the LSTM has not seen")
    cols = [(0.5, 6.2, L), (6.8, 1.4, C), (8.3, 4.5, C)]
    y = grid(sl, 1.15, cols, ["Hourly water level of the map at the gauge", "Gauges", ["Map from the forecast 6 h ahead:", "RMSE, mean / median (m)"]], [
        ["Louisiana100m, Hurricane Francine (2024)", "353", "0.15 / 0.10"],
        ["Galveston100m, Hurricane Beryl (2024), tide gauges", "8", "0.15 / 0.14"],
        ["Texas100m, Hurricane Beryl (2024), tide gauges", "18", "0.13 / 0.14"],
    ], size=15, line=0.27, pad=0.16)
    text(sl, 0.5, y + 0.3, 12.3, 3.5, bullets([
        "Beryl has no run of the numerical model in these two domains, so it is compared with the gauges only.",
        "At the coast and in the bays the map lies 0.1 to 0.2 m from the observations in the three domains.",
        "Inland rivers of Galveston100m and Texas100m are the weak part: the grids have no channel at most river gauges, and the mapping model is off by metres there. On the page the river level between two gauges comes from the gauges themselves.",
        "The water depth on land has no observation in real time.",
    ]), size=15)

    # ---- 11 three storms: the combinations
    sl = new("Louisiana100m has three storms: the mapping model trained on every combination")
    cols = [(0.5, 3.2, L), (3.9, 1.3, C), (5.3, 1.3, C), (6.7, 1.3, C), (8.2, 2.4, C)]
    y = grid(sl, 1.15, cols, ["Trained on", "Ida", "Francine", "Bertha", ["Land with a", "mapping model (km²)"]], [
        ["Ida", "0.16", "0.22 *", "0.16 *", "29,971"], ["Francine", "0.46 *", "0.10", "0.32 *", "27,440"], ["Bertha", "0.47 *", "0.27 *", "0.08", "15,497"],
        ["Ida + Francine", "0.16", "0.17", "0.15 *", "37,116"], ["Ida + Bertha", "0.16", "0.21 *", "0.14", "31,811"], ["Francine + Bertha", "0.39 *", "0.12", "0.10", "29,626"],
        ["Ida + Francine + Bertha", "0.17", "0.17", "0.14", "37,760"],
    ], size=15, line=0.27, pad=0.1)
    text(sl, 0.5, y + 0.2, 12.3, 2.6, bullets([
        "With three storms, train on different combinations; what is gained, what is lost, where does the uncertainty come from?",
        "RMSE of the peak depth against the numerical model (m), tested on each of the three storms. * = the storm is not in the training.",
        "Only the runs of the training change: same cells (one per 400 m of the whole grid), same program and settings. Each map is driven by the levels of the run itself at the control points, so this is the error of the mapping model alone.",
    ]), size=14)

    # ---- 12 three storms: gains, losses, uncertainty
    sl = new("Three storms: gains, losses, sources of uncertainty")
    text(sl, 0.5, 1.15, 12.3, 6.0, bullets([
        "Gains. A storm added to the training improves the map of that storm and gives a mapping model to the land it floods. Francine added to Ida: Francine 0.22 to 0.17 m, 7,145 km² more land. Bertha added to Ida + Francine: Bertha 0.15 to 0.14 m, 644 km² more land.",
        "Losses. With Ida in the training, almost none: the storms already there change by 0.01 m at most. Without Ida, the map of Ida is off by 0.39 to 0.47 m: two small storms do not replace the large one, whose levels they have never seen.",
        "Sources of uncertainty, in order of size: a storm beyond what the training has seen (0.39 to 0.47 m without Ida); the mapping model itself (0.14 to 0.17 m with all three storms); the LSTM forecast 6 h ahead (adds 0.02 to 0.04 m in Francine and Bertha); which of the trainings with Ida is used (0.02 to 0.05 m).",
        f"For the product. Bertha added to the training of the product, fitted on the whole grid: Bertha {f2(be[3])} to {f2(beb[3])} m 6 h ahead, Francine unchanged ({f2(fr[3])} and {f2(frb[3])} m), 425 km² more land with a mapping model.",
        "Limits. Bertha is a weak storm. Ida has 11 experiments, the other two storms one run each. The three runs are not set up the same way (river inflow), which is not separated here.",
    ]), size=17)

    # ---- 13 ensemble
    sl = new("Ensemble: the same forecast with the wind and rain of three atmospheric products")
    picture(sl, S / "floodmap_three_domains_demo_page_ensemble_members_at_a_gauge.png", 0.4, 1.0, 7.4, 6.1)
    cols = [(8.3, 2.2, L), (10.5, 2.4, C)]
    y = grid(sl, 1.15, cols, [["Real time, 11 to 15", "December 2026"], ["RMSE 6 h ahead (cm),", "mean / median"]], [["HRRR", "7.4 / 5.5"], ["RAP", "7.6 / 5.6"], ["GFS", "6.7 / 5.2"], ["Mean of the three", "6.8 / 5.4"]], size=14, line=0.25, pad=0.1)
    text(sl, 8.3, y + 0.2, 4.7, 3.6, bullets([
        "A member is the same LSTM with the same readings; only the wind and rain of the next 6 h come from another product. Each member gives its own flood map.",
        "409 gauges, 96 forecast times. The mean of the members is about as good as the best member.",
        "The members lie closer to each other than to the observation (observed inside their range in 13% of the cases): their range is not an error range.",
    ]), size=14)

    # ---- 14 what can and cannot be said
    sl = new("What can and cannot be said")
    text(sl, 0.5, 1.15, 12.3, 6.0, bullets([
        "One forecast gives a flood map of the whole grid in the three domains, made the same way, with three ensemble members on the same page.",
        "The water-level forecast is not what limits the map: from observed levels to the forecast 6 h ahead the error of the map hardly changes.",
        f"Louisiana100m: three storms; {f2(be[3])} m from the numerical model in a storm neither model has seen. Ida carries the training.",
        f"Galveston100m: {f2(ga[3])} to {f2(ga[0])} m in a storm its mapping model has not seen; it is trained on one hurricane. Texas100m: one run only, no independent test against a numerical run.",
        "Coast and bays: 0.1 to 0.2 m from the observations. Inland rivers of Galveston100m and Texas100m: not in the grids, the mapping model is off by metres there.",
        "The water depth on land cannot be checked in real time. Nothing is scheduled; this is not an operational product.",
    ]), size=16)

    # ---- 15 questions
    sl = new("Questions for the group")
    text(sl, 0.5, 1.15, 12.3, 6.0, bullets([
        "Louisiana100m: add Bertha to the training of the product? Keep the operational forecast cycles in it (more land with a mapping model, Ida slightly worse)?",
        "Galveston100m: may the other runs (Nicholas with five forcings, the Beryl cycle) be used for the training or as a test? One hurricane is not enough.",
        "Texas100m: which terrain will the operational system use, that of the Harvey run or the operational grid? Add the 70 operational forecast cycles to the training, as in Galveston100m?",
        "Rivers: between gauges the level comes from the gauges and the terrain, which is outside the paper. Acceptable for the product, or should the channels go into the grids?",
        "Ensemble: do the five seeds of the LSTM count as members next to the three products?",
    ]), size=16)

    prs.save(a.out); print(f"-> {a.out}, {len(prs.slides)} pages")


if __name__ == "__main__":
    main()
