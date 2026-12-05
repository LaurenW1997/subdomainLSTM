"""Page: the flood map as it is, and a time series with its range behind every point (click the map).

One self-contained HTML file (no scripts or data from outside). The map is the most likely depth of a replayed forecast time in
400 m blocks, for the lead chosen. A click on a marsh gauge or anywhere on the marsh half draws the water level for leads 0 to
6 h with the range of all gauges (0.1 to 0.9 quantile) and the envelope (largest excess and shortfall of the gauges around in
nine storms); at a gauge also the level observed afterwards. A click outside the marsh half draws the depth of the mapping
model without a range. The water is drawn too, by its water level from the mapping model tied to the gauges: the water of the land
model (river, lakes, channels) and that of the ocean model (bays, sea) are named apart, and both have a range and an envelope
(the product shows the depth on land only); a click there draws that level, at a gauge standing in the water with the level
observed. Where the data hold the Atchafalaya floodway from its gauges (floodmap_click_data.py: floodway_blocks, and the water
blocks flagged floodway) the depth and the level there are those of the stored map, named as such, without a range.
Made from replays; not part of the product. A scheduled run whose data carry observed levels at the gauges in the water
(floodmap_click_data.py --readings) is named as such and opens on one of these gauges.
With --unreliable the observed values of a marsh gauge inside a listed period (a sensor that drifts) are marked: drawn struck out in
the chart, named in the table, a cross on the dot of the map; they stay on the page. The map and the ranges do not use them (the
level comes from the real-time gauges, the ranges from nine earlier storms).
Input : --data JSON of floodmap_click_data.py, --coast map_v3_map_coarse.npz (water bodies on the same 400 m blocks),
        --unreliable CSV (site, start_utc, end_utc, what; days, both ends included)
Output: --out HTML; on standard output the gauges marked at every time and the RMSE of the marsh gauges 6 h ahead with and without them
        --box W E S N of the picture (default: the area the earlier product covered)
Usage : python floodmap_click_page.py --data FILE --coast FILE --out FILE [--unreliable FILE] [--box -94.11 -88.39 28.74 31.15]
"""
from __future__ import annotations

