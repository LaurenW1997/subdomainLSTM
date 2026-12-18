"""Page of the three domains (Louisiana100m, Galveston100m, Texas100m): one map of the coast with the flood maps of the three
domains for the same forecast time, and a time series behind every gauge and every point. Demo of the first version.

One self-contained HTML file (no scripts or data from outside). The map is drawn in blocks of about 400 m: on land the depth
(largest of the block), on the water the water level (mean of the block). Where two domains overlap a block shows one of
them (floodmap_three_domains_data.py). A click on a gauge draws the forecast of the water-level model at the gauge (last
observation, 1 to 6 h ahead, lowest and highest of the five models, the 12 h observed before and, for a forecast time whose 6 h
have passed, the level observed afterwards); a click anywhere else draws the depth or the water level of the block for the
last observation and 1 to 6 h ahead. Buttons move the view to one domain or to the whole coast.
Where the data hold river levels between gauges (river_line_into_page_data.py), the blocks on a river line are coloured by
the level above the ordinary level of the river, and a click names the two gauges the level comes from.
Input : --data JSON.gz of floodmap_three_domains_data.py
Output: --out HTML (new)
Usage : python floodmap_three_domains_page.py --data FILE.json.gz --out FILE.html
        [--louisiana-training "the Ida, Francine and Bertha runs and operational forecast cycles"]
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
from pathlib import Path

DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0]; DRY, SEA = "#f2efe6", "#dde3ec"
LEVEL = ["#dcefeb", "#c3e4dd", "#a3d5ca", "#7dc2b5", "#55ad9f", "#2f9082", "#177164", "#0b4f47"]; LEVEL_B = [-99, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.5]
RIVER = ["#c9b3e6", "#b294da", "#9a76cb", "#8159b8", "#683f9f", "#4f2a80", "#36195e"]; RIVER_B = [-99, 0.25, 0.5, 1.0, 2.0, 3.0, 5.0]
SPREAD = ["#fde9cf", "#fbcd93", "#f5a552", "#e2711d", "#b84a0e", "#7a2b05"]; SPREAD_B = [0.05, 0.1, 0.2, 0.5, 1.0, 2.0]      # largest minus smallest of the ensemble members (m)
MEMBER = ["#0072b2", "#e69f00", "#b0478a", "#3a7d44"]      # one colour per member, in the order of the data      # rivers between gauges: level above the ordinary level (m)
RIVER_CHECK = "Between gauges the level is less sure than at a gauge. Check with 108 hidden gauges (each worked out from the gauge above and the gauge below): the ordinary level of the point is off by 0.6 m on average, 0.4 m in the median; in high water the rise carried from the gauges adds about 0.6 to 0.9 m. Lakes and reservoirs on the reach are not treated separately."
LOUISIANA_TRAINING = "the Ida and Francine runs and operational forecast cycles"      # the mapping model of the trial product
NOTES = {  # what the map of each domain is made of; shown with a point of that domain
    "Louisiana100m": {"short": "trial product: marsh level fitted on observations near the marsh gauges, mapping model elsewhere (trained on the Ida and Francine runs and operational forecast cycles, 30 control points)",
                      "land": "Depth of the trial product of Louisiana100m: near the marsh gauges (ground below 1 m) the water level fitted on observations minus the ground, in the Atchafalaya floodway the level of its gauges, elsewhere the mapping model after Bao et al. (2025) with all 30 control points.",
                      "water": "Water level of the trial product of Louisiana100m (m NAVD88): mapping model after Bao et al. (2025), tied to the gauges standing in the water; in the Atchafalaya floodway the level of its gauges.", "unit": "m NAVD88"},
    "Galveston100m": {"short": "mapping model trained on the Harvey run and 33 operational forecast cycles, 27 control points; water level tied to the gauges; rivers between gauges from the gauges along the river",
                      "land": "Depth of the mapping model after Bao et al. (2025) of Galveston100m: trained on the Harvey run and 33 forecast cycles of the operational model, every cell uses all 27 control points. Nothing is added back to the inputs: the sea of the Harvey run lies at the observed level.",
                      "water": "Water level of the mapping model of Galveston100m (m NAVD88): tied to the gauges standing in the water by a fixed amount per 400 m block, as in Louisiana100m (the amounts come from the Harvey run).", "unit": "m NAVD88"},
    "Texas100m": {"short": "mapping model trained on the Harvey run only, 18 control points; 0.35 m added back at the tide gauges among them; water level tied to the gauges; rivers between gauges from the gauges along the river",
                  "land": "Depth of the mapping model after Bao et al. (2025) of Texas100m: trained on the Harvey run only (264 hours), every cell uses all 18 control points; 0.35 m is added back to the inputs at the tide gauges among them, as in Louisiana100m.",
                  "water": "Water level of the mapping model of Texas100m (m NAVD88): 0.35 m added back to the inputs at the tide gauges among the control points, and tied to the gauges standing in the water by a fixed amount per 400 m block, as in Louisiana100m (the amounts come from the Harvey run).", "unit": "m NAVD88"},
}

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Flood map of the three domains (demo)</title>
<meta name="claude:search" content="Interactive flood map of the Louisiana and Texas coast in three model domains: water depth on land and water level on the water for the last observation and 1 to 6 hours ahead, driven by a water-level forecast at the gauges. Click a gauge to see its forecast as a line chart, or any point to see the depth or level there; buttons move the view to one domain. White page with one map, one chart and serif text. A demo of a forecast flood map.">
<style>
:root { --ink:#1a1a1a; --muted:#5c5c58; --line:#d9d8d2; --blue:#1a56a6; --inner:#9cc3ea; }
* { box-sizing:border-box; }
body { margin:0; padding:18px 16px 28px; background:#ffffff; color:var(--ink); font-family:"Times New Roman", Times, serif; font-size:16px; line-height:1.4; }
h1 { font-size:21px; font-weight:normal; margin:0 0 4px; } p { margin:4px 0; } .muted { color:var(--muted); font-size:14.5px; }
.row { display:flex; flex-wrap:wrap; gap:8px; margin:10px 0; align-items:center; }
button { font:inherit; font-size:15px; padding:6px 12px; border:1px solid var(--line); background:#fff; color:var(--ink); border-radius:6px; cursor:pointer; text-align:left; }
button[aria-pressed="true"] { border-color:var(--ink); box-shadow:inset 0 0 0 1px var(--ink); } .small button { padding:3px 9px; font-size:14.5px; }
.wrap { display:grid; grid-template-columns:minmax(0, 1.45fr) minmax(0, 1fr); gap:18px; align-items:start; }
@media (max-width: 900px) { .wrap { grid-template-columns:1fr; } }
.panel { border:1px solid var(--line); border-radius:8px; padding:10px 12px 12px; } .panel h2 { font-size:16.5px; font-weight:normal; margin:0 0 6px; }
#mapbox { position:relative; width:100%; border:1px solid var(--ink); cursor:crosshair; overflow:hidden; touch-action:none; user-select:none; background:#ffffff; }
#mapbox canvas, #mapbox svg { position:absolute; left:0; top:0; width:100%; height:100%; display:block; }
.zoom { position:absolute; right:8px; top:8px; display:flex; flex-direction:column; gap:4px; } .zoom button { width:32px; height:30px; padding:0; text-align:center; font-size:18px; line-height:1; background:#fff; border-color:#8a8a86; }
#chart { display:block; width:100%; height:auto; }
.bar { display:flex; align-items:center; margin-top:8px; font-size:13.5px; flex-wrap:wrap; } .bar span.sw { width:34px; height:12px; display:inline-block; border-top:1px solid #9a9a95; border-bottom:1px solid #9a9a95; } .bar span.t { width:34px; margin-left:-17px; margin-right:-17px; text-align:center; position:relative; top:14px; }
.legend { display:flex; flex-wrap:wrap; gap:6px 16px; font-size:14px; margin:8px 0 2px; } .legend span { display:inline-flex; align-items:center; gap:6px; } .legend span[hidden] { display:none; } .legend span.ens { display:flex; flex-wrap:wrap; gap:6px 16px; } .legend span.ens[hidden] { display:none; }
.k { display:inline-block; width:26px; height:12px; } .read { font-size:15px; min-height:104px; margin-top:6px; } .read b { font-weight:normal; text-decoration:underline; text-decoration-color:var(--line); }
table { border-collapse:collapse; font-size:14.5px; margin-top:6px; } table.key td { padding:3px 10px 5px 0; color:var(--muted); } table.key td.sym { white-space:nowrap; width:44px; padding-top:5px; } table.key b { font-weight:normal; color:var(--ink); } td, th { padding:2px 10px 2px 0; text-align:left; font-weight:normal; vertical-align:top; } th { color:var(--muted); }
</style></head><body>
<h1>Flood map of the three domains from the water-level forecast (demo of the first version)</h1>
<p class="muted">One forecast of the water level at the gauges (LSTM, 1 to 6 h ahead) drives a flood map in each of the three 100 m domains: Louisiana100m, Galveston100m and Texas100m. On land the map is the water depth, on the water it is the water level; on the rivers of Galveston100m and Texas100m between two gauges the level comes from the forecast at the gauge upstream and the gauge downstream. Click a gauge to see its forecast, or any other point to see the map there for the next 6 h. <span id="ensintro"></span>Made by hand for these forecast times; not an operational product.</p>
<div class="row" id="cases"></div>
<div class="wrap">
  <div class="panel"><h2 id="maptitle"></h2>
    <div class="row small" id="views" style="margin:2px 0 4px"></div><div class="row small" id="leads" style="margin:2px 0 4px"></div><div class="row small" id="members" style="margin:2px 0 8px" hidden></div>
    <div id="mapbox"><canvas id="map"></canvas><svg id="over" role="img" aria-label="Flood map of the three domains: click a gauge or a point"></svg>
      <div class="zoom"><button id="zin" aria-label="Zoom in" title="Zoom in">+</button><button id="zout" aria-label="Zoom out" title="Zoom out">&minus;</button></div></div>
    <div id="rangekey" hidden><p class="muted" style="margin:8px 0 0">Difference between the ensemble members: largest minus smallest of the depth (on land) or of the water level (on the water) in each 400 m block (m). No colour: less than 0.05 m (levels are kept in steps of 0.02 m). A single land block with a difference of metres is a place where the mapping model stands at its step between dry and wet, so a change of 1 cm in its inputs moves it from dry to deep; it says nothing about the weather</p><div class="bar" id="bar4" style="margin-top:2px"></div><p class="muted" id="rangesum" style="margin:22px 0 0"></p></div>
    <div id="valuekey"><p class="muted" style="margin:8px 0 0">Land: water depth (m), largest of each 400 m block</p><div class="bar" id="bar" style="margin-top:2px"></div>
    <p class="muted" style="margin:24px 0 0">Water: water level (m), mean of each 400 m block. NAVD88, tied to the gauges standing in the water in the three domains</p><div class="bar" id="bar2" style="margin-top:2px"></div>
    <div id="riverkey" hidden><p class="muted" style="margin:24px 0 0">Rivers between gauges (Galveston100m, Texas100m): water level above the ordinary level of the river (m)</p><div class="bar" id="bar3" style="margin-top:2px"></div></div></div>
    <p class="muted" style="margin:26px 0 2px;color:var(--ink)">How to read the map</p>
    <table class="key"><tr><td class="sym"><svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5" fill="#1a1a1a" stroke="#1a1a1a" stroke-width="1.2"/></svg></td><td><b>Black dot: control point.</b> A gauge whose forecast (water-level model, LSTM, 1 to 6 h ahead) is an input of the mapping model of its domain. The mapping model works out the whole map of the domain from its control points: 30 in Louisiana100m, 27 in Galveston100m, 18 in Texas100m.</td></tr><tr><td class="sym"><svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5" fill="#ffffff" stroke="#1a1a1a" stroke-width="1.2"/></svg></td><td><b>White dot: other gauge with a forecast.</b> The same water-level model forecasts it, but it is not an input of a mapping model. Where it stands in the water, the water level of the map is tied to it; the river gauges of Galveston100m and Texas100m give the level of the river between them.</td></tr><tr><td class="sym"><svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5" fill="#ffffff" stroke="#c0392b" stroke-width="2.6"/></svg><svg width="16" height="16" aria-hidden="true"><rect x="3" y="3" width="10" height="10" fill="none" stroke="#c0392b" stroke-width="2.4"/></svg></td><td><b>Red ring, red square:</b> the gauge or the 400 m block you clicked. Its series is in the panel on the right: for a gauge the readings of the 12 h before, the forecast 1 to 6 h ahead, the range of the five models and, for an earlier forecast time, the level observed afterwards; for a block the depth or level of the map from the last observation to 6 h ahead.</td></tr><tr><td class="sym"><i class="k" style="background:__DEPTHMID__;border:1px solid #9a9a95"></i></td><td><b>Blue: land with water on it,</b> water depth in m (first colour bar). The value of a block is the largest depth of its 100 m cells.</td></tr><tr><td class="sym"><i class="k" style="background:__LEVELMID__;border:1px solid #9a9a95"></i></td><td><b>Green: open water</b> (sea, bays, lakes, wide rivers), water level in m NAVD88 (second colour bar).</td></tr><tr><td class="sym"><i class="k" style="background:__RIVERMID__;border:1px solid #9a9a95"></i></td><td><b>Purple line: river between two gauges</b> (Galveston100m and Texas100m), coloured by how far the river stands above its ordinary level (third colour bar). Click it for the level in m NAVD88 and the two gauges.</td></tr><tr><td class="sym"><i class="k" style="background:__DRYKEY__;border:1px solid #9a9a95"></i></td><td><b>Pale land:</b> no water forecast, or no mapping model there (never or hardly ever flooded in the numerical model runs the mapping model learned from).</td></tr><tr><td class="sym"><svg width="34" height="16" aria-hidden="true"><line x1="1" y1="8" x2="33" y2="8" stroke="#5c5c58" stroke-width="1.2" stroke-dasharray="5 4"/></svg></td><td><b>Dashed lines:</b> the edges of the three grids. Where two grids overlap, a block shows the domain in which it lies farther from the edge of its grid; the two maps are not blended.</td></tr></table>
    <p class="muted" style="margin-top:6px">Buttons above the map: the forecast time, the view (whole coast or one domain), the hour the map is for (last observation, +1 h to +6 h) and, where the forecast time has ensemble members, which of them the map shows. Scroll or use + and &minus; to zoom, drag to move. The table below gives, for each domain, the number of gauges with a forecast, the control points with a value and how its map is made.</p>
    <table id="domtable"></table></div>
  <div class="panel"><h2 id="charttitle">Click the map</h2><svg id="chart" viewBox="0 0 560 350" role="img" aria-label="Time series at the point"></svg>
    <div class="legend">
      <span><i class="k" style="background:none;border-top:2.5px solid var(--blue);height:0"></i><span id="lg-line">forecast</span></span>
      <span class="rg"><i class="k" style="background:var(--inner)"></i>lowest to highest of the five models</span>
      <span class="ens" id="lg-ens" hidden></span>
      <span class="ob"><svg width="14" height="14"><circle cx="7" cy="7" r="4" fill="#fff" stroke="#1a1a1a" stroke-width="1.4"/></svg><span id="lg-obs">observed</span></span>
    </div>
    <div class="read" id="read"></div><p class="muted" id="note"></p></div>
</div>
<script type="text/plain" id="main">
const D = window.__D, NOTES = __NOTES__, DEPTH = __DEPTH__, DEPTH_B = __DEPTH_B__, LEVEL = __LEVEL__, LEVEL_B = __LEVEL_B__, RIVER = __RIVER__, RIVER_B = __RIVER_B__, SPREAD = __SPREAD__, SPREAD_B = __SPREAD_B__, MEMBER = __MEMBER__, DRY = "__DRY__", SEA = "__SEA__";
const NS = "http://www.w3.org/2000/svg", G = D.grid, STEP = D.depth_step_m, NB = G.rows * G.cols, $ = i => document.getElementById(i);
const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0)), u32 = s => new Uint32Array(bytes(s).buffer), i16 = s => new Int16Array(bytes(s).buffer), i8 = s => new Int8Array(bytes(s).buffer);
const OWNER = bytes(D.owner), WBIT = bytes(D.water), LBIT = bytes(D.land_with_a_map), SBIT = bytes(D.water_blocks), bit = (B, b) => (B[b >> 3] >> (7 - (b & 7))) & 1;
const WPOS = new Int32Array(NB).fill(-1); { let p = 0; for (let b = 0; b < NB; b++) if (bit(SBIT, b)) WPOS[b] = p++; }
const RGB = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)], PAL = DEPTH.map(RGB), PALW = LEVEL.map(RGB), PALR = RIVER.map(RGB), PALS = SPREAD.map(RGB), cDry = RGB(DRY), cSea = RGB(SEA);
const clsW = v => { if (!isFinite(v)) return -1; for (let i = LEVEL.length - 1; i >= 0; i--) if (v >= LEVEL_B[i]) return i; return 0; };
const clsR = v => { if (!isFinite(v)) return -1; for (let i = RIVER.length - 1; i >= 0; i--) if (v >= RIVER_B[i]) return i; return 0; };
const clsS = v => { if (!(v >= SPREAD_B[0])) return -1; for (let i = SPREAD.length - 1; i >= 0; i--) if (v >= SPREAD_B[i]) return i; return -1; };
const cls = d => { if (!(d >= DEPTH_B[0])) return -1; for (let i = DEPTH.length - 1; i >= 0; i--) if (d >= DEPTH_B[i]) return i; return -1; };
const el = (n, a, p) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
const f2 = v => (v == null || !isFinite(v)) ? "n/a" : v.toFixed(2), MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const at = (issue, h) => { const d = new Date(issue.replace(" ", "T") + ":00Z"); d.setUTCHours(d.getUTCHours() + h); return d; };
const hh = (issue, h) => { const d = at(issue, h); return String(d.getUTCDate()).padStart(2, "0") + " " + MON[d.getUTCMonth()] + " " + String(d.getUTCHours()).padStart(2, "0") + " UTC"; };
let CASE = Object.keys(D.cases)[0], LEAD = 6, SEL = null, LW = null, BASE = null, MB = [], MEM = "product";
// MEM: which forecast the map shows. "product" = the forecast of the product; a number = that ensemble member; "mean" = mean of the members; "range" = largest minus smallest of the members
function setCase(k) { CASE = k; const c = D.cases[k]; LW = new Int32Array(NB).fill(-1); u32(c.land_wet.block).forEach((b, p) => { LW[b] = p; }); const d0 = bytes(c.land_wet.depth), r0 = i16(c.water.ref_cm), e0 = i8(c.water.delta_2cm); BASE = {dep: d0, ref: r0, del: e0};
  MB = (c.members || []).map(m => { const dd = bytes(m.depth_diff), rd = i16(m.ref_diff), ed = i8(m.delta_diff), dep = new Uint8Array(d0.length), ref = new Int16Array(r0.length), del = new Int8Array(e0.length);      // stored as differences from the product; the typed arrays wrap around as the packing did
    for (let i = 0; i < dep.length; i++) dep[i] = d0[i] + dd[i]; for (let i = 0; i < ref.length; i++) ref[i] = r0[i] + rd[i]; for (let i = 0; i < del.length; i++) del[i] = e0[i] + ed[i]; return {name: m.name, cycle: m.cycle, fc: m.fc, dep, ref, del}; });
  if (!MB.length || (typeof MEM === "number" && MEM >= MB.length)) MEM = "product"; if (MB.length && MEM === "product" && PEQ != null) MEM = PEQ; }
const lv1 = (A, p, i) => { if (A.ref[p] === -32768) return NaN; const d = A.del[p * 7 + i]; return d === -128 ? NaN : (A.ref[p] + 2 * d) / 100; }, dp1 = (A, p, i) => { const v = A.dep[p * 7 + i]; return v === 255 ? NaN : v * STEP; };
const PEQ = D.ensemble && typeof D.ensemble.product_equals === "number" ? D.ensemble.product_equals : null;      // the member that is the forecast of the product itself, when there is one
const many = () => MEM === "mean" || MEM === "range", cur = () => typeof MEM === "number" ? MB[MEM] : BASE;
function level(b, i, A) { const p = WPOS[b]; if (p < 0) return NaN; if (A) return lv1(A, p, i); if (many()) { let s = 0; for (const m of MB) s += lv1(m, p, i); return s / MB.length; } return lv1(cur(), p, i); }      // water level of a block (m)
function depth(b, i, A) { if (!bit(LBIT, b)) return NaN; const p = LW[b]; if (p < 0) return 0; if (A) return dp1(A, p, i); if (many()) { let s = 0; for (const m of MB) s += dp1(m, p, i); return s / MB.length; } return dp1(cur(), p, i); }      // depth of a land block (m); NaN: no map
function spread(b, i) { const w = asWater(b, i); let lo = Infinity, hi = -Infinity; for (const m of MB) { const v = w ? level(b, i, m) : depth(b, i, m); if (!isFinite(v)) return NaN; if (v < lo) lo = v; if (v > hi) hi = v; } return hi - lo; }      // largest minus smallest of the members (m)
const asWater = (b, i) => isFinite(level(b, i)) && (bit(WBIT, b) || !bit(LBIT, b));
// rivers between gauges: blocks on a river line, their ordinary level, their reach and place on it
const RV = D.river || null, RIV = new Int32Array(NB).fill(-1), RORD = RV ? i16(RV.ordinary_cm) : null, RRCH = RV ? new Uint16Array(bytes(RV.reach).buffer) : null, RKM = RV ? new Uint16Array(bytes(RV.km_x10).buffer) : null; if (RV) u32(RV.block).forEach((b, p) => { RIV[b] = p; });
const rise = (b, i) => RIV[b] < 0 ? NaN : level(b, i) - RORD[RIV[b]] / 100;

// the map: the whole lattice is painted once per forecast time and lead, the view is a window of it
const box = $("mapbox"), cv = $("map"), over = $("over"), full = document.createElement("canvas"); full.width = G.cols; full.height = G.rows;
let VW = 0, VH = 0, SC = 1, OX = 0, OY = 0, S0 = 1, VIEW = "all";
const X = lon => ((lon - G.lon_west_edge) / G.dlon - OX) * SC, Y = lat => (G.rows - (lat - G.lat_south_edge) / G.dlat - OY) * SC;
function paint() {
  const li = D.cases[CASE].leads_h.indexOf(LEAD), ctx = full.getContext("2d"), im = ctx.createImageData(G.cols, G.rows), px = im.data; let nAll = 0, n05 = 0, n25 = 0, vmax = 0;
  for (let r = 0; r < G.rows; r++) for (let q = 0; q < G.cols; q++) {
    const b = (G.rows - 1 - r) * G.cols + q, o = 4 * (r * G.cols + q); if (!OWNER[b]) continue; let col = bit(WBIT, b) ? cSea : cDry;
    if (MEM === "range") { const v = spread(b, li), i = clsS(v); if (isFinite(v)) { nAll++; if (v >= 0.05) n05++; if (v >= 0.25) n25++; if (v > vmax) vmax = v; } if (i >= 0) col = PALS[i]; }
    else if (asWater(b, li)) { if (RIV[b] >= 0) { const i = clsR(rise(b, li)); if (i >= 0) col = PALR[i]; } else { const i = clsW(level(b, li)); if (i >= 0) col = PALW[i]; } } else { const i = cls(depth(b, li)); if (i >= 0) col = PAL[i]; }
    px[o] = col[0]; px[o + 1] = col[1]; px[o + 2] = col[2]; px[o + 3] = 255;
  }
  ctx.putImageData(im, 0, 0);
  if (MEM === "range") $("rangesum").textContent = `At this hour ${n05.toLocaleString("en-US")} of the ${nAll.toLocaleString("en-US")} blocks with a map (${Math.round(0.16 * n05).toLocaleString("en-US")} km\u00b2) differ by 0.05 m or more between the members, ${n25.toLocaleString("en-US")} by 0.25 m or more; the largest difference is ${vmax.toFixed(2)} m. Zoom in to see single blocks.`;
}
function size() { VW = box.clientWidth; VH = Math.round(VW * 0.6); box.style.height = VH + "px"; const dpr = window.devicePixelRatio || 1; cv.width = Math.round(VW * dpr); cv.height = Math.round(VH * dpr); S0 = Math.min(VW / G.cols, VH / G.rows); }
function render() {
  SC = Math.max(S0, Math.min(40, SC)); const vw = VW / SC, vh = VH / SC; OX = vw >= G.cols ? (G.cols - vw) / 2 : Math.max(0, Math.min(G.cols - vw, OX)); OY = vh >= G.rows ? (G.rows - vh) / 2 : Math.max(0, Math.min(G.rows - vh, OY));
  const ctx = cv.getContext("2d"), dpr = cv.width / VW; ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height); ctx.imageSmoothingEnabled = SC < 2; ctx.imageSmoothingQuality = "high";
  ctx.setTransform(SC * dpr, 0, 0, SC * dpr, -OX * SC * dpr, -OY * SC * dpr); ctx.drawImage(full, 0, 0); drawOverlay();
}
function fitTo(name) {
  VIEW = name; let c0 = 0, c1 = G.cols, r0 = 0, r1 = G.rows;
  if (name !== "all") { const o = D.outlines[D.domains.indexOf(name)], xs = o.map(p => (p[0] - G.lon_west_edge) / G.dlon), ys = o.map(p => G.rows - (p[1] - G.lat_south_edge) / G.dlat); c0 = Math.min(...xs) - 8; c1 = Math.max(...xs) + 8; r0 = Math.min(...ys) - 8; r1 = Math.max(...ys) + 8; }
  SC = Math.min(VW / (c1 - c0), VH / (r1 - r0)); OX = (c0 + c1) / 2 - VW / SC / 2; OY = (r0 + r1) / 2 - VH / SC / 2; drawButtons(); render();
}
function zoomAt(px, py, f) { const bx = OX + px / SC, by = OY + py / SC; SC = Math.max(S0, Math.min(40, SC * f)); OX = bx - px / SC; OY = by - py / SC; VIEW = ""; drawButtons(); render(); }
function drawOverlay() {
  const c = D.cases[CASE]; over.innerHTML = ""; over.setAttribute("viewBox", `0 0 ${VW} ${VH}`);
  D.outlines.forEach((o, k) => { el("path", {d: o.map((p, i) => (i ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1)).join("") + "Z", fill: "none", stroke: "#5c5c58", "stroke-width": 1, "stroke-dasharray": "5 4"}, over);
    const xs = o.map(p => X(p[0])), ys = o.map(p => Y(p[1])), x = Math.min(...xs), y = Math.min(...ys), x1 = Math.max(...xs), y1 = Math.max(...ys); if (x1 < 60 || y1 < 30 || x > VW - 60 || y > VH - 10) return;      // the name of a grid only while a part of it is in view
    el("text", {x: Math.min(Math.max(4, x + 5), x1 - 90), y: Math.min(Math.max(15, y + 15), y1 - 4), "font-size": 13.5, fill: "#1a1a1a", "paint-order": "stroke", stroke: "#ffffff", "stroke-width": 3}, over).textContent = D.domains[k]; });
  D.gauges.forEach((g, n) => { if (!c.gauges[n]) return; const x = X(g.lon), y = Y(g.lat); if (x < -6 || y < -6 || x > VW + 6 || y > VH + 6) return; const on = SEL && SEL.type === "gauge" && SEL.n === n, ct = g.control.length > 0;
    el("circle", {cx: x, cy: y, r: on ? 7 : (SC < 1.2 ? 2.6 : 3.8), fill: ct ? "#1a1a1a" : "#ffffff", stroke: on ? "#c0392b" : (ct ? "#ffffff" : "#1a1a1a"), "stroke-width": on ? 2.6 : 0.9}, over); });
  if (SEL && SEL.type === "block") { const r = Math.floor(SEL.b / G.cols), q = SEL.b % G.cols, x = (q - OX) * SC, y = (G.rows - 1 - r - OY) * SC, a = Math.max(SC, 10), x0 = x + SC / 2 - a / 2, y0 = y + SC / 2 - a / 2;
    el("rect", {x: x0 - 2, y: y0 - 2, width: a + 4, height: a + 4, fill: "none", stroke: "#ffffff", "stroke-width": 1}, over); el("rect", {x: x0, y: y0, width: a, height: a, fill: "none", stroke: "#c0392b", "stroke-width": 2.6}, over); }
}
let drag = null, moved = false;
box.addEventListener("wheel", e => { e.preventDefault(); const r = box.getBoundingClientRect(); zoomAt(e.clientX - r.left, e.clientY - r.top, e.deltaY < 0 ? 1.3 : 1 / 1.3); }, {passive: false});
box.addEventListener("pointerdown", e => { moved = false; if (!e.target.closest(".zoom")) drag = {x: e.clientX, y: e.clientY, ox: OX, oy: OY}; });
window.addEventListener("pointermove", e => { if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (!moved && Math.hypot(dx, dy) < 4) return; moved = true; box.style.cursor = "grabbing"; OX = drag.ox - dx / SC; OY = drag.oy - dy / SC; if (VIEW) { VIEW = ""; drawButtons(); } render(); });
window.addEventListener("pointerup", () => { drag = null; box.style.cursor = "crosshair"; }); window.addEventListener("resize", () => { size(); render(); });
$("zin").onclick = () => zoomAt(VW / 2, VH / 2, 1.6); $("zout").onclick = () => zoomAt(VW / 2, VH / 2, 1 / 1.6);
box.addEventListener("click", e => {
  if (e.target.closest(".zoom")) return; if (moved) { moved = false; return; }
  const r = box.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top, c = D.cases[CASE]; let best = -1, bd = 8;
  D.gauges.forEach((g, n) => { if (!c.gauges[n]) return; const d = Math.hypot(X(g.lon) - px, Y(g.lat) - py); if (d < bd) { bd = d; best = n; } });
  if (best >= 0) return select({type: "gauge", n: best});
  const q = Math.floor(OX + px / SC), rt = Math.floor(OY + py / SC); if (q < 0 || q >= G.cols || rt < 0 || rt >= G.rows) return; select({type: "block", b: (G.rows - 1 - rt) * G.cols + q});
});

function caseLabel(k) { const c = D.cases[k], d = at(c.issue_utc, 0), t = d.getUTCDate() + " " + ["January","February","March","April","May","June","July","August","September","October","November","December"][d.getUTCMonth()] + " " + d.getUTCFullYear() + " " + String(d.getUTCHours()).padStart(2, "0") + " UTC";
  return "Forecast of " + t + (c.observed_after_from ? " (with the level observed afterwards at the gauges)" : " (newest; the level afterwards is not yet known)"); }
function drawButtons() {
  const c = $("cases"); c.innerHTML = ""; for (const k of Object.keys(D.cases)) { const b = document.createElement("button"); b.textContent = caseLabel(k); b.setAttribute("aria-pressed", k === CASE); b.onclick = () => { setCase(k); drawButtons(); paint(); render(); drawTable(); drawChart(); }; c.appendChild(b); }
  const v = $("views"); v.innerHTML = "<span class='muted'>View:</span>"; [["all", "Whole coast"]].concat(D.domains.slice().reverse().map(n => [n, n])).forEach(([k, t]) => { const b = document.createElement("button"); b.textContent = t; b.setAttribute("aria-pressed", k === VIEW); b.onclick = () => fitTo(k); v.appendChild(b); });
  const l = $("leads"); l.innerHTML = "<span class='muted'>Map for:</span>"; D.cases[CASE].leads_h.forEach(h => { const b = document.createElement("button"); b.textContent = h === 0 ? "last observation" : "+" + h + " h"; b.setAttribute("aria-pressed", h === LEAD); b.onclick = () => { LEAD = h; drawButtons(); paint(); render(); drawChart(); }; l.appendChild(b); });
  const m = $("members"), nm = MB.map(x => x.name).join(", "); m.hidden = !MB.length; m.innerHTML = "";
  if (MB.length) { m.innerHTML = "<span class='muted'>Wind and rain of the next 6 h from:</span>"; (PEQ == null ? [["product", "forecast of the product"]] : []).concat(MB.map((x, j) => [j, x.name + (j === PEQ ? " (as the product runs)" : "")]), [["mean", "mean of the " + MB.length], ["range", "difference between the " + MB.length]]).forEach(([k, t]) => { const b = document.createElement("button"); b.textContent = t; b.setAttribute("aria-pressed", k === MEM); b.onclick = () => { MEM = k; drawButtons(); paint(); render(); drawChart(); }; m.appendChild(b); }); }
  $("valuekey").hidden = MEM === "range"; $("rangekey").hidden = MEM !== "range";
  const when = (LEAD === 0 ? "at the forecast time (from the last observations)" : LEAD + " h ahead") + ", valid " + hh(D.cases[CASE].issue_utc, LEAD);
  $("maptitle").textContent = MEM === "range" ? "Difference between the ensemble members (" + nm + "), largest minus smallest, " + when : "Depth on land and water level on the water " + when + (typeof MEM === "number" ? "; wind and rain of the next 6 h from " + MB[MEM].name : MEM === "mean" ? "; mean of the ensemble members (" + nm + ")" : "");
}
function drawTable() { const c = D.cases[CASE]; let h = "<tr><th>Domain</th><th>Gauges with a forecast</th><th>Control points with a value, 6 h ahead</th><th>Flood map</th></tr>";
  D.domains.forEach(n => { const i = c.domains[n], ng = D.gauges.filter((g, k) => c.gauges[k] && g.domains.includes(n)).length; h += `<tr><td>${n}</td><td>${ng}</td><td>${i.control_points - i.filled_from_the_others_6h} of ${i.control_points}</td><td>${NOTES[n].short}</td></tr>`; }); $("domtable").innerHTML = h; }
function drawBar() { let h = ""; DEPTH.forEach((c, i) => { h += `<span class="t">${DEPTH_B[i]}</span><span class="sw" style="background:${c}"></span>`; }); $("bar").innerHTML = h;
  h = ""; LEVEL.forEach((c, i) => { h += `<span class="t">${i ? LEVEL_B[i] : ""}</span><span class="sw" style="background:${c}"></span>`; }); $("bar2").innerHTML = h;
  h = ""; SPREAD.forEach((c, i) => { h += `<span class="t">${SPREAD_B[i]}</span><span class="sw" style="background:${c}"></span>`; }); $("bar4").innerHTML = h;
  if (RV) { h = ""; RIVER.forEach((c, i) => { h += `<span class="t">${i ? RIVER_B[i] : ""}</span><span class="sw" style="background:${c}"></span>`; }); $("bar3").innerHTML = h; $("riverkey").hidden = false; } }
function select(s) { SEL = s; drawOverlay(); drawChart(); }

function drawChart() {
  const c = D.cases[CASE], g = $("chart"), read = $("read"), note = $("note"); g.innerHTML = ""; read.innerHTML = ""; note.textContent = ""; if (!SEL) return;
  let hours = c.leads_h, line = null, lo = null, hi = null, obs = null, obsH = null, mode = "level", title = "", unit = "m", txt = "", ens = null;
  const num = v => isFinite(v) ? v : null;
  if (SEL.type === "gauge") { const a = D.gauges[SEL.n], s = c.gauges[SEL.n]; title = a.name + " (" + (a.source === "NOAA_COOPS" ? "NOAA " : a.source === "USGS" ? "USGS " : "") + a.id + ", " + a.lat.toFixed(3) + "°N, " + (-a.lon).toFixed(3) + "°W)";
    if (!s) { $("charttitle").textContent = title; read.textContent = "No forecast at this gauge for this forecast time."; setLegend("none"); return; }
    mode = "gauge"; unit = "m, " + (a.datum === "NAVD88" ? "NAVD88" : "datum of the gauge"); const last = s.before[s.before.length - 1]; line = [last].concat(s.fc); lo = [last].concat(s.lo); hi = [last].concat(s.hi);
    if (MB.length && MB.every(m => m.fc[SEL.n] && m.fc[SEL.n].every(v => v != null))) ens = MB.map((m, j) => ({name: m.name, col: MEMBER[j], a: [last].concat(m.fc[SEL.n])}));
    obsH = []; obs = []; for (let h = -12; h <= 0; h++) { obsH.push(h); obs.push(s.before[h + 12]); } if (s.after) s.after.forEach((v, i) => { obsH.push(i + 1); obs.push(v); });
    const b = a.block, li = c.leads_h.indexOf(LEAD), dn = b >= 0 && OWNER[b] ? D.domains[OWNER[b] - 1] : null;
    txt = "Forecast of the water-level model (LSTM, mean of five models) at the gauge itself, from the readings up to the forecast time." + (a.control.length ? " Control point of the mapping model of " + a.control.join(" and ") + "." : " Not a control point of a mapping model.");
    if (dn) txt += " The flood map (" + dn + ") in the 400 m block of this gauge, " + (LEAD === 0 ? "at the forecast time" : LEAD + " h ahead") + ": " + (asWater(b, li) ? "water level " + f2(level(b, li)) + " " + NOTES[dn].unit : isFinite(depth(b, li)) ? "depth on land " + f2(depth(b, li)) + " m" : "no map") + "."; }
  else { const b = SEL.b, la = G.lat_south_edge + (Math.floor(b / G.cols) + 0.5) * G.dlat, lo_ = G.lon_west_edge + (b % G.cols + 0.5) * G.dlon, dn = OWNER[b] ? D.domains[OWNER[b] - 1] : null; title = "Point " + la.toFixed(3) + "°N, " + (-lo_).toFixed(3) + "°W (400 m block)" + (dn ? ", " + dn : "");
    const li = c.leads_h.indexOf(LEAD), w = dn && (asWater(b, li) || c.leads_h.some((h, i) => asWater(b, i)));
    if (!dn) { $("charttitle").textContent = title; read.textContent = "Outside the three domains."; setLegend("none"); return; }
    if (w) { mode = "water"; unit = NOTES[dn].unit; line = c.leads_h.map((h, i) => num(level(b, i))); txt = NOTES[dn].water; if (MB.length) ens = MB.map((m, j) => ({name: m.name, col: MEMBER[j], a: c.leads_h.map((h, i) => num(level(b, i, m)))}));
      if (RIV[b] >= 0) { const p = RIV[b], rc = RV.reaches[RRCH[p]], gu = D.gauges[rc.up], gd = D.gauges[rc.down], km = RKM[p] / 10, rs = rise(b, li), nm = x => x.name + " (USGS " + x.id + ")";
        if (rc.gauge) { title += ", river gauge"; txt = "River gauge " + nm(gu) + " stands in this block: the level here is the forecast at the gauge itself (water-level model, LSTM). Ordinary level of the gauge (median of 2023 to 2026): " + f2(RORD[p] / 100) + " m NAVD88" + (isFinite(rs) ? "; " + (LEAD === 0 ? "at the forecast time" : LEAD + " h ahead") + " the river stands " + (rs >= 0 ? "+" : "") + rs.toFixed(2) + " m from it." : "."); }
        else { title += ", river between gauges"; txt = "River between two gauges: " + nm(gu) + ", " + km.toFixed(km < 10 ? 1 : 0) + " km up the river, and " + nm(gd) + ", " + Math.max(0, rc.km - km).toFixed(rc.km - km < 10 ? 1 : 0) + " km down the river. The level is the forecast at the two gauges, each above its own ordinary level, carried along the river by distance and set on the ordinary water line of the river (fine terrain of USGS 3DEP along the river, tied to the ordinary levels of the gauges). Ordinary level here: " + f2(RORD[p] / 100) + " m NAVD88" + (isFinite(rs) ? "; " + (LEAD === 0 ? "at the forecast time" : LEAD + " h ahead") + " the river stands " + (rs >= 0 ? "+" : "") + rs.toFixed(2) + " m from it" : "") + ". __RIVERCHECK__"; } } }
    else if (bit(LBIT, b)) { mode = "depth"; line = c.leads_h.map((h, i) => num(depth(b, i))); if (MB.length) ens = MB.map((m, j) => ({name: m.name, col: MEMBER[j], a: c.leads_h.map((h, i) => num(depth(b, i, m)))})); txt = NOTES[dn].land + " No range here: there are no observations of depth to take one from."; }
    else { $("charttitle").textContent = title; read.textContent = bit(WBIT, b) ? "Water without a level: no mapping model in this block (Louisiana100m: sea beyond the 200 m isobath)." : "No flood map at this point: the cells of this block have no mapping model (never or hardly ever flooded in the training runs)."; setLegend("none"); return; } }
  if (MEM === "product") ens = null;      // the chart follows the buttons: the forecast of the product alone, or the members
  let emean = null, elo = null, ehi = null;
  if (ens) { const ok = i => ens.every(e => e.a[i] != null); emean = hours.map((h, i) => ok(i) ? ens.reduce((t, e) => t + e.a[i], 0) / ens.length : null); elo = hours.map((h, i) => ok(i) ? Math.min(...ens.map(e => e.a[i])) : null); ehi = hours.map((h, i) => ok(i) ? Math.max(...ens.map(e => e.a[i])) : null);
    txt += " Ensemble: each coloured line is " + (mode === "gauge" ? "the same forecast" : "the map from the same forecast") + " with the wind and rain of the next 6 h from another atmospheric forecast product (" + ens.map(e => e.name).join(", ") + "); the dashed line is their mean. Water-level model and readings are the same, so the lines part only where the wind or rain of these 6 h matters."; }
  $("charttitle").textContent = title; note.textContent = txt; const hasObs = !!obs && obs.some(v => v != null), after = hasObs && obsH.some((h, i) => h > 0 && obs[i] != null); setLegend(mode, hasObs, after, ens);
  const L = 52, R = 14, T = 14, B = 44, PW = 560 - L - R, PH = 350 - T - B, h0 = mode === "gauge" ? -12 : 0, h1 = 6;
  let all = line.filter(v => v != null); if (mode === "gauge") all = all.concat(lo, hi, obs).filter(v => v != null); if (ens) ens.forEach(e => { all = all.concat(e.a.filter(v => v != null)); }); if (mode === "depth") all.push(0, 0.5); if (!all.length) { read.textContent = "No value here for this forecast time."; return; }
  let y0 = Math.min(...all), y1 = Math.max(...all); const pad = Math.max(0.08, 0.07 * (y1 - y0)); y1 += pad; y0 = mode === "depth" ? 0 : y0 - pad;
  const PX = h => L + (h - h0) / (h1 - h0) * PW, PY = v => T + (y1 - v) / (y1 - y0) * PH, step = [0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5].find(q => (y1 - y0) / q <= 7) || 10;
  for (let v = Math.ceil(y0 / step - 1e-9) * step; v <= y1 + 1e-9; v += step) { el("line", {x1: L, x2: L + PW, y1: PY(v), y2: PY(v), stroke: "#e8e7e2", "stroke-width": 1}, g); el("text", {x: L - 7, y: PY(v) + 4.5, "text-anchor": "end", "font-size": 13, fill: "#1a1a1a"}, g).textContent = v.toFixed(step === 0.25 || step === 0.05 ? 2 : 1); }
  for (let h = Math.ceil(h0 / 3) * 3; h <= h1; h += (h1 - h0 > 8 ? 3 : 1)) { el("line", {x1: PX(h), x2: PX(h), y1: T + PH, y2: T + PH + 5, stroke: "#1a1a1a"}, g); el("text", {x: PX(h), y: T + PH + 19, "text-anchor": "middle", "font-size": 13, fill: "#1a1a1a"}, g).textContent = (h > 0 ? "+" : "") + h; }
  el("text", {x: L + PW / 2, y: 346, "text-anchor": "middle", "font-size": 13.5, fill: "#1a1a1a"}, g).textContent = "Hours from the forecast time (" + hh(c.issue_utc, 0) + ")";
  el("text", {x: 14, y: T + PH / 2, "text-anchor": "middle", "font-size": 13.5, fill: "#1a1a1a", transform: `rotate(-90 14 ${T + PH / 2})`}, g).textContent = mode === "depth" ? "Water depth on land (m)" : "Water level (" + unit + ")";
  const path = a => { let d = "", open = false; hours.forEach((h, i) => { if (a[i] == null) { open = false; return; } d += (open ? "L" : "M") + PX(h) + " " + PY(a[i]); open = true; }); return d; };
  if (ens && elo.every(v => v != null)) { let d = ""; hours.forEach((h, i) => { d += (i ? "L" : "M") + PX(h) + " " + PY(ehi[i]); }); for (let i = hours.length - 1; i >= 0; i--) d += "L" + PX(hours[i]) + " " + PY(elo[i]); el("path", {d: d + "Z", fill: "#dcdcd8", stroke: "none"}, g); }
  else if (mode === "gauge" && lo.every(v => v != null) && hi.every(v => v != null)) { let d = ""; hours.forEach((h, i) => { d += (i ? "L" : "M") + PX(h) + " " + PY(hi[i]); }); for (let i = hours.length - 1; i >= 0; i--) d += "L" + PX(hours[i]) + " " + PY(lo[i]); el("path", {d: d + "Z", fill: "#9cc3ea", stroke: "none"}, g); }
  if (mode === "gauge") { el("line", {x1: PX(0), x2: PX(0), y1: T, y2: T + PH, stroke: "#7a7a75", "stroke-width": 1, "stroke-dasharray": "2 3"}, g); el("text", {x: PX(0) - 5, y: T + 12, "text-anchor": "end", "font-size": 12.5, fill: "#5c5c58"}, g).textContent = "observed before"; el("text", {x: PX(0) + 5, y: T + 12, "font-size": 12.5, fill: "#5c5c58"}, g).textContent = "forecast"; }
  if (ens) { ens.forEach(e => { el("path", {d: path(e.a), fill: "none", stroke: e.col, "stroke-width": 2, "stroke-linejoin": "round"}, g); }); el("path", {d: path(emean), fill: "none", stroke: "#1a1a1a", "stroke-width": 2, "stroke-dasharray": "6 4"}, g); }
  else { el("path", {d: path(line), fill: "none", stroke: "#1a56a6", "stroke-width": 2.5, "stroke-linejoin": "round"}, g);
    hours.forEach((h, i) => { if (line[i] != null && !(mode === "gauge" && i === 0)) el("circle", {cx: PX(h), cy: PY(line[i]), r: 3.4, fill: "#1a56a6", stroke: "#fff", "stroke-width": 1.2}, g); }); }
  if (hasObs) obsH.forEach((h, i) => { if (obs[i] != null) el("circle", {cx: PX(h), cy: PY(obs[i]), r: 4, fill: "#fff", stroke: "#1a1a1a", "stroke-width": 1.4}, g); });
  el("rect", {x: L, y: T, width: PW, height: PH, fill: "none", stroke: "#1a1a1a", "stroke-width": 1}, g);
  const guide = el("line", {x1: 0, x2: 0, y1: T, y2: T + PH, stroke: "#1a1a1a", "stroke-width": 1, visibility: "hidden"}, g), hit = el("rect", {x: L, y: T, width: PW, height: PH, fill: "transparent"}, g);
  const show = h => { const i = hours.indexOf(h), o = hasObs ? obs[obsH.indexOf(h)] : null; let t = `<b>${h === 0 ? "forecast time" : (h > 0 ? "+" : "") + h + " h"} (${hh(c.issue_utc, h)})</b><table>`;
    if (ens && !(mode === "gauge" && h <= 0)) { ens.forEach(e => { t += `<tr><td><span style="display:inline-block;width:16px;border-top:2.5px solid ${e.col};vertical-align:middle;margin-right:6px"></span>${e.name}</td><td>${f2(e.a[i])} m</td></tr>`; });
      t += `<tr><td>mean of the ${ens.length}</td><td>${f2(emean[i])} m</td></tr><tr><td>largest minus smallest</td><td>${elo[i] == null ? "n/a" : (ehi[i] - elo[i]).toFixed(2) + " m"}</td></tr>`;
      if (mode === "gauge" && after) t += `<tr><td>observed afterwards</td><td>${f2(o)} m</td></tr>` + (o != null && emean[i] != null ? `<tr><td>mean minus observed</td><td>${(emean[i] - o >= 0 ? "+" : "") + (emean[i] - o).toFixed(2)} m</td></tr>` : ""); }
    else if (mode === "depth") t += `<tr><td>depth</td><td>${f2(line[i])} m</td></tr>`;
    else if (mode === "water") t += `<tr><td>water level</td><td>${f2(line[i])} m</td></tr>`;
    else { if (h > 0) t += `<tr><td>forecast</td><td>${f2(line[i])} m</td></tr><tr><td>lowest to highest of the five models</td><td>${f2(lo[i])} to ${f2(hi[i])} m</td></tr>` + (after ? `<tr><td>observed afterwards</td><td>${f2(o)} m</td></tr>` + (o != null && line[i] != null ? `<tr><td>forecast minus observed</td><td>${(line[i] - o >= 0 ? "+" : "") + (line[i] - o).toFixed(2)} m</td></tr>` : "") : ""); else t += `<tr><td>observed${h === 0 ? " (last observation)" : ""}</td><td>${f2(o)} m</td></tr>`; }
    read.innerHTML = t + "</table>"; guide.setAttribute("x1", PX(h)); guide.setAttribute("x2", PX(h)); guide.setAttribute("visibility", "visible"); };
  hit.onmousemove = e => { const r = g.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * 560; show(Math.max(h0, Math.min(h1, Math.round(h0 + (px - L) / PW * (h1 - h0))))); };
  show(LEAD);
}
function setLegend(mode, withObs, after, ens) {
  document.querySelectorAll(".legend > span").forEach(e => { e.hidden = mode === "none"; }); if (mode === "none") { $("chart").innerHTML = ""; return; }
  document.querySelector(".legend .rg").hidden = mode !== "gauge"; document.querySelector(".legend .ob").hidden = !withObs; $("lg-obs").textContent = after ? "observed (after the forecast time: known afterwards)" : "observed up to the forecast time";
  const le = $("lg-ens"); le.hidden = !ens; $("lg-line").parentElement.hidden = !!ens; if (ens) { document.querySelector(".legend .rg").hidden = true;
    le.innerHTML = ens.map(e => `<span><i class="k" style="background:none;border-top:2.5px solid ${e.col};height:0"></i>${e.name}</span>`).join("") + `<span><i class="k" style="background:none;border-top:2.5px dashed #1a1a1a;height:0"></i>mean of the ${ens.length}</span><span><i class="k" style="background:#dcdcd8"></i>lowest to highest of the ${ens.length}</span>`; }
  $("lg-line").textContent = mode === "gauge" ? "forecast of the water-level model" : mode === "water" ? "water level of the flood map" : "depth of the flood map";
}
setCase(CASE); if (D.ensemble) $("ensintro").textContent = "Ensemble: the same forecast is also made with the wind and rain of the next 6 h from " + D.ensemble.members.join(", ") + "; the buttons above the map show one of them, their mean or the difference between them, and the chart then draws one line per product. "; size(); drawBar(); drawTable(); paint(); { let v = "all", q = null; try { q = new URLSearchParams(location.hash.slice(1)); const h = q.get("view"); if (D.domains.includes(h)) v = h; const t = q.get("time"); if (t && D.cases[t]) setCase(t);
    const m = q.get("show"), j = MB.findIndex(x => x.name === m); if (MB.length && (m === "mean" || m === "range")) MEM = m; else if (j >= 0) MEM = j; } catch (e) {}
  fitTo(v); drawButtons(); paint(); render(); }
// the address can open the page in a given state: #view=Galveston100m (one domain), &time=20261216T12, &show=RAP | mean | range (an ensemble member, their mean, the difference between them), &gauge=8771450
{ const c = D.cases[CASE]; let want = "8771450"; try { want = new URLSearchParams(location.hash.slice(1)).get("gauge") || want; } catch (e) {} let n = D.gauges.findIndex((g, k) => g.id === want && c.gauges[k]); if (n < 0) n = D.gauges.findIndex((g, k) => c.gauges[k]); if (n >= 0) select({type: "gauge", n: n}); }
</script>
<script>
// the data are packed (gzip) to keep the file small: unpacked here, then the page is started
(async () => { const b = Uint8Array.from(atob("__DATAZ__"), c => c.charCodeAt(0)); window.__D = await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
  const s = document.createElement("script"); s.textContent = document.getElementById("main").textContent; document.body.appendChild(s); })().catch(e => { document.body.insertAdjacentHTML("beforeend", "<p>The page could not read its data: " + e + "</p>"); });
</script></body></html>
"""


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--louisiana-training", default=LOUISIANA_TRAINING, help="what the mapping model of Louisiana100m was trained on, as the page names it (when the maps come from another mapping model)")
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; assert LOUISIANA_TRAINING in NOTES["Louisiana100m"]["short"]
    NOTES["Louisiana100m"]["short"] = NOTES["Louisiana100m"]["short"].replace(LOUISIANA_TRAINING, a.louisiana_training)
    packed = Path(a.data).read_bytes(); data = json.loads(gzip.decompress(packed)); assert set(data["domains"]) <= set(NOTES), "a domain without a description"
    page = PAGE
    for k, v in (("__DATAZ__", base64.b64encode(packed).decode()), ("__NOTES__", json.dumps(NOTES)), ("__DEPTH__", json.dumps(DEPTH)), ("__DEPTH_B__", json.dumps(DEPTH_B)), ("__LEVEL__", json.dumps(LEVEL)), ("__LEVEL_B__", json.dumps(LEVEL_B)), ("__RIVER__", json.dumps(RIVER)), ("__RIVER_B__", json.dumps(RIVER_B)), ("__SPREAD__", json.dumps(SPREAD)), ("__SPREAD_B__", json.dumps(SPREAD_B)), ("__MEMBER__", json.dumps(MEMBER)), ("__RIVERCHECK__", RIVER_CHECK), ("__DEPTHMID__", DEPTH[3]), ("__LEVELMID__", LEVEL[3]), ("__RIVERMID__", RIVER[3]), ("__DRYKEY__", DRY), ("__DRY__", DRY), ("__SEA__", SEA)):
        assert page.count(k) == 1, k; page = page.replace(k, v)
    out.write_text(page, encoding="utf-8", newline="\n"); print("forecast times:", ", ".join(f"{c['issue_utc']} UTC" + (" (observed afterwards)" if c.get("observed_after_from") else "") for c in data["cases"].values()))
    print("->", out, f"{len(page) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
