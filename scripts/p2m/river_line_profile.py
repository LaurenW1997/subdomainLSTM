"""The ordinary water line of the rivers between gauges, and its check at hidden gauges (second step of the river level
between gauges for the flood map; Galveston100m and Texas100m).

For every reach of river_line_reaches.py (a gauge and the next gauge down the river) the fine terrain along the line
(river_line_terrain.py, lowest point within --radius m) is made into a water line: gaps filled, then the line that never
rises downstream fitted to it, each stretch that has to be levelled set at its --quantile (the river line of NHDPlus often
runs beside the channel, so the terrain near it is the bank at many points and the water at the others; a low quantile
keeps to the water, and a pit beside the river, which is a few points only, does not pull it down; --envelope-km > 0
first takes the lowest value within that distance up and down the line, not used; terrain below --floor m NAVD88 is
taken as a pit and raised to it). The line is tied to
the ordinary level of the two gauges (median of their hourly record of 2023-2026, NAVD88): what the gauge lies above or
below the terrain line at its end is carried along the reach by distance. A gauge that lies more than --doubt m from the
terrain line (a datum in doubt, or a gauge at a dam) is not used for that: the line takes the amount of the other end, or
none. The level of the river at a point of the reach at any hour is then
    ordinary level of the point + (1 - w) * (gauge upstream - its ordinary level) + w * (gauge downstream - its ordinary level),
w = share of the river distance from the upstream gauge (the rise of a gauge above its own ordinary level needs no datum).
Check: every gauge that is the lower end of one reach and the upper end of the next is hidden; the line is made from the
gauge above to the gauge below without it, and the ordinary level read at its place is compared with its own.
Input : <dir>/reaches.csv, points_terrain.csv, ordinary_level_of_the_gauges_gauge_datum.csv; river_gauges_with_network.csv
Output: <dir>/river_line.csv   reach, km, lat, lon, w, ordinary_m (NAVD88), terrain_m
        <dir>/reaches_with_levels.csv, <out>_hidden_gauges.csv, <out>_gauges_against_the_terrain_line.csv, <out>.png
Usage : python scripts/p2m/river_line_profile.py --dir data/p2m_three_domains_v1/river_line_v1 --out deliverables/35_floodmap/river_line_between_gauges
"""
import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--gauges", default="data/p2m_three_domains_v1/river_bed_check_v1/river_gauges_with_network.csv"); ap.add_argument("--radius", type=int, default=150, choices=[50, 100, 150, 250, 400])
ap.add_argument("--envelope-km", type=float, default=0.0); ap.add_argument("--quantile", type=float, default=0.2); ap.add_argument("--doubt", type=float, default=4.0); ap.add_argument("--floor", type=float, default=-1.0, help="terrain below this (m NAVD88) is a pit beside the river, not its water"); ap.add_argument("--try-all", action="store_true", help="print the check for several settings, write nothing")
ap.add_argument("--examples", nargs="+", default=["08111850", "08066500", "08068740"]); ap.add_argument("--out", required=True); a = ap.parse_args(); D = Path(a.dir)
R = pd.read_csv(D / "reaches.csv", dtype={"up": str, "down": str}); P = pd.read_csv(D / "points_terrain.csv"); G = pd.read_csv(a.gauges, dtype={"station_id": str}).set_index("station_id")
O = pd.read_csv(D / "ordinary_level_of_the_gauges_gauge_datum.csv", dtype={"station_id": str}).set_index("station_id"); ORD = (O.ordinary_gauge_datum_m + G.to_navd88_add_m.reindex(O.index)).to_dict(); PT = {k: v.reset_index(drop=True) for k, v in P.groupby("reach", sort=False)}