import argparse
import base64
import csv
import gzip
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0]; DRY, WATER = "#f5f4f0", "#dfe6ee"
LEVEL = ["#eef7f4", "#d3ebe5", "#aedbd1", "#82c6b9", "#55ad9f", "#2f9082", "#177164", "#0b4f47"]; LEVEL_B = [-99, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.5]      # water level on the water (m), lower bound of each class
BOX = (-94.0, -88.6, 28.9, 30.65)                                         # lon0, lon1, lat0, lat1 of the picture
LABEL = {"20240911T18": "Hurricane: forecast of 11 September 2024 18 UTC (4 h before the landfall of Francine)", "20240620T12": "High water without a hurricane: forecast of 20 June 2024 12 UTC", "20240828T05": "Ordinary day: forecast of 28 August 2024 05 UTC", "20241005T03": "Ordinary day, three gauges back from a drift of the sensor: forecast of 5 October 2024 03 UTC", "20250607T05": "High river (Baton Rouge at 10 m): forecast of 7 June 2025 05 UTC"}

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Flood map with a time series behind every point</title>
<style>
:root { --ink:#1a1a1a; --muted:#5c5c58; --line:#d9d8d2; --blue:#1a56a6; --inner:#9cc3ea; --outer:#dbe9f8; --ground:#8a6d3b; }
* { box-sizing:border-box; }
body { margin:0; padding:18px 16px 28px; background:#ffffff; color:var(--ink); font-family:"Times New Roman", Times, serif; font-size:16px; line-height:1.4; }
h1 { font-size:21px; font-weight:normal; margin:0 0 4px; } p { margin:4px 0; } .muted { color:var(--muted); font-size:14.5px; }
.row { display:flex; flex-wrap:wrap; gap:8px; margin:10px 0; align-items:center; }
button { font:inherit; font-size:15px; padding:6px 12px; border:1px solid var(--line); background:#fff; color:var(--ink); border-radius:6px; cursor:pointer; text-align:left; }
button[aria-pressed="true"] { border-color:var(--ink); box-shadow:inset 0 0 0 1px var(--ink); } .leads button { padding:3px 9px; font-size:14.5px; }
.wrap { display:grid; grid-template-columns:minmax(0, 1.35fr) minmax(0, 1fr); gap:18px; align-items:start; }
@media (max-width: 900px) { .wrap { grid-template-columns:1fr; } }
.panel { border:1px solid var(--line); border-radius:8px; padding:10px 12px 12px; } .panel h2 { font-size:16.5px; font-weight:normal; margin:0 0 6px; }
#mapbox { position:relative; width:100%; border:1px solid var(--ink); cursor:crosshair; overflow:hidden; touch-action:none; user-select:none; } #mapinner { position:absolute; left:0; top:0; width:100%; height:100%; transform-origin:0 0; }
#mapinner canvas, #mapinner svg { position:absolute; left:0; top:0; width:100%; height:100%; display:block; }
.zoom { position:absolute; right:8px; top:8px; display:flex; flex-direction:column; gap:4px; } .zoom button { width:32px; height:30px; padding:0; text-align:center; font-size:18px; line-height:1; background:#fff; border-color:#8a8a86; }
#chart { display:block; width:100%; height:auto; }
.bar { display:flex; align-items:center; margin-top:8px; font-size:13.5px; flex-wrap:wrap; } .bar span.sw { width:34px; height:12px; display:inline-block; border-top:1px solid #9a9a95; border-bottom:1px solid #9a9a95; } .bar span.t { width:34px; margin-left:-17px; margin-right:-17px; text-align:center; position:relative; top:14px; }
.legend { display:flex; flex-wrap:wrap; gap:6px 16px; font-size:14px; margin:8px 0 2px; } .legend span { display:inline-flex; align-items:center; gap:6px; } .legend span[hidden] { display:none; }
.k { display:inline-block; width:26px; height:12px; } .read { font-size:15px; min-height:118px; margin-top:6px; } .read b { font-weight:normal; text-decoration:underline; text-decoration-color:var(--line); }
table { border-collapse:collapse; font-size:14.5px; margin-top:6px; } td, th { padding:2px 10px 2px 0; text-align:left; font-weight:normal; } th { color:var(--muted); }
</style></head><body>
<h1>Flood map with a time series behind every point</h1>
<p class="muted">On land the map is the most likely depth, as the trial product draws it; on the water it is the water level: the rivers, lakes and channels of the land model (the Mississippi among them) and the bays and the sea of the ocean model. Click a gauge or any point of the map to see the water level there for the next 6 h. Made from __NCASES__; not part of the product.</p>
<div class="row" id="cases"></div>
<div class="wrap">
  <div class="panel"><h2 id="maptitle"></h2><div class="row leads" id="leads" style="margin:2px 0 8px"></div>
    <div id="mapbox"><div id="mapinner"><canvas id="map"></canvas><svg id="over" role="img" aria-label="Flood map: click a gauge or a point"></svg></div>
      <div class="zoom"><button id="zin" aria-label="Zoom in" title="Zoom in">+</button><button id="zout" aria-label="Zoom out" title="Zoom out">&minus;</button><button id="zall" aria-label="Whole map" title="Whole map" style="font-size:13px">all</button></div></div>
    <p class="muted" style="margin:8px 0 0">Land: water depth (m), largest of each 400 m block</p><div class="bar" id="bar" style="margin-top:2px"></div>
    <p class="muted" style="margin:24px 0 0">Water: water level (m NAVD88; mapping model tied to the gauges, in the Atchafalaya floodway the gauges of the floodway), mean of each 400 m block</p><div class="bar" id="bar2" style="margin-top:2px"></div>
    <p class="muted" style="margin-top:24px">Dots: marsh gauges, coloured by the most likely depth at the gauge. Squares: gauges standing in the water. A cross on a dot: the observed values of that gauge are marked as not reliable at this time (drift of the sensor); the map does not use them. __AREA_NOTE__ In the Atchafalaya floodway south of 30.0&deg;N the level, on land and on the water, is that of the gauges of the floodway (not the mapping model). Scroll or use + and &minus; to zoom, drag to move; the map stays in 400 m blocks.</p></div>
  <div class="panel"><h2 id="charttitle">Click the map</h2><svg id="chart" viewBox="0 0 560 350" role="img" aria-label="Time series at the point"></svg>
    <div class="legend">
      <span><i class="k" style="background:none;border-top:2.5px solid var(--blue);height:0"></i><span id="lg-line">most likely level</span></span>
      <span class="lv"><i class="k" style="background:var(--inner)"></i>range of all gauges (8 times in 10)</span>
      <span class="lv"><i class="k" style="background:var(--outer)"></i><span id="lg-env">envelope (largest excess and shortfall seen in nine storms)</span></span>
      <span class="lv gr"><i class="k" style="background:none;border-top:1.5px dashed var(--ground);height:0"></i><span id="lg-ground">ground</span></span>
      <span class="ob"><svg width="14" height="14"><circle cx="7" cy="7" r="4" fill="#fff" stroke="#1a1a1a" stroke-width="1.4"/></svg>observed (known afterwards; not in real time)</span>
      <span class="ou"><svg width="14" height="14"><circle cx="7" cy="7" r="4" fill="#fff" stroke="#8a8a86" stroke-width="1.4"/><path d="M2 2L12 12M12 2L2 12" stroke="#8a8a86" stroke-width="1.4"/></svg>observed, marked as not reliable (drift of the sensor)</span>
    </div>
    <div class="read" id="read"></div><p class="muted" id="note"></p></div>
</div>
<script type="text/plain" id="main">
const D = window.__D, WATER = __WATER__, LABEL = __LABEL__, BOX = __BOX__, DEPTH = __DEPTH__, DEPTH_B = __DEPTH_B__, LEVEL = __LEVEL__, LEVEL_B = __LEVEL_B__, DRY = "__DRY__", SEA = "__SEA__";
const NS = "http://www.w3.org/2000/svg", G = D.grid, STEP = D.depth_step_m;
const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0)), u32 = s => new Uint32Array(bytes(s).buffer), u16 = s => new Uint16Array(bytes(s).buffer), i16 = s => new Int16Array(bytes(s).buffer);
const C0 = Math.max(0, Math.round((BOX[0] - G.lon0) / G.dlon)), C1 = Math.min(G.cols - 1, Math.round((BOX[1] - G.lon0) / G.dlon)), R0 = Math.max(0, Math.round((BOX[2] - G.lat0) / G.dlat)), R1 = Math.min(G.rows - 1, Math.round((BOX[3] - G.lat0) / G.dlat));
const NCOL = C1 - C0 + 1, NROW = R1 - R0 + 1, LONW = G.lon0 + (C0 - 0.5) * G.dlon, LONE = G.lon0 + (C1 + 0.5) * G.dlon, LATS = G.lat0 + (R0 - 0.5) * G.dlat, LATN = G.lat0 + (R1 + 0.5) * G.dlat;
const K = 200, W = (LONE - LONW) * Math.cos(29.7 * Math.PI / 180) * K, H = (LATN - LATS) * K;
const KIND = new Uint8Array(G.rows * G.cols), MPOS = new Int32Array(G.rows * G.cols).fill(-1), M = {block: u32(D.marsh_blocks.block), gauge: u16(D.marsh_blocks.gauge), weight: bytes(D.marsh_blocks.weight), ground: i16(D.marsh_blocks.ground_mm)};
M.block.forEach((b, p) => { KIND[b] = 1; MPOS[b] = p; }); u32(D.mapping_blocks).forEach(b => { KIND[b] = 2; }); u32(D.leveed_blocks).forEach(b => { KIND[b] = 3; }); const FPOS = new Int32Array(G.rows * G.cols).fill(-1); if (D.floodway_blocks) u32(D.floodway_blocks).forEach((b, p) => { KIND[b] = 4; FPOS[b] = p; }); const WBITS = bytes(WATER), isWater = b => (WBITS[b >> 3] >> (7 - (b & 7))) & 1;
const WLPOS = new Int32Array(G.rows * G.cols).fill(-1), WG = D.water_gauges || []; if (D.water_blocks) u32(D.water_blocks.block).forEach((b, p) => { WLPOS[b] = p; });
const OCB = D.water_blocks && D.water_blocks.ocean_model ? bytes(D.water_blocks.ocean_model) : null, ofOcean = b => { const p = WLPOS[b]; return OCB && p >= 0 ? (OCB[p >> 3] >> (7 - (p & 7))) & 1 : 0; };      // water of the ocean model (else of the land model: river, lake, channel)
const FWB = D.water_blocks && D.water_blocks.floodway ? bytes(D.water_blocks.floodway) : null, ofFloodway = b => { const p = WLPOS[b]; return FWB && p >= 0 ? (FWB[p >> 3] >> (7 - (p & 7))) & 1 : 0; };      // water of the Atchafalaya floodway: the level of the gauges of the floodway
const RGB = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)], PAL = DEPTH.map(RGB), PALW = LEVEL.map(RGB), cDry = RGB(DRY), cSea = RGB(SEA);
const clsW = v => { if (!isFinite(v)) return -1; for (let i = LEVEL.length - 1; i >= 0; i--) if (v >= LEVEL_B[i]) return i; return 0; };
const cls = d => { if (!(d >= DEPTH_B[0])) return -1; for (let i = DEPTH.length - 1; i >= 0; i--) if (d >= DEPTH_B[i]) return i; return -1; };
let CASE = Object.keys(D.cases)[0], LEAD = 6, SEL = null, FDEP = null, WPOS = null, WDEP = null, WL0 = null, WLD = null, WENV = null;
const el = (n, a, p) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
const f2 = v => (v == null || !isFinite(v)) ? "n/a" : v.toFixed(2), dep = (v, g) => (v == null || !isFinite(v)) ? null : Math.max(v - g, 0);
const UNR = n => (D.cases[CASE].unreliable || {})[n];                     // a marsh gauge whose observed values are marked as not reliable at this time: {hours: 0/1 for the observed hours, from, to, what}
const hh = (issue, h) => { const d = new Date(issue.replace(" ", "T") + ":00Z"); d.setUTCHours(d.getUTCHours() + h); return String(d.getUTCDate()).padStart(2, "0") + " " + ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][d.getUTCMonth()] + " " + String(d.getUTCHours()).padStart(2, "0") + " UTC"; };
const X = lon => (lon - LONW) / (LONE - LONW) * W, Y = lat => (LATN - lat) / (LATN - LATS) * H;

