"""Flood map: one border between sets of control points explained with two places, one on each side.

Every cell of the mapping model takes the water level of its 8 nearest control points. Two places A and B a few kilometres apart,
on the two sides of a straight border of the map of the difference: the figure shows the 8 control points of each, which of
them the two share and which differ, and the peak level the mapping model and the numerical model give at A and at B.
Input : --dir DIR (fields.npz of p2m_paper_format.py), --name input series, --groups control_point_groups_400m.npz (group, sets),
        --controls controls_used.csv, --a LAT LON, --b LAT LON, --storm NAME
Output: --out PNG; prints the control points of A and B
Usage : python p2m_control_point_groups_example_fig.py --dir DIR --name "fed with observed levels" --groups FILE --controls FILE --a 28.9 -91.95 --b 28.9 -91.75 --storm "Hurricane Ida (2021)" --out PNG
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, ListedColormap

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10.5, "axes.titlesize": 12, "axes.linewidth": 0.6})
DIV = LinearSegmentedColormap.from_list("paper", ["#7f7fff", "#ffffff", "#e0606a"]); CA, CB = "#1c5cab", "#b3261e"


def members(key: int, k: int = 8) -> list[int]:
    out = []
    for _ in range(k):
        out.append(int(key % 37)); key //= 37
    return sorted(out)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--name", required=True); ap.add_argument("--groups", required=True); ap.add_argument("--controls", required=True)
    ap.add_argument("--a", type=float, nargs=2, required=True); ap.add_argument("--b", type=float, nargs=2, required=True); ap.add_argument("--storm", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(); z = np.load(Path(a.dir) / "fields.npz"); K = np.load(a.groups); g = K["group"]; c = pd.read_csv(a.controls, dtype={"station_id": str}); c = c[c.used.astype(bool)].reset_index(drop=True)
    lon, lat = z["lon"], z["lat"]; cell = (z["cell_share"] > 0) & (z["area_share"] >= 0.5); d = np.where(cell, z[f"difference | {a.name}"], np.nan); P = {}
    for nm, (la, lo) in (("A", a.a), ("B", a.b)):
        j, i = int(np.abs(lat - la).argmin()), int(np.abs(lon - lo).argmin()); P[nm] = dict(j=j, i=i, lat=float(lat[j]), lon=float(lon[i]), set=members(int(K["sets"][g[j, i]])), g=int(g[j, i]),
                                                                                       map=float(z[f"level | {a.name}"][j, i]), num=float(z["level | numerical model"][j, i]))
    sa, sb = P["A"]["set"], P["B"]["set"]; both = [k for k in sa if k in sb]; oa = [k for k in sa if k not in sb]; ob = [k for k in sb if k not in sa]
    for nm, s in (("A and B", both), ("A only", oa), ("B only", ob)):
        print(nm, [(c.name[k], round(float(c.lat[k]), 2), round(float(c.lon[k]), 2)) for k in s])
    print({k: {q: round(v, 2) for q, v in P[k].items() if q in ("lat", "lon", "map", "num")} for k in P})
    bx = np.zeros(g.shape, bool); bx[:, :-1] |= g[:, :-1] != g[:, 1:]; bx[:-1, :] |= g[:-1, :] != g[1:, :]; bx &= cell
    fig, x = plt.subplots(figsize=(12.6, 7.3)); kw = dict(origin="lower", extent=[lon[0], lon[-1], lat[0], lat[-1]], aspect=1 / np.cos(np.deg2rad(29.9)), interpolation="nearest")
    im = x.imshow(d, cmap=DIV, vmin=-1.5, vmax=1.5, zorder=1, **kw); x.imshow(np.where(bx, 1.0, np.nan), cmap=ListedColormap(["#555555"]), zorder=2, alpha=0.45, **kw)
    for nm, col, only in (("A", CA, oa), ("B", CB, ob)):
        p = P[nm]
        for k in p["set"]:
            x.plot([p["lon"], c.lon[k]], [p["lat"], c.lat[k]], color=col, lw=1.5 if k in only else 0.6, alpha=0.95 if k in only else 0.45, zorder=3)
        for k in only:
            x.plot(c.lon[k], c.lat[k], "o", ms=9, mfc=col, mec="white", mew=1.0, zorder=6); up = c.lat[k] > 29.6
            x.annotate(f"{c.name[k].split(',')[0]}\n(only {nm} takes it)", (c.lon[k], c.lat[k]), xytext=(0, 11 if up else -11), textcoords="offset points", ha="center", va="bottom" if up else "top", fontsize=9.5, color=col, zorder=7,
                       bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
    x.plot(c.lon, c.lat, "o", ms=4, mfc="white", mec="#888888", mew=0.8, zorder=4); x.plot(c.lon[both], c.lat[both], "o", ms=7, mfc="#222222", mec="white", mew=0.9, zorder=5)
    for nm, col, dx in (("A", CA, -1), ("B", CB, 1)):
        p = P[nm]; x.plot(p["lon"], p["lat"], "s", ms=9, mfc=col, mec="white", mew=1.2, zorder=8)
        x.annotate(f"{nm}: mapping model {p['map']:.2f} m\nnumerical model {p['num']:.2f} m", (p["lon"], p["lat"]), xytext=(dx * 12, -6), textcoords="offset points", ha="right" if dx < 0 else "left", va="top", fontsize=10, color=col, zorder=9,
                   bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=col, lw=0.6, alpha=0.92))
    x.set_xlim(lon[0], lon[-1]); x.set_ylim(lat[0], 30.75); x.tick_params(length=2.5, width=0.5, labelsize=9)
    dist = float(np.hypot((P["A"]["lon"] - P["B"]["lon"]) * 111.2 * np.cos(np.deg2rad(29)), (P["A"]["lat"] - P["B"]["lat"]) * 111.2))
    x.set_title(f"{a.storm}: two places {dist:.0f} km apart on the two sides of a border, and the 8 control points each takes\n"
                f"black: the {len(both)} control points both take; blue: only A takes; red: only B takes; small circles: the other control points; grey lines: borders between sets", fontsize=11.5, linespacing=1.3)
    cb = fig.colorbar(im, ax=x, orientation="horizontal", fraction=0.035, pad=0.07, aspect=45, extend="both"); cb.set_label("peak, mapping model minus numerical model (m); colour scale as in Fig. 4 of Bao et al. (2025)", fontsize=9.5); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=9, length=2)
    fig.tight_layout(); fig.savefig(a.out, dpi=170); plt.close(fig); print("->", a.out)


if __name__ == "__main__":
    main()