def clean(z, km, env_km, q):
    """Terrain along the line as a water line: gaps filled, lowest value within env_km up and down the line, then the line
    that never rises downstream (quantile q of each stretch that has to be levelled)."""
    z = np.asarray(z, float); ok = np.isfinite(z)
    if ok.sum() < 2:
        return np.full(len(z), np.nan)
    z = np.maximum(np.interp(km, km[ok], z[ok]), a.floor); h = int(round(env_km / max(np.median(np.diff(km)), 1e-3))); zz = np.pad(z, h, mode="edge"); z = np.array([zz[i:i + 2 * h + 1].min() for i in range(len(z))])
    val, lo, hi = [], [], []
    for i, v in enumerate(z):
        val.append(v); lo.append(i); hi.append(i)
        while len(val) > 1 and val[-2] < val[-1]:
            hi[-2] = hi[-1]; lo.pop(); hi.pop(); val.pop(); val[-1] = float(np.quantile(z[lo[-1]:hi[-1] + 1], q))
    out = np.empty(len(z))
    for v, i0, i1 in zip(val, lo, hi):
        out[i0:i1 + 1] = v
    return out


def line(km, z, a0, a1):
    """Ordinary level along a line: the terrain line plus what the gauges at its ends lie above it (a0 upstream, a1
    downstream; NaN = that gauge is not used), carried by distance."""
    w = (km - km[0]) / max(km[-1] - km[0], 1e-6); a0, a1 = (a1 if not np.isfinite(a0) else a0), (a0 if not np.isfinite(a1) else a1); a0, a1 = np.nan_to_num(a0), np.nan_to_num(a1); return z + (1 - w) * a0 + w * a1, w


def above_the_line(radius, env, q):
    """Every gauge: its ordinary level minus the terrain line at its place (median over the reaches that end at it)."""
    d = {}
    for _, r in R.iterrows():
        p = PT[r.reach]; z = clean(p[f"low_{radius}m_m"].to_numpy(), p.km.to_numpy(), env, q)
        if np.isfinite(z).all():
            d.setdefault(r.up, []).append(ORD.get(r.up, np.nan) - z[0]); d.setdefault(r.down, []).append(ORD.get(r.down, np.nan) - z[-1])
    return {s: float(np.median(v)) for s, v in d.items()}


def hidden(radius, env, q, tol):
    A = above_the_line(radius, env, q); used = lambda s: np.isfinite(A.get(s, np.nan)) and abs(A[s]) <= tol; rows = []
    for m in sorted(set(R.down) & set(R.up)):
        lo = R[R.up == m].iloc[0]
        for _, up in R[R.down == m].iterrows():
            p1, p2 = PT[up.reach], PT[lo.reach]; km = np.concatenate([p1.km.to_numpy(), up.km + p2.km.to_numpy()[1:]]); z = clean(np.concatenate([p1[f"low_{radius}m_m"].to_numpy(), p2[f"low_{radius}m_m"].to_numpy()[1:]]), km, env, q)
            if not np.isfinite(z).all() or not all(np.isfinite(ORD.get(s, np.nan)) for s in (up.up, m, lo.down)):
                continue
            o, w = line(km, z, ORD[up.up] - z[0] if used(up.up) else np.nan, ORD[lo.down] - z[-1] if used(lo.down) else np.nan); k = len(p1) - 1
            rows.append(dict(station_id=m, name=G.name[m], river=G.gnis_name[m], up=up.up, down=lo.down, km_to_the_upstream_gauge=up.km, km_to_the_downstream_gauge=lo.km, ordinary_level_m=ORD[m], from_the_line_m=o[k], error_m=o[k] - ORD[m],
                             straight_line_error_m=(1 - w[k]) * ORD[up.up] + w[k] * ORD[lo.down] - ORD[m], scored=used(m), gauges_used=int(used(up.up)) + int(used(lo.down))))
    return pd.DataFrame(rows), A


def words(H):
    q = H[H.scored]; e, s = q.error_m.abs(), q.straight_line_error_m.abs(); return (f"{len(q)} hidden gauges scored ({int((~H.scored).sum())} more lie over {a.doubt:g} m from the terrain line and are not scored): size of the error of the ordinary level mean / median {e.mean():.2f} / {e.median():.2f} m, "
                                                                                 f"within 0.5 m {100 * (e <= 0.5).mean():.0f}%, within 1 m {100 * (e <= 1).mean():.0f}%, over 2 m {int((e > 2).sum())}; straight line {s.mean():.2f} / {s.median():.2f} m")


if a.try_all:
    for radius, env, q in [(r_, m_, q_) for r_ in (100, 150, 250) for m_ in (0.0, 0.1, 0.3) for q_ in (0.1, 0.2, 0.3, 0.5)]:
        print(f"lowest within {radius} m, lowest over {env} km up and down, quantile {q}: " + words(hidden(radius, env, q, a.doubt)[0]))
    raise SystemExit
