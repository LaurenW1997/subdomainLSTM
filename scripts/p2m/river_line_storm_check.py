"""River level between gauges, checked in a storm on a dense county network (Galveston100m; observations only, no numerical
model, no mapping model, no forecast).

The river lines between the gauges (river_line_reaches.py on the table of river_line_county_gauges.py) and the fine terrain
along them (river_line_terrain.py) are made into ordinary water lines as river_line_profile.py does: the line that never rises
downstream fitted to the terrain, tied to the ordinary levels of the two gauges at its ends. The ordinary level of a gauge is
here the median of its record in the calm days before the storm (--calm), the only record at hand.
Check: every gauge that is the lower end of one reach and the upper end of the next is hidden. Its level through the storm is
worked out from the gauge above and the gauge below without it,
    ordinary level of the place + (1 - w) * (gauge upstream - its ordinary level) + w * (gauge downstream - its ordinary level),
w = share of the river distance from the upstream gauge, and compared with its own record (full hours of --storm):
  river line          ordinary level of the place read from the line made without the gauge (what the flood map would show)
  own ordinary level  the gauge's own ordinary level plus the rise carried from the neighbours (the error of the rise alone;
                      needs no datum)
  straight line       between the levels of the two neighbours by river distance (no terrain)
A gauge counts as on its line when it lies within --off-line-m of it; a gauge over --doubt m from the terrain line does not
tie the line (datum in doubt, or the gauge is not on that stream).
Input : --dir (gauges_with_network.csv, reaches.csv, points_terrain.csv), --stage CSV (datetime_UTC, one column per site, feet)
Output: <dir>/river_line.csv, <dir>/ordinary_level_of_the_gauges.csv; <out>_hidden_gauges.csv, <out>_gauges_against_the_terrain_line.csv,
        <out>_series.npz (hidden gauges: observed and the three estimates), <out>.png
Usage : python scripts/p2m/river_line_storm_check.py --dir DIR --stage FILE --calm 2021-09-03 2021-09-11 --storm 2021-09-12 2021-09-19
            --storm-name "Hurricane Nicholas (2021)" --out deliverables/35_floodmap/river_line_between_county_gauges_nicholas
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--stage", required=True); ap.add_argument("--prefix", default="H"); ap.add_argument("--unit-m", type=float, default=0.3048); ap.add_argument("--use", nargs="*", default=[], help="COLUMN=OTHER: take OTHER for the gauge of COLUMN (a corrected record)")
ap.add_argument("--leave-out", nargs="*", default=[], help="site ids not used (stuck sensors)"); ap.add_argument("--calm", nargs=2, required=True); ap.add_argument("--storm", nargs=2, required=True); ap.add_argument("--storm-name", required=True); ap.add_argument("--radius", type=int, default=150)
ap.add_argument("--quantile", type=float, default=0.2); ap.add_argument("--doubt", type=float, default=4.0); ap.add_argument("--floor", type=float, default=-1.0); ap.add_argument("--off-line-m", type=float, default=300.0); ap.add_argument("--min-rise", type=float, default=0.3, help="hidden gauges that rose less than this in the storm are listed, not scored")
ap.add_argument("--examples", nargs="+", default=[]); ap.add_argument("--out", required=True); a = ap.parse_args(); D = Path(a.dir)
for f in (D / "river_line.csv", D / "ordinary_level_of_the_gauges.csv", Path(a.out + "_hidden_gauges.csv"), Path(a.out + ".png")):
    assert not f.exists(), f"{f} exists"
R = pd.read_csv(D / "reaches.csv", dtype={"up": str, "down": str}); P = pd.read_csv(D / "points_terrain.csv"); G = pd.read_csv(D / "gauges_with_network.csv", dtype={"station_id": str}).set_index("station_id"); PT = {k: v.reset_index(drop=True) for k, v in P.groupby("reach", sort=False)}
S = pd.read_csv(a.stage); t = pd.to_datetime(S.datetime_UTC); S = S.drop(columns=[c for c in S.columns if c.startswith("datetime")]).astype(float) * a.unit_m; S.index = t
for u in a.use:
    c, o = u.split("="); S[c] = S[o]
S = S[[c for c in S.columns if f"{a.prefix}{c}" in G.index and c not in set(a.leave_out)]]; S.columns = [f"{a.prefix}{c}" for c in S.columns]; H = S[S.index.minute == 0]
calm = H.loc[a.calm[0]:a.calm[1]]; storm = H.loc[a.storm[0]:a.storm[1]]; ORD = calm.median().where(calm.notna().sum() >= 48).dropna().to_dict(); ok_storm = set(storm.columns[storm.notna().mean() >= 0.9])
pd.DataFrame({"station_id": list(ORD), "ordinary_m": list(ORD.values()), "calm_low_m": [calm[s].quantile(0.05) for s in ORD], "calm_high_m": [calm[s].quantile(0.95) for s in ORD], "storm_peak_m": [storm[s].max() for s in ORD]}).round(3).to_csv(D / "ordinary_level_of_the_gauges.csv", index=False)
R = R[(R.up_off_the_line_m <= a.off_line_m) & (R.down_off_the_line_m <= a.off_line_m) & R.up.isin(ORD) & R.down.isin(ORD)].reset_index(drop=True)
print(f"{len(S.columns)} gauges with a record, {len(ORD)} with an ordinary level of the calm days {a.calm[0]} to {a.calm[1]} (spread of those days, 5% to 95%: median {np.median([calm[s].quantile(0.95) - calm[s].quantile(0.05) for s in ORD]):.2f} m); "
      f"{len(R)} reaches with both gauges within {a.off_line_m:g} m of the line, {R.km.sum():.0f} km")


def clean(z, km, q):
    """Terrain along the line as a water line: gaps filled, then the line that never rises downstream (quantile q of each
    stretch that has to be levelled). As in river_line_profile.py."""
    z = np.asarray(z, float); ok = np.isfinite(z)
    if ok.sum() < 2:
        return np.full(len(z), np.nan)
    z = np.maximum(np.interp(km, km[ok], z[ok]), a.floor); val, lo, hi = [], [], []
    for i, v in enumerate(z):
        val.append(v); lo.append(i); hi.append(i)
        while len(val) > 1 and val[-2] < val[-1]:
            hi[-2] = hi[-1]; lo.pop(); hi.pop(); val.pop(); val[-1] = float(np.quantile(z[lo[-1]:hi[-1] + 1], q))
    out = np.empty(len(z))
    for v, i0, i1 in zip(val, lo, hi):
        out[i0:i1 + 1] = v
    return out


def line(km, z, a0, a1):
    w = (km - km[0]) / max(km[-1] - km[0], 1e-6); a0, a1 = (a1 if not np.isfinite(a0) else a0), (a0 if not np.isfinite(a1) else a1); a0, a1 = np.nan_to_num(a0), np.nan_to_num(a1); return z + (1 - w) * a0 + w * a1, w


col = f"low_{a.radius}m_m"; A = {}
for _, r in R.iterrows():
    p = PT[r.reach]; z = clean(p[col].to_numpy(), p.km.to_numpy(), a.quantile)
    if np.isfinite(z).all():
        A.setdefault(r.up, []).append(ORD[r.up] - z[0]); A.setdefault(r.down, []).append(ORD[r.down] - z[-1])
A = {s: float(np.median(v)) for s, v in A.items()}; used = {s for s, v in A.items() if abs(v) <= a.doubt}
T = pd.DataFrame({"station_id": list(A), "ordinary_level_minus_the_terrain_line_m": list(A.values())}); T["name"] = T.station_id.map(G.name); T["ordinary_m"] = T.station_id.map(ORD); T["ties_the_line"] = T.station_id.isin(used); T.round(3).to_csv(a.out + "_gauges_against_the_terrain_line.csv", index=False)
d = T.ordinary_level_minus_the_terrain_line_m; print(f"{len(T)} gauges on a reach, ordinary level minus the terrain line at the gauge: median {d.median():+.2f} m, middle half {d.quantile(0.25):+.2f} to {d.quantile(0.75):+.2f} m, within 1 m {100 * (d.abs() <= 1).mean():.0f}%; over {a.doubt:g} m and not tying the line: {int((~T.ties_the_line).sum())}")
print(T[~T.ties_the_line][["station_id", "name", "ordinary_m", "ordinary_level_minus_the_terrain_line_m"]].round(2).to_string(index=False))

# the river line of every reach, and its level at the peak of the storm
out = []
for _, r in R.iterrows():
    p = PT[r.reach]; km = p.km.to_numpy(); z = clean(p[col].to_numpy(), km, a.quantile)
    if not np.isfinite(z).all():
        continue
    o, w = line(km, z, ORD[r.up] - z[0] if r.up in used else np.nan, ORD[r.down] - z[-1] if r.down in used else np.nan); ru, rd = storm[r.up] - ORD[r.up], storm[r.down] - ORD[r.down]; both = ru.notna() & rd.notna()
    pk = np.nanmax((1 - w)[None, :] * ru[both].to_numpy()[:, None] + w[None, :] * rd[both].to_numpy()[:, None], axis=0) if both.sum() > 24 else np.full(len(w), np.nan)
    out.append(pd.DataFrame({"reach": r.reach, "km": km, "lat": p.lat, "lon": p.lon, "w": w, "ordinary_m": o, "terrain_m": z, "peak_above_ordinary_m": pk}))
L = pd.concat(out); L.round({"km": 3, "lat": 6, "lon": 6, "w": 4, "ordinary_m": 3, "terrain_m": 3, "peak_above_ordinary_m": 3}).to_csv(D / "river_line.csv", index=False); print(f"{L.reach.nunique()} reaches with a line, {len(L)} points")

# hidden gauges
rows, series = [], {}
for m in sorted(set(R.down) & set(R.up)):
    for _, lo in R[R.up == m].iterrows():
        for _, up in R[R.down == m].iterrows():
            p1, p2 = PT[up.reach], PT[lo.reach]; km = np.concatenate([p1.km.to_numpy(), up.km + p2.km.to_numpy()[1:]]); z = clean(np.concatenate([p1[col].to_numpy(), p2[col].to_numpy()[1:]]), km, a.quantile)
            if not np.isfinite(z).all() or not {up.up, m, lo.down} <= ok_storm:
                continue
            o, w = line(km, z, ORD[up.up] - z[0] if up.up in used else np.nan, ORD[lo.down] - z[-1] if lo.down in used else np.nan); k = len(p1) - 1; ru, rd = storm[up.up] - ORD[up.up], storm[lo.down] - ORD[lo.down]; rise = (1 - w[k]) * ru + w[k] * rd
            est = {"river line": o[k] + rise, "own ordinary level": ORD[m] + rise, "straight line": (1 - w[k]) * storm[up.up] + w[k] * storm[lo.down]}; ob = storm[m]; ok = ob.notna() & rise.notna(); same = len({G.gnis_name[s] for s in (up.up, m, lo.down)}) == 1
            r = dict(station_id=m, name=G.name[m], stream=G.gnis_name[m], up=up.up, down=lo.down, up_name=G.name[up.up], down_name=G.name[lo.down], same_stream=same, km_to_the_upstream_gauge=up.km, km_to_the_downstream_gauge=lo.km, ordinary_m=ORD[m], ordinary_from_the_line_m=o[k], ordinary_error_m=o[k] - ORD[m],
                     ties=int(up.up in used) + int(lo.down in used), in_doubt=m not in used, hours=int(ok.sum()), observed_rise_m=float(ob.max() - ORD[m]), time_of_peak=str(ob.idxmax()))
            for n, e in est.items():
                r[f"rmse_m | {n}"] = float(np.sqrt(((e - ob)[ok] ** 2).mean())); r[f"peak_error_m | {n}"] = float(e[ok].max() - ob[ok].max()); r[f"peak_hours_late | {n}"] = float((e[ok].idxmax() - ob[ok].idxmax()) / pd.Timedelta(hours=1))
            rows.append(r); series[f"{up.up}>{m}>{lo.down}"] = np.column_stack([ob.to_numpy()] + [e.to_numpy() for e in est.values()])
Hd = pd.DataFrame(rows); Hd.round(3).to_csv(a.out + "_hidden_gauges.csv", index=False); np.savez_compressed(a.out + "_series.npz", times=np.asarray(storm.index.astype(str)), names=np.array(["observed", "river line", "own ordinary level", "straight line"]), **series)
NAMES = ["river line", "own ordinary level", "straight line"]; pd.set_option("display.width", 250)


def words(q, what):
    s = f"{what}: {len(q)} hidden gauges ({q.station_id.nunique()} sites), observed rise median {q.observed_rise_m.median():.2f} m"
    for n in NAMES:
        e = q[f"rmse_m | {n}"]; pe = q[f"peak_error_m | {n}"]; s += f"\n    {n:20s} RMSE mean / median {e.mean():.2f} / {e.median():.2f} m; peak error mean / median {pe.mean():+.2f} / {pe.median():+.2f} m, size {pe.abs().mean():.2f} / {pe.abs().median():.2f} m; peak late by {q[f'peak_hours_late | {n}'].median():+.1f} h (median)"
    return s


sc = Hd[(Hd.observed_rise_m >= a.min_rise) & ~Hd.in_doubt]; print(f"{len(Hd)} hidden-gauge cases; scored: rise of {a.min_rise:g} m or more and the gauge within {a.doubt:g} m of the terrain line"); print(words(sc, "all scored")); print(words(sc[sc.same_stream], "the three gauges on one named stream")); print(words(sc[~sc.same_stream], "across a confluence"))
for lim in (5, 10):
    q = sc[sc.same_stream & (sc.km_to_the_upstream_gauge + sc.km_to_the_downstream_gauge <= lim)]
    if len(q):
        print(words(q, f"one stream, the two neighbours at most {lim} km apart"))
e = sc.ordinary_error_m.abs(); print(f"ordinary level of the hidden place read from the line: size of the error mean / median {e.mean():.2f} / {e.median():.2f} m, within 0.5 m {100 * (e <= 0.5).mean():.0f}%, within 1 m {100 * (e <= 1).mean():.0f}%")
print(sc.sort_values("rmse_m | own ordinary level", ascending=False)[["station_id", "name", "up", "down", "same_stream", "observed_rise_m", "rmse_m | river line", "rmse_m | own ordinary level", "peak_error_m | own ordinary level"]].head(12).round(2).to_string(index=False))

# figure: (a) map of the river lines at the peak, (b) rise at the hidden gauges, (c) examples
q1 = sc[sc.same_stream].sort_values("rmse_m | river line").reset_index(drop=True); auto = not [x for x in a.examples if any(k.split(">")[1] == x for k in series)]
ex = list(q1.station_id[[int(round(f * (len(q1) - 1))) for f in (0.25, 0.5, 0.75)]]) if auto else [x for x in a.examples if any(k.split(">")[1] == x for k in series)]; n = len(ex)
fig = plt.figure(figsize=(14.5, 8.2)); gs = fig.add_gridspec(max(n, 2), 3, width_ratios=[1.25, 0.8, 1.05], wspace=0.22, hspace=0.55); x = fig.add_subplot(gs[:, 0]); B = [0, 0.25, 0.5, 1, 2, 3, 5, 12]; cm = ListedColormap(["#d9d2e9", "#b9a6d8", "#9577c4", "#7349ad", "#55308f", "#3a1d6e", "#1f0d45"]); nm = BoundaryNorm(B, cm.N)
kx = np.cos(np.deg2rad(L.lat.mean())); segs, vals = [], []
for _, p in L.groupby("reach", sort=False):
    xy = np.column_stack([p.lon.to_numpy(), p.lat.to_numpy()]); segs += [xy[i:i + 2] for i in range(len(xy) - 1)]; vals += list(0.5 * (p.peak_above_ordinary_m.to_numpy()[:-1] + p.peak_above_ordinary_m.to_numpy()[1:]))
lc = LineCollection(segs, cmap=cm, norm=nm, linewidths=2.0); lc.set_array(np.clip(np.nan_to_num(np.array(vals)), 0, 11.9)); x.add_collection(lc); gg = G.loc[[s for s in G.index if s in ORD]]; on = gg.index.isin(set(R.up) | set(R.down))
x.scatter(gg.lon[on], gg.lat[on], s=13, facecolor="white", edgecolor="#111111", lw=0.7, zorder=3, label=f"gauge at the end of a reach ({int(on.sum())})"); x.scatter(gg.lon[~on], gg.lat[~on], s=9, color="#9a9a9a", zorder=2, label=f"gauge with no reach ({int((~on).sum())})")
x.set_aspect(1 / kx); x.set_xlim(L.lon.min() - 0.03, L.lon.max() + 0.03); x.set_ylim(L.lat.min() - 0.03, L.lat.max() + 0.03); x.legend(fontsize=8.5, frameon=False, loc="upper right"); x.tick_params(labelsize=8.5); x.grid(color="#e3e3df", lw=0.5); x.set_axisbelow(True)
cb = fig.colorbar(lc, ax=x, orientation="horizontal", pad=0.06, fraction=0.04, ticks=B[:-1]); cb.set_label("highest level of the river above its ordinary level, from the two gauges of the reach (m)", fontsize=9); cb.ax.tick_params(labelsize=8.5)
x.set_title(f"(a) rivers between gauges at their highest: {L.reach.nunique()} reaches, {R.km.sum():.0f} km", fontsize=10.5, loc="left")
y = fig.add_subplot(gs[:, 1]); q1, q2 = sc[sc.same_stream], sc[~sc.same_stream]; lim = float(np.ceil(max(sc.observed_rise_m.max(), (sc.observed_rise_m + sc["peak_error_m | own ordinary level"]).max()) + 0.3)); y.plot([0, lim], [0, lim], color="#9a9a9a", lw=0.8)
y.scatter(q2.observed_rise_m, q2.observed_rise_m + q2["peak_error_m | own ordinary level"], s=20, facecolor="white", edgecolor="#d6450c", lw=0.9, label=f"across a confluence ({len(q2)})", zorder=2); y.scatter(q1.observed_rise_m, q1.observed_rise_m + q1["peak_error_m | own ordinary level"], s=24, color="#d6450c", edgecolor="white", lw=0.4, label=f"the three gauges on one stream ({len(q1)})", zorder=3)
y.set_xlim(0, lim); y.set_ylim(0, lim); y.set_aspect("equal"); y.set_xlabel("Observed rise of the hidden gauge above its ordinary level (m)", fontsize=9.5); y.set_ylabel("Rise carried from the gauge above and the gauge below (m)", fontsize=9.5); y.legend(fontsize=8.5, frameon=False, loc="upper left"); y.grid(color="#e3e3df", lw=0.5); y.set_axisbelow(True); y.tick_params(labelsize=8.5)
e1 = q1["peak_error_m | own ordinary level"]; y.set_title(f"(b) highest rise at {len(sc)} hidden gauges\none stream: error {e1.mean():+.2f} m on average, size {e1.abs().mean():.2f} / {e1.abs().median():.2f} m", fontsize=10.5, loc="left")
tt = pd.to_datetime(storm.index)
for i, m in enumerate(ex):
    z = fig.add_subplot(gs[i, 2]); k = [k for k in series if k.split(">")[1] == m][0]; v = series[k]; r = Hd[(Hd.station_id == m) & (Hd.up == k.split(">")[0]) & (Hd.down == k.split(">")[2])].iloc[0]
    z.plot(tt, v[:, 0], color="#111111", lw=1.7, label="observed at the hidden gauge"); z.plot(tt, v[:, 1], color="#d6450c", lw=1.4, label="river line from the gauge above and the gauge below"); z.plot(tt, v[:, 3], color="#9a9a9a", lw=1.0, ls="--", label="straight line between the two gauges")
    z.set_title(f"{G.name[m]}: RMSE {r['rmse_m | river line']:.2f} m (straight line {r['rmse_m | straight line']:.2f} m)", fontsize=9.3, loc="left"); z.set_ylabel("water level (m)", fontsize=8.8); z.tick_params(labelsize=8.3); z.grid(color="#e3e3df", lw=0.5); z.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b")); z.xaxis.set_major_locator(matplotlib.dates.DayLocator(interval=2))
    if i == 0:
        hh, ll = z.get_legend_handles_labels(); fig.legend(hh, ll, fontsize=8.5, frameon=False, loc="lower right", bbox_to_anchor=(0.985, 0.005), ncol=1); z.text(0.0, 1.2, "(c) level at three hidden gauges" + ("\n(one stream; error of the river line at its lower quartile, median, upper quartile)" if auto else ""), transform=z.transAxes, fontsize=10.5)
for z in fig.axes:
    for sp in ("top", "right"):
        z.spines[sp].set_visible(False)
fig.suptitle(f"{a.storm_name}: the river level between gauges from the gauges of the county network and the fine terrain along the river (USGS 3DEP)", fontsize=12, y=0.985); fig.subplots_adjust(left=0.05, right=0.985, top=0.88, bottom=0.13); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")
