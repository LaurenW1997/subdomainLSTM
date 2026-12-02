"""Sample page: the flood map as it is, and a time series with its range behind every marsh gauge (click a gauge).

One self-contained HTML file (no scripts or data from outside). The map is the most likely depth 6 h ahead of a replayed
forecast time in 400 m blocks; the dots are the marsh gauges. A click on a gauge draws its water level for leads 0 to 6 h with
the range of all gauges (0.1 to 0.9 quantile), the envelope of the gauge (largest excess and shortfall in its own record) and,
because these are replays, the level observed afterwards. A sample to look at: not part of the product.
Input : --data JSON of floodmap_click_sample_data.py, --fields NPZ with "<forecast time>_most likely" (marsh_envelope_by_gauge.py), --coast map_v3_map_coarse.npz
Output: --out HTML
Usage : python floodmap_click_sample_page.py --data FILE --fields FILE --coast FILE --out FILE
"""
from __future__ import annotations

import argparse
import base64
import io
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors as mc
import matplotlib.image as mi
import numpy as np

DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0, 20]; DRY, WATER = "#f5f4f0", "#dfe6ee"
BOX = (-94.0, -88.6, 28.9, 30.65)                                         # lon0, lon1, lat0, lat1 of the picture
LABEL = {"20240911T18": "Hurricane: forecast of 11 September 2024 18 UTC (4 h before the landfall of Francine)", "20240828T05": "Ordinary day: forecast of 28 August 2024 05 UTC"}

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Flood map with a time series behind every gauge (sample)</title>
<style>
:root { --ink:#1a1a1a; --muted:#5c5c58; --line:#d9d8d2; --blue:#1a56a6; --inner:#9cc3ea; --outer:#dbe9f8; --ground:#8a6d3b; }
* { box-sizing:border-box; }
body { margin:0; padding:18px 16px 28px; background:#ffffff; color:var(--ink); font-family:"Times New Roman", Times, serif; font-size:16px; line-height:1.4; }
h1 { font-size:21px; font-weight:normal; margin:0 0 4px; } p { margin:4px 0; } .muted { color:var(--muted); font-size:14.5px; }
.cases { display:flex; flex-wrap:wrap; gap:8px; margin:12px 0 10px; }
.cases button { font:inherit; font-size:15px; padding:6px 12px; border:1px solid var(--line); background:#fff; color:var(--ink); border-radius:6px; cursor:pointer; text-align:left; }
.cases button[aria-pressed="true"] { border-color:var(--ink); box-shadow:inset 0 0 0 1px var(--ink); }
.wrap { display:grid; grid-template-columns:minmax(0, 1.25fr) minmax(0, 1fr); gap:18px; align-items:start; }
@media (max-width: 900px) { .wrap { grid-template-columns:1fr; } }
.panel { border:1px solid var(--line); border-radius:8px; padding:10px 12px 12px; }
.panel h2 { font-size:16.5px; font-weight:normal; margin:0 0 6px; }
svg { display:block; width:100%; height:auto; } .gauge { cursor:pointer; }
.bar { display:flex; align-items:center; gap:0; margin-top:8px; font-size:13.5px; flex-wrap:wrap; } .bar span.sw { width:34px; height:12px; display:inline-block; border-top:1px solid #9a9a95; border-bottom:1px solid #9a9a95; } .bar span.t { width:34px; margin-left:-17px; margin-right:-17px; text-align:center; position:relative; top:14px; }
.legend { display:flex; flex-wrap:wrap; gap:6px 16px; font-size:14px; margin:8px 0 2px; } .legend span { display:inline-flex; align-items:center; gap:6px; }
.k { display:inline-block; width:26px; height:12px; } .read { font-size:15px; min-height:66px; margin-top:6px; } .read b { font-weight:normal; text-decoration:underline; text-decoration-color:var(--line); }
table { border-collapse:collapse; font-size:14.5px; margin-top:6px; } td, th { padding:2px 10px 2px 0; text-align:left; font-weight:normal; } th { color:var(--muted); }
</style></head><body>
<h1>Flood map with a time series behind every gauge &ndash; sample</h1>
<p class="muted">The map is the most likely depth, as the trial product draws it. Click a marsh gauge (dot) to see its water level for the next 6 h with its range. Sample made from two replayed forecast times; not part of the product.</p>
<div class="cases" id="cases"></div>
<div class="wrap">
  <div class="panel"><h2 id="maptitle"></h2><svg id="map" role="img" aria-label="Flood map with marsh gauges"></svg>
    <div class="bar" id="bar"></div><p class="muted" style="margin-top:22px">Water depth on land (m), largest of each 400 m block. Dots: marsh gauges, coloured by the most likely depth at the gauge 6 h ahead. No map inside the leveed areas.</p></div>
  <div class="panel"><h2 id="charttitle">Click a gauge</h2><svg id="chart" viewBox="0 0 560 350" role="img" aria-label="Water level at the gauge"></svg>
    <div class="legend">
      <span><i class="k" style="background:none;border-top:2.5px solid var(--blue);height:0"></i>most likely level</span>
      <span><i class="k" style="background:var(--inner)"></i>range of all gauges (8 times in 10)</span>
      <span><i class="k" style="background:var(--outer)"></i>envelope of this gauge (largest seen in nine storms)</span>
      <span><i class="k" style="background:none;border-top:1.5px dashed var(--ground);height:0"></i>marsh surface at the gauge</span>
      <span><svg width="14" height="14" style="width:14px"><circle cx="7" cy="7" r="4" fill="#fff" stroke="#1a1a1a" stroke-width="1.4"/></svg>observed (known afterwards; not in real time)</span>
    </div>
    <div class="read" id="read"></div></div>
</div>
<script>
const DATA = __DATA__, IMG = __IMG__, LABEL = __LABEL__, BOX = __BOX__, DEPTH = __DEPTH__, DEPTH_B = __DEPTH_B__;
const NS = "http://www.w3.org/2000/svg", K = 200, W = (BOX[1] - BOX[0]) * Math.cos(29.7 * Math.PI / 180) * K, H = (BOX[3] - BOX[2]) * K;
let CASE = Object.keys(DATA.cases)[0], SEL = null;
const el = (n, a, p) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
const col = d => { if (!(d >= DEPTH_B[0])) return "#ffffff"; for (let i = DEPTH.length - 1; i >= 0; i--) if (d >= DEPTH_B[i]) return DEPTH[i]; };
const depth = (s, v) => v == null ? null : Math.max(v - s.surface, 0), f2 = v => v == null ? "n/a" : v.toFixed(2);
const hh = (issue, h) => { const d = new Date(issue.replace(" ", "T") + ":00Z"); d.setUTCHours(d.getUTCHours() + h); return String(d.getUTCDate()).padStart(2, "0") + " " + ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][d.getUTCMonth()] + " " + String(d.getUTCHours()).padStart(2, "0") + " UTC"; };

function drawCases() {
  const c = document.getElementById("cases"); c.innerHTML = "";
  for (const k of Object.keys(DATA.cases)) { const b = document.createElement("button"); b.textContent = LABEL[k] || k; b.setAttribute("aria-pressed", k === CASE); b.onclick = () => { CASE = k; SEL = null; drawCases(); drawMap(); pickDefault(); }; c.appendChild(b); }
}
function drawMap() {
  const m = document.getElementById("map"), c = DATA.cases[CASE]; m.innerHTML = ""; m.setAttribute("viewBox", `0 0 ${W} ${H}`);
  document.getElementById("maptitle").textContent = "Most likely depth 6 h ahead (valid " + hh(c.issue_utc, 6) + ")";
  el("image", {href: IMG[CASE], x: 0, y: 0, width: W, height: H, preserveAspectRatio: "none"}, m); el("rect", {x: 0.5, y: 0.5, width: W - 1, height: H - 1, fill: "none", stroke: "#1a1a1a", "stroke-width": 1}, m);
  for (const s of c.sites) {
    const x = (s.lon - BOX[0]) / (BOX[1] - BOX[0]) * W, y = (BOX[3] - s.lat) / (BOX[3] - BOX[2]) * H, g = el("g", {class: "gauge", tabindex: 0, role: "button", "aria-label": "Gauge " + s.id}, m);
    el("circle", {cx: x, cy: y, r: 11, fill: "transparent"}, g); el("circle", {cx: x, cy: y, r: SEL === s.id ? 7.5 : 4.6, fill: col(depth(s, s.level[s.level.length - 1])), stroke: SEL === s.id ? "#c0392b" : "#1a1a1a", "stroke-width": SEL === s.id ? 2.6 : 0.9}, g);
    g.onclick = () => select(s.id); g.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(s.id); } };
  }
}
function drawBar() {
  const b = document.getElementById("bar"); let h = "";
  DEPTH.forEach((c, i) => { h += `<span class="t">${DEPTH_B[i]}</span><span class="sw" style="background:${c}"></span>`; }); b.innerHTML = h;
}
function select(id) { SEL = id; drawMap(); drawChart(); }
function pickDefault() { const c = DATA.cases[CASE]; let best = c.sites[0], bv = -9; for (const s of c.sites) { const o = s.observed[s.observed.length - 1]; const v = o == null ? -9 : o - s.surface; if (v > bv) { bv = v; best = s; } } select(best.id); }

function drawChart() {
  const c = DATA.cases[CASE], s = c.sites.find(x => x.id === SEL), g = document.getElementById("chart"); g.innerHTML = ""; if (!s) return;
  const L = 52, R = 14, T = 14, B = 44, PW = 560 - L - R, PH = 350 - T - B, h0 = c.observed_hours[0], h1 = c.leads_h[c.leads_h.length - 1];
  const all = [s.surface].concat(s.level, s.lo, s.hi, s.elo, s.ehi, s.observed.filter(v => v != null)); let y0 = Math.min(...all), y1 = Math.max(...all); const pad = Math.max(0.08, 0.07 * (y1 - y0)); y0 -= pad; y1 += pad;
  const X = h => L + (h - h0) / (h1 - h0) * PW, Y = v => T + (y1 - v) / (y1 - y0) * PH;
  const step = [0.1, 0.2, 0.25, 0.5, 1].find(q => (y1 - y0) / q <= 7) || 1;
  for (let v = Math.ceil(y0 / step) * step; v <= y1 + 1e-9; v += step) { el("line", {x1: L, x2: L + PW, y1: Y(v), y2: Y(v), stroke: "#e8e7e2", "stroke-width": 1}, g); el("text", {x: L - 7, y: Y(v) + 4.5, "text-anchor": "end", "font-size": 13, fill: "#1a1a1a"}, g).textContent = v.toFixed(step < 0.25 ? 1 : 2).replace(/0$/, step < 0.25 ? "0" : ""); }
  for (let h = Math.ceil(h0 / 3) * 3; h <= h1; h += 3) { el("line", {x1: X(h), x2: X(h), y1: T + PH, y2: T + PH + 5, stroke: "#1a1a1a"}, g); el("text", {x: X(h), y: T + PH + 19, "text-anchor": "middle", "font-size": 13, fill: "#1a1a1a"}, g).textContent = (h > 0 ? "+" : "") + h; }
  el("text", {x: L + PW / 2, y: 346, "text-anchor": "middle", "font-size": 13.5, fill: "#1a1a1a"}, g).textContent = "Hours from the forecast time (" + hh(c.issue_utc, 0) + ")";
  el("text", {x: 14, y: T + PH / 2, "text-anchor": "middle", "font-size": 13.5, fill: "#1a1a1a", transform: `rotate(-90 14 ${T + PH / 2})`}, g).textContent = "Water level (m NAVD88)";
  const band = (lo, hi, fill) => { let d = ""; c.leads_h.forEach((h, i) => { d += (i ? "L" : "M") + X(h) + " " + Y(hi[i]); }); for (let i = c.leads_h.length - 1; i >= 0; i--) d += "L" + X(c.leads_h[i]) + " " + Y(lo[i]); el("path", {d: d + "Z", fill: fill, stroke: "none"}, g); };
  band(s.elo, s.ehi, "#dbe9f8"); band(s.lo, s.hi, "#9cc3ea");
  el("line", {x1: L, x2: L + PW, y1: Y(s.surface), y2: Y(s.surface), stroke: "#8a6d3b", "stroke-width": 1.5, "stroke-dasharray": "6 4"}, g);
  el("line", {x1: X(0), x2: X(0), y1: T, y2: T + PH, stroke: "#7a7a75", "stroke-width": 1, "stroke-dasharray": "2 3"}, g); el("text", {x: X(0) - 5, y: T + 12, "text-anchor": "end", "font-size": 12.5, fill: "#5c5c58"}, g).textContent = "observed before";
  el("text", {x: X(0) + 5, y: T + 12, "font-size": 12.5, fill: "#5c5c58"}, g).textContent = "forecast";
  let d = ""; c.leads_h.forEach((h, i) => { d += (i ? "L" : "M") + X(h) + " " + Y(s.level[i]); }); el("path", {d: d, fill: "none", stroke: "#1a56a6", "stroke-width": 2.5, "stroke-linejoin": "round"}, g);
  c.leads_h.forEach((h, i) => el("circle", {cx: X(h), cy: Y(s.level[i]), r: 3.4, fill: "#1a56a6", stroke: "#fff", "stroke-width": 1.2}, g));
  c.observed_hours.forEach((h, i) => { if (s.observed[i] != null) el("circle", {cx: X(h), cy: Y(s.observed[i]), r: 4, fill: "#fff", stroke: "#1a1a1a", "stroke-width": 1.4}, g); });
  el("rect", {x: L, y: T, width: PW, height: PH, fill: "none", stroke: "#1a1a1a", "stroke-width": 1}, g);
  const guide = el("line", {x1: 0, x2: 0, y1: T, y2: T + PH, stroke: "#1a1a1a", "stroke-width": 1, visibility: "hidden"}, g), hit = el("rect", {x: L, y: T, width: PW, height: PH, fill: "transparent"}, g);
  const show = h => {
    const i = c.leads_h.indexOf(h), o = s.observed[c.observed_hours.indexOf(h)]; let t = `<b>${(h > 0 ? "+" : "") + h} h (${hh(c.issue_utc, h)})</b>`;
    if (i >= 0) t += `<table><tr><th></th><th>level (m)</th><th>depth on the marsh (m)</th></tr><tr><td>most likely</td><td>${f2(s.level[i])}</td><td>${f2(depth(s, s.level[i]))}</td></tr><tr><td>range of all gauges</td><td>${f2(s.lo[i])} to ${f2(s.hi[i])}</td><td>${f2(depth(s, s.lo[i]))} to ${f2(depth(s, s.hi[i]))}</td></tr>`
      + `<tr><td>envelope of this gauge</td><td>${f2(s.elo[i])} to ${f2(s.ehi[i])}</td><td>${f2(depth(s, s.elo[i]))} to ${f2(depth(s, s.ehi[i]))}</td></tr><tr><td>observed afterwards</td><td>${f2(o)}</td><td>${f2(depth(s, o))}</td></tr></table>`;
    else t += `<table><tr><td>observed</td><td>${f2(o)} m</td><td>depth on the marsh ${f2(depth(s, o))} m</td></tr></table>`;
    document.getElementById("read").innerHTML = t; guide.setAttribute("x1", X(h)); guide.setAttribute("x2", X(h)); guide.setAttribute("visibility", "visible");
  };
  hit.onmousemove = e => { const r = g.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * 560; show(Math.max(h0, Math.min(h1, Math.round(h0 + (px - L) / PW * (h1 - h0))))); };
  document.getElementById("charttitle").textContent = "Gauge " + s.id + " (" + s.lat.toFixed(3) + "°N, " + (-s.lon).toFixed(3) + "°W), marsh surface " + f2(s.surface) + " m"; show(h1);
}
drawCases(); drawBar(); drawMap(); pickDefault();
</script></body></html>
"""


def picture(depth, water, lat, lon):
    """PNG (data URI) of the depth in the box: water bodies, dry land, depth classes."""
    j = (lat >= BOX[2]) & (lat <= BOX[3]); i = (lon >= BOX[0]) & (lon <= BOX[1]); d = depth[np.ix_(j, i)]; w = water[np.ix_(j, i)]; rgb = np.empty(d.shape + (3,)); rgb[:] = mc.to_rgb(DRY); rgb[w] = mc.to_rgb(WATER)
    for c, lo in zip(DEPTH, DEPTH_B[:-1]):
        rgb[np.nan_to_num(d) >= lo] = mc.to_rgb(c)
    b = io.BytesIO(); mi.imsave(b, rgb[::-1], format="png"); return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode(), (float(lon[i][0]), float(lon[i][-1]), float(lat[j][0]), float(lat[j][-1]))


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("data", "fields", "coast", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); data = json.loads(Path(a.data).read_text(encoding="utf-8")); z = np.load(a.fields); c = np.load(a.coast); lat, lon = c["lat"], c["lon"]; assert np.abs(z["lat"] - lat).max() < 1e-3 and lat[0] < lat[-1]
    img, box = {}, None
    for t in data["cases"]:
        img[t], box = picture(z[f"{t}_most likely"], c["water_frac"] >= 0.5, lat, lon)
    half = (0.5 * float(lon[1] - lon[0]), 0.5 * float(lat[1] - lat[0])); box = [box[0] - half[0], box[1] + half[0], box[2] - half[1], box[3] + half[1]]            # outer edges of the blocks
    page = PAGE
    for k, v in (("__DATA__", json.dumps(data, separators=(",", ":"))), ("__IMG__", json.dumps(img)), ("__LABEL__", json.dumps(LABEL)), ("__BOX__", json.dumps(box)), ("__DEPTH__", json.dumps(DEPTH)), ("__DEPTH_B__", json.dumps(DEPTH_B[:-1]))):
        assert page.count(k) == 1, k; page = page.replace(k, v)
    Path(a.out).write_text(page, encoding="utf-8", newline="\n"); print("->", a.out, f"{len(page) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