for f in (D / "river_line.csv", D / "reaches_with_levels.csv", Path(a.out + "_hidden_gauges.csv"), Path(a.out + "_gauges_against_the_terrain_line.csv"), Path(a.out + ".png")):
    assert not f.exists(), f"{f} exists"
H, A = hidden(a.radius, a.envelope_km, a.quantile, a.doubt); H.round(3).to_csv(a.out + "_hidden_gauges.csv", index=False); print(words(H)); hs = H[H.scored]; e, s = hs.error_m.abs(), hs.straight_line_error_m.abs()
print(hs.reindex(e.sort_values(ascending=False).index)[["station_id", "name", "up", "down", "ordinary_level_m", "from_the_line_m", "error_m"]].head(10).round(2).to_string(index=False))
T = pd.DataFrame({"station_id": list(A), "ordinary_level_minus_the_terrain_line_m": list(A.values())}); T["name"] = T.station_id.map(G.name); T["ordinary_level_m"] = T.station_id.map(ORD); T["used_to_tie_the_line"] = T.ordinary_level_minus_the_terrain_line_m.abs() <= a.doubt
T.round(3).to_csv(a.out + "_gauges_against_the_terrain_line.csv", index=False); d = T.ordinary_level_minus_the_terrain_line_m; used = set(T.station_id[T.used_to_tie_the_line])
print(f"{len(T)} gauges, ordinary level minus the terrain line at the gauge: median {d.median():+.2f} m, middle half {d.quantile(0.25):+.2f} to {d.quantile(0.75):+.2f} m; over {a.doubt:g} m from it and not used to tie the line: {int((~T.used_to_tie_the_line).sum())}")
print(T[~T.used_to_tie_the_line][["station_id", "name", "ordinary_level_m", "ordinary_level_minus_the_terrain_line_m"]].round(2).to_string(index=False))
out, rr = [], []
for _, r in R.iterrows():
    p = PT[r.reach]; km = p.km.to_numpy(); z = clean(p[f"low_{a.radius}m_m"].to_numpy(), km, a.envelope_km, a.quantile); bu, bd = ORD.get(r.up, np.nan), ORD.get(r.down, np.nan)
    if not (np.isfinite(z).all() and np.isfinite(bu) and np.isfinite(bd)):
        print(r.reach, "left out: no terrain or no ordinary level"); continue
    o, w = line(km, z, bu - z[0] if r.up in used else np.nan, bd - z[-1] if r.down in used else np.nan); out.append(pd.DataFrame({"reach": r.reach, "km": km, "lat": p.lat, "lon": p.lon, "w": w, "ordinary_m": o, "terrain_m": z}))
    rr.append({**r.to_dict(), "ordinary_up_m": bu, "ordinary_down_m": bd, "up_ties_the_line": r.up in used, "down_ties_the_line": r.down in used, "line_at_the_up_gauge_m": o[0], "line_at_the_down_gauge_m": o[-1]})
L = pd.concat(out); L.round({"km": 3, "lat": 6, "lon": 6, "w": 4, "ordinary_m": 3, "terrain_m": 3}).to_csv(D / "river_line.csv", index=False); RR = pd.DataFrame(rr); RR.round(3).to_csv(D / "reaches_with_levels.csv", index=False)
print(f"{len(RR)} reaches with a line, {RR.km.sum():.0f} km, {len(L)} points; reaches tied at both ends {int((RR.up_ties_the_line & RR.down_ties_the_line).sum())}, at one end {int((RR.up_ties_the_line ^ RR.down_ties_the_line).sum())}, at none {int((~RR.up_ties_the_line & ~RR.down_ties_the_line).sum())}")