function setCase(k) { CASE = k; const c = D.cases[k]; WPOS = new Int32Array(G.rows * G.cols).fill(-1); u32(c.mapping_wet.block).forEach((b, p) => { WPOS[b] = p; }); WDEP = bytes(c.mapping_wet.depth); FDEP = c.floodway ? bytes(c.floodway.depth) : null; WL0 = c.water ? i16(c.water.base_cm) : null; WLD = c.water ? new Int8Array(bytes(c.water.delta_2cm).buffer) : null; WENV = c.water && c.water.envelope_2cm ? new Int8Array(bytes(c.water.envelope_2cm).buffer) : null; }
function waterSeries(b) {                                                  // a water block: level, range of all gauges (one table by lead) and envelope (of the gauges around; kept at the first and the last lead, straight in between, never inside the range)
  const c = D.cases[CASE], p = WLPOS[b], n = c.leads_h.length, o = {level: c.leads_h.map((h, i) => { const v = waterLevel(b, i); return isFinite(v) ? v : null; })};
  if (WENV && c.water.range_lo && !ofFloodway(b)) { const e = k => WENV[4 * p + k] * 0.02; o.lo = []; o.hi = []; o.elo = []; o.ehi = [];
    c.leads_h.forEach((h, i) => { const v = o.level[i], f = n > 1 ? i / (n - 1) : 0, rl = c.water.range_lo[i], rh = c.water.range_hi[i]; o.lo.push(v == null ? null : v + rl); o.hi.push(v == null ? null : v + rh);
      o.elo.push(v == null ? null : v + Math.min(e(0) + f * (e(2) - e(0)), rl)); o.ehi.push(v == null ? null : v + Math.max(e(1) + f * (e(3) - e(1)), rh)); }); }
  return o;
}
function waterLevel(b, i) { const p = WLPOS[b]; if (p < 0 || !WL0 || WL0[p] === -32768) return NaN; return i === 0 ? WL0[p] / 100 : WL0[p] / 100 + WLD[p * 6 + i - 1] * 0.02; }      // level of a water block (m): cm at the forecast time, steps of 2 cm after it
const asWater = b => isFinite(waterLevel(b, 0)) && (KIND[b] === 0 || KIND[b] === 3 || isWater(b));                 // the block is drawn and read as water: no land map in it, or more water than land
function blockSeries(p) {                                                  // a block of the marsh half: the series of its nearest gauges with the weights of the product
  const c = D.cases[CASE], o = {level: [], lo: [], hi: [], elo: [], ehi: [], ground: M.ground[p] / 1000};
  c.leads_h.forEach((h, i) => { const s = {level: 0, lo: 0, hi: 0, elo: 0, ehi: 0}; let w = 0;
    for (let q = 0; q < 4; q++) { const g = M.gauge[4 * p + q], x = M.weight[4 * p + q]; if (x > 0 && c.level[g][i] != null) { w += x; for (const k in s) s[k] += x * c[k][g][i]; } }
    for (const k in s) o[k].push(w > 0 ? s[k] / w : null); });
  return o;
}
function mappingSeries(b) { const c = D.cases[CASE], p = WPOS[b]; return c.leads_h.map((h, i) => p < 0 ? 0 : WDEP[p * c.leads_h.length + i] * STEP); }
function floodwaySeries(b) { const c = D.cases[CASE], p = FPOS[b]; return c.leads_h.map((h, i) => p < 0 || !FDEP ? null : FDEP[p * c.leads_h.length + i] * STEP); }
function blockDepth(b, i) {
  if (KIND[b] === 4) { const p = FPOS[b]; return p < 0 || !FDEP ? NaN : FDEP[p * D.cases[CASE].leads_h.length + i] * STEP; }
  if (KIND[b] === 1) { const c = D.cases[CASE], p = MPOS[b]; let s = 0, w = 0; for (let q = 0; q < 4; q++) { const g = M.gauge[4 * p + q], x = M.weight[4 * p + q], v = c.level[g][i]; if (x > 0 && v != null) { w += x; s += x * v; } } return w > 0 ? Math.max(s / w - M.ground[p] / 1000, 0) : NaN; }
  if (KIND[b] === 2) { const p = WPOS[b]; return p < 0 ? 0 : WDEP[p * D.cases[CASE].leads_h.length + i] * STEP; }
  return NaN;
}
function drawCases() {
  const c = document.getElementById("cases"); c.innerHTML = "";
  for (const k of Object.keys(D.cases)) { const b = document.createElement("button"); b.textContent = LABEL[k] || (D.cases[k].real_time ? ((D.cases[k].water || {}).observed_until_h >= 6 ? "Scheduled forecast of " : "Real time: scheduled forecast of ") + new Date(D.cases[k].issue_utc.replace(" ", "T") + ":00Z").toLocaleDateString("en-GB", {day: "numeric", month: "long", year: "numeric", timeZone: "UTC"}) + " " + D.cases[k].issue_utc.slice(11, 13) + " UTC" + ((D.cases[k].water || {}).observed_until_h >= 6 ? " (with the level observed afterwards at the gauges in the water; the marsh gauges are not real-time)" : (D.cases[k].water || {}).observed_until_h != null ? " (observed up to the forecast time at the gauges in the water; the level afterwards is not yet known)" : " (the level observed afterwards is not yet known)") : k); b.setAttribute("aria-pressed", k === CASE); b.onclick = () => { setCase(k); drawCases(); drawMap(); pickDefault(); }; c.appendChild(b); }
  const l = document.getElementById("leads"); l.innerHTML = "<span class='muted'>Map for:</span>";
  D.cases[CASE].leads_h.forEach(h => { const b = document.createElement("button"); b.textContent = h === 0 ? "now" : "+" + h + " h"; b.setAttribute("aria-pressed", h === LEAD); b.onclick = () => { LEAD = h; drawCases(); drawMap(); }; l.appendChild(b); });
}
function drawMap() {
  const c = D.cases[CASE], li = c.leads_h.indexOf(LEAD), cv = document.getElementById("map"); cv.width = NCOL; cv.height = NROW; document.getElementById("mapbox").style.aspectRatio = W + " / " + H;
  const ctx = cv.getContext("2d"), im = ctx.createImageData(NCOL, NROW), px = im.data;
  for (let r = 0; r < NROW; r++) for (let q = 0; q < NCOL; q++) {
    const b = (R1 - r) * G.cols + (C0 + q), k = KIND[b]; let col = isWater(b) ? cSea : cDry;
    if (asWater(b)) { const i = clsW(waterLevel(b, li)); if (i >= 0) col = PALW[i]; }
    else if (k === 1 || k === 2 || k === 4) { const d = blockDepth(b, li), i = cls(d); if (i >= 0) col = PAL[i]; }
    const o = 4 * (r * NCOL + q); px[o] = col[0]; px[o + 1] = col[1]; px[o + 2] = col[2]; px[o + 3] = 255;
  }
  ctx.putImageData(im, 0, 0);
  document.getElementById("maptitle").textContent = "Most likely depth on land and water level on the water " + (LEAD === 0 ? "at the forecast time" : LEAD + " h ahead") + " (valid " + hh(c.issue_utc, LEAD) + ")";
  drawOverlay();
}
function drawOverlay() {                                                   // gauges and the mark of the point chosen; sizes stay the same on the screen at any zoom
  const c = D.cases[CASE], li = c.leads_h.indexOf(LEAD), s = document.getElementById("over"), u = 1 / Z; s.innerHTML = ""; s.setAttribute("viewBox", `0 0 ${W} ${H}`); s.setAttribute("preserveAspectRatio", "none");
  D.gauges.forEach((g, n) => { if (g.surface == null || c.level[n][li] == null) return; const i = cls(Math.max(c.level[n][li] - g.surface, 0)), on = SEL && SEL.type === "gauge" && SEL.n === n;
    el("circle", {cx: X(g.lon), cy: Y(g.lat), r: (on ? 7.5 : 4.4) * u, fill: i < 0 ? "#ffffff" : DEPTH[i], stroke: on ? "#c0392b" : "#1a1a1a", "stroke-width": (on ? 2.6 : 0.9) * u}, s);
    if (UNR(n)) { const x = X(g.lon), y = Y(g.lat), a = 6.5 * u; el("path", {d: `M${x - a} ${y - a}L${x + a} ${y + a}M${x + a} ${y - a}L${x - a} ${y + a}`, stroke: "#1a1a1a", "stroke-width": 1.5 * u, fill: "none"}, s); } });
  WG.forEach(g => { const v = waterLevel(g.block, li), i = g.other_water ? -1 : clsW(v), a = 4.2 * u; el("rect", {x: X(g.lon) - a, y: Y(g.lat) - a, width: 2 * a, height: 2 * a, fill: i < 0 ? "#ffffff" : LEVEL[i], stroke: "#1a1a1a", "stroke-width": 0.9 * u}, s); });
  if (SEL && SEL.type === "block") { const r = Math.floor(SEL.b / G.cols), q = SEL.b % G.cols, x = X(G.lon0 + q * G.dlon), y = Y(G.lat0 + r * G.dlat), a = Math.max(6 * u, 0.5 * W / NCOL), bh = Math.max(6 * u, 0.5 * H / NROW);
    el("rect", {x: x - a - 2 * u, y: y - bh - 2 * u, width: 2 * a + 4 * u, height: 2 * bh + 4 * u, fill: "none", stroke: "#ffffff", "stroke-width": 1 * u}, s); el("rect", {x: x - a, y: y - bh, width: 2 * a, height: 2 * bh, fill: "none", stroke: "#c0392b", "stroke-width": 2.6 * u}, s); }
}
let Z = 1, TX = 0, TY = 0, drag = null, moved = false; const box = document.getElementById("mapbox"), inner = document.getElementById("mapinner");
function applyView() { const w = box.clientWidth, h = box.clientHeight; TX = Math.min(0, Math.max(w * (1 - Z), TX)); TY = Math.min(0, Math.max(h * (1 - Z), TY)); inner.style.transform = `translate(${TX}px,${TY}px) scale(${Z})`; document.getElementById("map").style.imageRendering = Z > 1.5 ? "pixelated" : "auto"; drawOverlay(); }
function zoomAt(px, py, f) { const z = Math.min(12, Math.max(1, Z * f)); TX = px - (px - TX) * z / Z; TY = py - (py - TY) * z / Z; Z = z; applyView(); }
box.addEventListener("wheel", e => { e.preventDefault(); const r = box.getBoundingClientRect(); zoomAt(e.clientX - r.left, e.clientY - r.top, e.deltaY < 0 ? 1.3 : 1 / 1.3); }, {passive: false});
box.addEventListener("pointerdown", e => { moved = false; if (!e.target.closest(".zoom")) drag = {x: e.clientX, y: e.clientY, tx: TX, ty: TY}; });
window.addEventListener("pointermove", e => { if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (!moved && Math.hypot(dx, dy) < 4) return; moved = true; box.style.cursor = "grabbing"; TX = drag.tx + dx; TY = drag.ty + dy; applyView(); });
window.addEventListener("pointerup", () => { drag = null; box.style.cursor = "crosshair"; }); window.addEventListener("resize", applyView);
document.getElementById("zin").onclick = () => zoomAt(box.clientWidth / 2, box.clientHeight / 2, 1.6); document.getElementById("zout").onclick = () => zoomAt(box.clientWidth / 2, box.clientHeight / 2, 1 / 1.6); document.getElementById("zall").onclick = () => { Z = 1; TX = 0; TY = 0; applyView(); };
function drawBar() { let h = ""; DEPTH.forEach((c, i) => { h += `<span class="t">${DEPTH_B[i]}</span><span class="sw" style="background:${c}"></span>`; }); document.getElementById("bar").innerHTML = h;
  h = ""; LEVEL.forEach((c, i) => { h += `<span class="t">${i ? LEVEL_B[i] : ""}</span><span class="sw" style="background:${c}"></span>`; }); document.getElementById("bar2").innerHTML = h; }