INK = "#111111"; n = len(a.examples); fig = plt.figure(figsize=(13.2, 7.6)); gs = fig.add_gridspec(n, 2, width_ratios=[0.8, 1.2], wspace=0.2, hspace=0.5); x = fig.add_subplot(gs[:, 0]); lim = max(hs.ordinary_level_m.max(), hs.from_the_line_m.max()) + 3
x.plot([-2, lim], [-2, lim], color="#9a9a9a", lw=0.8); x.scatter(hs.ordinary_level_m, hs.ordinary_level_m + hs.straight_line_error_m, s=16, color="#9a9a9a", edgecolor="white", lw=0.4, label=f"straight line between the two gauges: {s.mean():.2f} / {s.median():.2f} m", zorder=2)
x.scatter(hs.ordinary_level_m, hs.from_the_line_m, s=20, color="#d6450c", edgecolor="white", lw=0.4, label=f"line from the fine terrain: {e.mean():.2f} / {e.median():.2f} m", zorder=3); x.set_xlim(-2, lim); x.set_ylim(-2, lim); x.set_aspect("equal")
x.set_xlabel("Ordinary level of the hidden gauge (median of 2023-2026, m NAVD88)", fontsize=9.5); x.set_ylabel("Ordinary level at its place from the line made without it (m NAVD88)", fontsize=9.5); x.legend(fontsize=8.8, frameon=False, loc="upper left", title="size of the error, mean / median", title_fontsize=8.8)
x.set_title(f"(a) {len(hs)} hidden gauges", fontsize=10.5, loc="left"); x.grid(color="#e3e3df", lw=0.5); x.set_axisbelow(True)
for i, m in enumerate(a.examples):
    z = fig.add_subplot(gs[i, 1]); q = H[H.station_id == m]
    if not len(q):
        continue
    q = q.iloc[0]; r1 = R[(R.up == q.up) & (R.down == m)].iloc[0]; r2 = R[R.up == m].iloc[0]; p1, p2 = PT[r1.reach], PT[r2.reach]; km = np.concatenate([p1.km.to_numpy(), r1.km + p2.km.to_numpy()[1:]]); raw = np.concatenate([p1[f"low_{a.radius}m_m"].to_numpy(), p2[f"low_{a.radius}m_m"].to_numpy()[1:]])
    zc = clean(raw, km, a.envelope_km, a.quantile); o, w = line(km, zc, ORD[q.up] - zc[0] if q.up in used else np.nan, ORD[q.down] - zc[-1] if q.down in used else np.nan); z.plot(km, raw, color="#c9c9c4", lw=0.8, label=f"fine terrain, lowest within {a.radius} m of the river line"); z.plot(km, o, color="#d6450c", lw=1.4, label="ordinary water line, made without the gauge in the middle")
    z.plot([km[0], km[-1]], [ORD[q.up], ORD[q.down]], color="#9a9a9a", lw=0.9, ls="--", label="straight line"); z.scatter([km[0], km[-1]], [ORD[q.up], ORD[q.down]], s=34, color=INK, zorder=4, label="gauges used"); z.scatter([r1.km], [ORD[m]], s=44, facecolor="white", edgecolor=INK, lw=1.3, zorder=5, label="hidden gauge, its own ordinary level")
    z.set_ylim(min(ORD[q.down], np.nanmin(o)) - 2, max(ORD[q.up], np.nanmax(o)) + 4); sh = lambda t: G.name[t].split(",")[0].split(" nr ")[0][:30]; z.set_title(f"{sh(q.up)} to {sh(q.down)}; hidden: {sh(m)} ({q.error_m:+.2f} m)", fontsize=9.3, loc="left"); z.set_ylabel("m NAVD88", fontsize=8.8); z.tick_params(labelsize=8.5); z.grid(axis="y", color="#e3e3df", lw=0.5)
    if i == 0:
        z.legend(fontsize=7.6, frameon=False, loc="lower left", ncol=1); z.text(0.0, 1.2, "(b) three examples along the river", transform=z.transAxes, fontsize=10.5)
    if i == n - 1:
        z.set_xlabel("Distance along the river from the upstream gauge (km)", fontsize=9.5)
for z in fig.axes:
    for sp in ("top", "right"):
        z.spines[sp].set_visible(False)
fig.suptitle("Galveston100m and Texas100m: the ordinary water line of the rivers between gauges, from the fine terrain along the river (USGS 3DEP) and the gauges", fontsize=12, y=0.985); fig.subplots_adjust(left=0.06, right=0.985, top=0.87, bottom=0.08); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")