function select(s) { SEL = s; drawOverlay(); drawChart(); }
function pickDefault() { const c = D.cases[CASE]; let best = 0, bv = -9;
  if (c.real_time && c.water && c.water.observed_until_h != null) { let bw = -1, bn = 0; WG.forEach((g, n) => { if (g.other_water || ofFloodway(g.block)) return; const m = c.water.observed[n].filter(v => v != null).length; if (m > bn || (m === bn && bw >= 0 && g.name === "Lake Maurepas at Pass Manchac")) { bn = m; bw = n; } }); if (bw >= 0) return select({type: "block", b: WG[bw].block}); }
  D.gauges.forEach((g, n) => { const o = c.observed[n][c.observed[n].length - 1]; if (g.surface != null && o != null && !UNR(n) && c.level[n][0] != null && o - g.surface > bv) { bv = o - g.surface; best = n; } }); select({type: "gauge", n: best}); }
box.addEventListener("click", e => {
  if (e.target.closest(".zoom")) return; if (moved) { moved = false; return; }
  const r = document.getElementById("over").getBoundingClientRect(), fx = (e.clientX - r.left) / r.width, fy = (e.clientY - r.top) / r.height, c = D.cases[CASE]; let best = -1, bd = 8;
  D.gauges.forEach((g, n) => { if (g.surface == null || c.level[n][0] == null) return; const d = Math.hypot((X(g.lon) / W - fx) * r.width, (Y(g.lat) / H - fy) * r.height); if (d < bd) { bd = d; best = n; } });
  let bw = -1; WG.forEach((g, n) => { const d = Math.hypot((X(g.lon) / W - fx) * r.width, (Y(g.lat) / H - fy) * r.height); if (d < bd) { bd = d; bw = n; } });
  if (bw >= 0) return select({type: "block", b: WG[bw].block});
  if (best >= 0) return select({type: "gauge", n: best});
  const q = C0 + Math.min(NCOL - 1, Math.floor(fx * NCOL)), row = R1 - Math.min(NROW - 1, Math.floor(fy * NROW)); select({type: "block", b: row * G.cols + q});
});

function drawChart() {
  const c = D.cases[CASE], g = document.getElementById("chart"), read = document.getElementById("read"), note = document.getElementById("note"); g.innerHTML = ""; read.innerHTML = ""; note.textContent = ""; if (!SEL) return;
  let s = null, obs = null, mode = "level", title = "", gl = "", unr = null, fw = false;
  if (SEL.type === "gauge") { const n = SEL.n, a = D.gauges[n]; s = {level: c.level[n], lo: c.lo[n], hi: c.hi[n], elo: c.elo[n], ehi: c.ehi[n], ground: a.surface}; obs = c.observed[n].some(v => v != null) ? c.observed[n] : null; title = "Gauge " + a.id + " (" + a.lat.toFixed(3) + "°N, " + (-a.lon).toFixed(3) + "°W)"; gl = "marsh surface at the gauge (surveyed), " + f2(a.surface) + " m"; unr = UNR(n) || null;
    if (unr) note.textContent = "The observed values of this gauge are marked as not reliable from " + unr.from + " to " + unr.to + ": " + unr.what + " The level and the ranges drawn here are not made from them: the level comes from the real-time gauges, the ranges from nine earlier storms."; }
  else { const b = SEL.b, k = KIND[b], la = G.lat0 + Math.floor(b / G.cols) * G.dlat, lo = G.lon0 + (b % G.cols) * G.dlon; title = "Point " + la.toFixed(3) + "°N, " + (-lo).toFixed(3) + "°W (400 m block)";
    if (asWater(b)) { mode = "water"; s = waterSeries(b); const n = WG.findIndex(g_ => g_.block === b && !g_.other_water), ow = WG.find(g_ => g_.block === b && g_.other_water), oc = ofOcean(b); fw = !!ofFloodway(b); title += fw ? ": water of the Atchafalaya floodway" : oc ? ": bay or sea (ocean model)" : ": river, lake or channel (land model)";
      if (n >= 0) { obs = c.water.observed[n].some(v => v != null) ? c.water.observed[n] : null; title = WG[n].name + " (gauge " + WG[n].id + ", " + WG[n].lat.toFixed(3) + "°N, " + (-WG[n].lon).toFixed(3) + "°W)"; }
      if (fw) note.textContent = "Water of the Atchafalaya floodway south of 30.0°N. Level: the forecasts of the water-level model at the 8 gauges of the floodway with a NAVD88 datum, mean of the gauges with the weight 1 / distance². The mapping model is not used here: the numerical model behind it has no inflow on the Atchafalaya, so it carries no river stage in the floodway. With a gauge left out in turn, the level at Chicot Pass and at Buffalo Cove was met within 0.15 m 6 h ahead (every hour of 2024 and 2025). No range here." + (n >= 0 ? " This gauge is one of the 8, so the level here is close to its own forecast." : "") + (ow ? " The gauge " + ow.name + " (" + ow.id + ", white square) stands in this block but outside the floodway, across a levee or a flood gate from this water; its record is not drawn against this level." : "");
      else note.textContent = (oc ? "Water of the ocean model (ROMS side: bay or sea)." : "Water of the land model (WRF-Hydro side: river, lake or channel). The map gives the water level here, not a depth above the ground, because the cell holds water all the time.") + " Level: mapping model after Bao et al. (2025), tied to the gauges (the fixed difference between the observed level and the mapping model at each gauge standing in the water, from other replayed times, carried over the water and added)." + (s.lo ? " Range of all gauges: 8 times in 10 the observed level was this far from the level at a gauge whose difference was taken from the other gauges, at the other replayed times. Envelope: the largest excess and shortfall the gauges around this point have had at those times, never narrower than the range. Both come from " + c.water.range_n + " replayed times, not from nine storms, and no gauge checks them far from the gauges." : " No range.") + (oc ? "" : " In the Mississippi at high river the level stays too low between Baton Rouge and Belle Chasse (Carrollton 0.5 m on 20 June 2024).") + (n >= 0 && WG[n].control ? " This gauge is one of the control points of the mapping model." : ""); }
    else if (k === 1) { s = blockSeries(MPOS[b]); gl = "ground of the map here (lowest of the block), " + f2(s.ground) + " m"; note.textContent = "Level and range: those of the nearest marsh gauges, weighted as in the product."; }
    else if (k === 2) { mode = "depth"; s = {level: mappingSeries(b)}; note.textContent = "Outside the marsh half the depth comes from the mapping model after Bao et al. (2025). No range here: there are no observations to take one from."; }
    else if (k === 4) { mode = "depth"; fw = true; s = {level: floodwaySeries(b)}; title += ": Atchafalaya floodway"; note.textContent = "Atchafalaya floodway south of 30.0°N. Depth: the water level of the gauges of the floodway (forecasts of the water-level model at 8 gauges, mean with the weight 1 / distance²) minus the ground of the grid; largest of the block. The mapping model is not used here: the numerical model behind it has no inflow on the Atchafalaya. The level was checked by leaving a gauge out (Chicot Pass and Buffalo Cove within 0.15 m); the depth itself is not checked: there are no observations of depth in the floodway, and it rests on the ground of the grid. No range here."; }
    else { document.getElementById("charttitle").textContent = title; read.textContent = k === 3 ? "No map inside the leveed areas." : (isWater(b) ? "Water without a level: outside the area of the mapping model, or sea beyond the 200 m isobath." : "No flood map at this point."); setLegend("none"); return; } }
  document.getElementById("charttitle").textContent = title; setLegend(mode, obs != null && obs.some((v, i) => v != null && !(unr && unr.hours[i])), gl, mode === "water" && !!s.lo, !!unr && obs.some((v, i) => v != null && unr.hours[i]), fw);
  const L = 52, R = 14, T = 14, B = 44, PW = 560 - L - R, PH = 350 - T - B, h0 = obs ? c.observed_hours[0] : 0, h1 = c.leads_h[c.leads_h.length - 1];
  let all = s.level.filter(v => v != null); if (mode === "level" || (mode === "water" && s.lo)) all = all.concat(s.lo, s.hi, s.elo, s.ehi).filter(v => v != null); if (obs) all = all.concat(obs.filter(v => v != null)); if (mode === "depth") all.push(0, 0.5);
  const high = mode === "level" && s.ground != null && all.length > 0 && s.ground > Math.max(...all) + 1;          // ground far above any water here (a levee crest of the grid): kept out of the frame
  if (mode === "level" && s.ground != null && !high) all.push(s.ground);
  if (high) note.textContent = (note.textContent ? note.textContent + " " : "") + "High ground of the grid at this point (" + f2(s.ground) + " m, for example a levee crest): it stays dry. The level drawn is that of the marsh gauges around, not of a river or channel beside it.";
  let y0 = Math.min(...all), y1 = Math.max(...all); const pad = Math.max(0.08, 0.07 * (y1 - y0)); y1 += pad; y0 = mode === "depth" ? 0 : y0 - pad;
  const PX = h => L + (h - h0) / (h1 - h0) * PW, PY = v => T + (y1 - v) / (y1 - y0) * PH, step = [0.1, 0.2, 0.25, 0.5, 1, 2, 5].find(q => (y1 - y0) / q <= 7) || 10;
  for (let v = Math.ceil(y0 / step - 1e-9) * step; v <= y1 + 1e-9; v += step) { el("line", {x1: L, x2: L + PW, y1: PY(v), y2: PY(v), stroke: "#e8e7e2", "stroke-width": 1}, g); el("text", {x: L - 7, y: PY(v) + 4.5, "text-anchor": "end", "font-size": 13, fill: "#1a1a1a"}, g).textContent = v.toFixed(step === 0.25 ? 2 : 1); }
  for (let h = Math.ceil(h0 / 3) * 3; h <= h1; h += (h1 - h0 > 8 ? 3 : 1)) { el("line", {x1: PX(h), x2: PX(h), y1: T + PH, y2: T + PH + 5, stroke: "#1a1a1a"}, g); el("text", {x: PX(h), y: T + PH + 19, "text-anchor": "middle", "font-size": 13, fill: "#1a1a1a"}, g).textContent = (h > 0 ? "+" : "") + h; }
  el("text", {x: L + PW / 2, y: 346, "text-anchor": "middle", "font-size": 13.5, fill: "#1a1a1a"}, g).textContent = "Hours from the forecast time (" + hh(c.issue_utc, 0) + ")";
  el("text", {x: 14, y: T + PH / 2, "text-anchor": "middle", "font-size": 13.5, fill: "#1a1a1a", transform: `rotate(-90 14 ${T + PH / 2})`}, g).textContent = mode === "depth" ? "Water depth on land (m)" : "Water level (m NAVD88)";
  const path = a => { let d = "", open = false; c.leads_h.forEach((h, i) => { if (a[i] == null) { open = false; return; } d += (open ? "L" : "M") + PX(h) + " " + PY(a[i]); open = true; }); return d; };
  if ((mode === "level" || mode === "water") && s.lo && s.lo.every(v => v != null)) {
    const band = (lo, hi, fill) => { let d = ""; c.leads_h.forEach((h, i) => { d += (i ? "L" : "M") + PX(h) + " " + PY(hi[i]); }); for (let i = c.leads_h.length - 1; i >= 0; i--) d += "L" + PX(c.leads_h[i]) + " " + PY(lo[i]); el("path", {d: d + "Z", fill: fill, stroke: "none"}, g); };
    band(s.elo, s.ehi, "#dbe9f8"); band(s.lo, s.hi, "#9cc3ea");
  }
  if (mode === "level" && s.ground != null && !high) el("line", {x1: L, x2: L + PW, y1: PY(s.ground), y2: PY(s.ground), stroke: "#8a6d3b", "stroke-width": 1.5, "stroke-dasharray": "6 4"}, g);
  if (high) el("text", {x: L + PW - 6, y: T + 14, "text-anchor": "end", "font-size": 12.5, fill: "#8a6d3b"}, g).textContent = "ground " + f2(s.ground) + " m, above this frame: dry";
  if (obs) { el("line", {x1: PX(0), x2: PX(0), y1: T, y2: T + PH, stroke: "#7a7a75", "stroke-width": 1, "stroke-dasharray": "2 3"}, g); el("text", {x: PX(0) - 5, y: T + 12, "text-anchor": "end", "font-size": 12.5, fill: "#5c5c58"}, g).textContent = "observed before"; el("text", {x: PX(0) + 5, y: T + 12, "font-size": 12.5, fill: "#5c5c58"}, g).textContent = "forecast"; }
  el("path", {d: path(s.level), fill: "none", stroke: "#1a56a6", "stroke-width": 2.5, "stroke-linejoin": "round"}, g);
  c.leads_h.forEach((h, i) => { if (s.level[i] != null) el("circle", {cx: PX(h), cy: PY(s.level[i]), r: 3.4, fill: "#1a56a6", stroke: "#fff", "stroke-width": 1.2}, g); });
  if (obs) c.observed_hours.forEach((h, i) => { if (obs[i] == null) return; const bad = unr && unr.hours[i], x = PX(h), y = PY(obs[i]); el("circle", {cx: x, cy: y, r: 4, fill: "#fff", stroke: bad ? "#8a8a86" : "#1a1a1a", "stroke-width": 1.4}, g);
    if (bad) el("path", {d: `M${x - 5} ${y - 5}L${x + 5} ${y + 5}M${x + 5} ${y - 5}L${x - 5} ${y + 5}`, stroke: "#8a8a86", "stroke-width": 1.4, fill: "none"}, g); });
  el("rect", {x: L, y: T, width: PW, height: PH, fill: "none", stroke: "#1a1a1a", "stroke-width": 1}, g);
  const guide = el("line", {x1: 0, x2: 0, y1: T, y2: T + PH, stroke: "#1a1a1a", "stroke-width": 1, visibility: "hidden"}, g), hit = el("rect", {x: L, y: T, width: PW, height: PH, fill: "transparent"}, g);
  const show = h => {
    const i = c.leads_h.indexOf(h), o = obs ? obs[c.observed_hours.indexOf(h)] : null, bad = unr && unr.hours[c.observed_hours.indexOf(h)] ? " (not reliable)" : ""; let t = `<b>${h === 0 ? "forecast time" : (h > 0 ? "+" : "") + h + " h"} (${hh(c.issue_utc, h)})</b>`;
    if (mode === "depth") t += `<table><tr><td>most likely depth</td><td>${f2(s.level[i])} m</td></tr></table>`;
    else if (mode === "water") t += "<table>" + (i >= 0 ? `<tr><td>water level</td><td>${f2(s.level[i])} m</td></tr>` + (s.lo ? `<tr><td>range of all gauges</td><td>${f2(s.lo[i])} to ${f2(s.hi[i])} m</td></tr><tr><td>envelope</td><td>${f2(s.elo[i])} to ${f2(s.ehi[i])} m</td></tr>` : "") : "") + (obs ? `<tr><td>observed${i >= 0 ? " afterwards" : ""}</td><td>${f2(o)} m</td></tr>` : "") + "</table>";
    else if (i >= 0) { t += `<table><tr><th></th><th>level (m)</th><th>depth (m)</th></tr><tr><td>most likely</td><td>${f2(s.level[i])}</td><td>${f2(dep(s.level[i], s.ground))}</td></tr><tr><td>range of all gauges</td><td>${f2(s.lo[i])} to ${f2(s.hi[i])}</td><td>${f2(dep(s.lo[i], s.ground))} to ${f2(dep(s.hi[i], s.ground))}</td></tr>`
      + `<tr><td>envelope</td><td>${f2(s.elo[i])} to ${f2(s.ehi[i])}</td><td>${f2(dep(s.elo[i], s.ground))} to ${f2(dep(s.ehi[i], s.ground))}</td></tr>` + (obs ? `<tr><td>observed afterwards${bad}</td><td>${f2(o)}</td><td>${f2(dep(o, s.ground))}</td></tr>` : "") + "</table>"; }
    else t += `<table><tr><td>observed${bad}</td><td>${f2(o)} m</td><td>depth ${f2(dep(o, s.ground))} m</td></tr></table>`;
    read.innerHTML = t; guide.setAttribute("x1", PX(h)); guide.setAttribute("x2", PX(h)); guide.setAttribute("visibility", "visible");
  };
  hit.onmousemove = e => { const r = g.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * 560; show(Math.max(h0, Math.min(h1, Math.round(h0 + (px - L) / PW * (h1 - h0))))); };
  show(LEAD);
}
function setLegend(mode, withObs, groundLabel, waterBands, withUnreliable, floodway) {
  document.querySelectorAll(".legend > span").forEach(e => { e.hidden = mode === "none"; }); if (mode === "none") { document.getElementById("chart").innerHTML = ""; return; }
  document.querySelectorAll(".legend .lv").forEach(e => { e.hidden = mode !== "level" && !(waterBands && !e.classList.contains("gr")); }); document.getElementById("lg-env").textContent = waterBands ? "envelope (largest excess and shortfall of the gauges around, at the other replayed times)" : "envelope (largest excess and shortfall seen in nine storms)"; document.querySelector(".legend .ob").hidden = !withObs; document.querySelector(".legend .ou").hidden = !withUnreliable;
  document.getElementById("lg-line").textContent = mode === "level" ? "most likely level" : (mode === "water" ? (floodway ? "water level (gauges of the floodway)" : "water level (mapping model, tied to the gauges)") : (floodway ? "most likely depth (level of the gauges of the floodway minus the ground)" : "most likely depth (mapping model)")); document.getElementById("lg-ground").textContent = groundLabel || "ground";
}
setCase(CASE); drawCases(); drawBar(); drawMap(); pickDefault();
</script>
<script>
// the data are packed (gzip) to keep the file small: unpacked here, then the page is started
(async () => { const b = Uint8Array.from(atob("__DATAZ__"), c => c.charCodeAt(0)); window.__D = await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
  const s = document.createElement("script"); s.textContent = document.getElementById("main").textContent; document.body.appendChild(s); })().catch(e => { document.body.insertAdjacentHTML("beforeend", "<p>The page could not read its data: " + e + "</p>"); });
</script></body></html>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("data", "coast", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--unreliable"); ap.add_argument("--box", type=float, nargs=4, default=list(BOX), help="lon0 lon1 lat0 lat1 of the picture (the whole grid: -94.11 -88.39 28.74 31.15)"); a = ap.parse_args(); text = Path(a.data).read_text(encoding="utf-8"); data = json.loads(text); c = np.load(a.coast); g = data["grid"]
    assert c["water_frac"].shape == (g["rows"], g["cols"]) and abs(float(c["lat"][0]) - g["lat0"]) < 1e-4 and abs(float(c["lon"][0]) - g["lon0"]) < 1e-4, "the water bodies are not on the blocks of the data"
    data.pop("check", None)
    if a.unreliable:                                                          # observed values of a marsh gauge inside a listed period: marked on the page, kept out of the figures below
        ids = [g_["id"] for g_ in data["gauges"]]; day = lambda d_: f"{d_.day} {d_.strftime('%B %Y')}"
        with open(a.unreliable, newline="", encoding="utf-8") as f:
            rows = [(ids.index(r["site"]), datetime.strptime(r["start_utc"], "%Y-%m-%d"), datetime.strptime(r["end_utc"], "%Y-%m-%d") + timedelta(days=1), r["what"]) for r in csv.DictReader(f)]
        for t, c_ in data["cases"].items():
            issue = datetime.strptime(c_["issue_utc"], "%Y-%m-%d %H:%M"); hrs = c_["observed_hours"]; i6 = c_["leads_h"].index(6); h6 = hrs.index(6); un = {}
            for n, t0, t1, what in rows:
                m = [int(t0 <= issue + timedelta(hours=h) < t1) for h in hrs]
                if any(m):
                    un[str(n)] = {"hours": m, "from": day(t0), "to": day(t1 - timedelta(days=1)), "what": what}
            c_["unreliable"] = un; e = {n: c_["observed"][n][h6] - c_["level"][n][i6] for n in range(len(ids)) if c_["observed"][n][h6] is not None and c_["level"][n][i6] is not None}
            rm = lambda v: float(np.sqrt(np.mean(np.square(list(v))))) if len(v) else float("nan"); keep = [v for n, v in e.items() if not (str(n) in un and un[str(n)]["hours"][h6])]
            print(f"{t}: marked as not reliable: " + (", ".join(f"{ids[int(n)]} (observed minus level 6 h ahead " + (f"{e[int(n)]:+.2f} m" if int(n) in e else "n/a") + ")" for n in un) or "none") + f"; marsh gauges 6 h ahead: RMSE {rm(e.values()):.3f} m with all {len(e)}, {rm(keep):.3f} m without the marked ({len(keep)})")
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}; water = base64.b64encode(np.packbits((c["water_frac"] >= 0.5).ravel()).tobytes()).decode(); page = PAGE
    for k, v in (("__DATAZ__", base64.b64encode(gzip.compress(json.dumps(data, separators=(",", ":")).encode(), 9, mtime=0)).decode()), ("__WATER__", json.dumps(water)), ("__LABEL__", json.dumps(LABEL)), ("__BOX__", json.dumps(list(a.box))), ("__AREA_NOTE__", "No map inside the leveed areas." if len(base64.b64decode(data.get("leveed_blocks", ""))) else "The map covers the whole grid of the numerical model, the sea up to the 200 m isobath. The leveed areas are drawn like the land around them: the water there comes from rainfall and pumps, which the gauges do not see, and the depth is not checked against observations; nor is the land far from the marsh gauges."), ("__DEPTH__", json.dumps(DEPTH)), ("__DEPTH_B__", json.dumps(DEPTH_B)), ("__LEVEL__", json.dumps(LEVEL)), ("__LEVEL_B__", json.dumps(LEVEL_B)), ("__DRY__", DRY), ("__SEA__", WATER), ("__NCASES__", (lambda r_, n_: (f"the scheduled run of {r_[0]} UTC of the trial product and " if len(r_) == 1 else f"{len(r_)} scheduled runs of the trial product and " if r_ else "") + f"{words.get(n_, str(n_))} replayed forecast times")([c_["issue_utc"] for c_ in data["cases"].values() if c_.get("real_time")], sum(1 for c_ in data["cases"].values() if not c_.get("real_time"))))):
        assert page.count(k) == 1, k; page = page.replace(k, v)
    Path(a.out).write_text(page, encoding="utf-8", newline="\n"); print("->", a.out, f"{len(page) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
