"""Flood map of Louisiana100m around 92.5 W, made with the marsh cells in use and with the marsh cells without the west limit.

Two maps of the same forecast time and lead side by side (the versions in columns), depth on land, with the line of 92.5 W
and the CRMS sites of the marsh-level model. Below them the mean depth on land per 0.05 degree of longitude for both.
Input : --before floodmap.nc (marsh cells in use), --after floodmap.nc (marsh cells without the west limit), --model model.npz of the marsh level (site positions)
Output: --out PNG and a CSV of the same name with the mean depth per strip of longitude
Usage : python marsh_cells_west_fig.py --before FILE --after FILE --model FILE --out FILE [--lead 6 --box -93.95 -91.6 29.45 30.25]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"], "font.size": 11})
DB = [0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 3.0]; COL = ["#fff3c4", "#fde08a", "#fbc15e", "#f59b3c", "#e8742a", "#cf4f1d", "#a83214", "#74200f"]


def read(f, lead, box):
    d = netCDF4.Dataset(f); lat, lon = np.asarray(d["lat"][:]), np.asarray(d["lon"][:]); j = np.where((lat >= box[2]) & (lat <= box[3]))[0]; i = np.where((lon >= box[0]) & (lon <= box[1]))[0]
    J, I = slice(j[0], j[-1] + 1), slice(i[0], i[-1] + 1); L = list(np.asarray(d["lead"][:]).astype(int)).index(lead)
    dep = np.ma.filled(d["depth"][L, J, I].astype("f4"), np.nan); src = np.ma.filled(d["source"][J, I], 0); t = netCDF4.num2date(d["valid_time"][L], d["valid_time"].units)
    return lat[J], lon[I], dep, src, str(t)[:13]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True); ap.add_argument("--model", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--lead", type=int, default=6); ap.add_argument("--box", type=float, nargs=4, default=[-93.95, -91.6, 29.45, 30.25]); ap.add_argument("--limit", type=float, default=-92.5); ap.add_argument("--strip", type=float, default=0.05)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.parent.mkdir(parents=True, exist_ok=True)
    m = np.load(a.model); slat, slon = m["lat"], m["lon"]; ins = (slon >= a.box[0]) & (slon <= a.box[1]) & (slat >= a.box[2]) & (slat <= a.box[3])
    cm = ListedColormap(COL); cm.set_under("#ffffff"); cm.set_over(COL[-1]); norm = BoundaryNorm(DB, cm.N)
    titles = ["Marsh level east of 92.5\u00b0W only (in use)", "Marsh level over the whole grid (west limit taken away)"]
    fig = plt.figure(figsize=(13.2, 6.3)); gs = fig.add_gridspec(2, 3, height_ratios=[1.75, 1], width_ratios=[1, 1, 0.025], hspace=0.3, wspace=0.05, left=0.055, right=0.955, top=0.91, bottom=0.085); rows = {}; valid = ""
    for c, f in enumerate((a.before, a.after)):
        lat, lon, dep, src, valid = read(f, a.lead, a.box); land = np.isin(src, [1, 2, 6]); ax = fig.add_subplot(gs[0, c])
        ax.pcolormesh(lon, lat, np.where(np.isin(src, [4, 5, 7]), 1.0, np.nan), cmap=ListedColormap(["#cfe0f2"]), shading="nearest", rasterized=True)
        ax.pcolormesh(lon, lat, np.where(np.isin(src, [0, 3]), 1.0, np.nan), cmap=ListedColormap(["#e6e6e6"]), shading="nearest", rasterized=True)
        im = ax.pcolormesh(lon, lat, np.where(land, dep, np.nan), cmap=cm, norm=norm, shading="nearest", rasterized=True)
        ax.axvline(a.limit, color="k", lw=0.9, ls="--"); ax.plot(slon[ins], slat[ins], "o", ms=2.6, mfc="none", mec="#1f4e79", mew=0.6)
        ax.set_xlim(a.box[0], a.box[1]); ax.set_ylim(a.box[2], a.box[3]); ax.set_title(titles[c], fontsize=12); ax.set_xlabel("Longitude"); ax.tick_params(labelleft=c == 0)
        if c == 0:
            ax.set_ylabel("Latitude")
        e = np.arange(a.box[0], a.box[1] + 1e-9, a.strip); k = np.digitize(lon, e) - 1
        rows[titles[c]] = [float(np.nanmean(np.where(land[:, k == n], dep[:, k == n], np.nan))) if (land[:, k == n]).any() else np.nan for n in range(len(e) - 1)]
        rows[titles[c] + " | share of the land from the marsh level"] = [float((src[:, k == n] == 1).sum() / max(land[:, k == n].sum(), 1)) for n in range(len(e) - 1)]
    cb = fig.colorbar(im, cax=fig.add_subplot(gs[0, 2]), orientation="vertical", extend="max", ticks=DB); cb.set_label("Depth on land (m)"); cb.ax.set_yticklabels([f"{v:g}" for v in DB])
    ax = fig.add_subplot(gs[1, :2]); x = (e[:-1] + e[1:]) / 2
    ax.plot(x, rows[titles[0]], color="#8a8a8a", lw=1.6, label=titles[0]); ax.plot(x, rows[titles[1]], color="#d6450c", lw=1.6, label=titles[1]); ax.axvline(a.limit, color="k", lw=0.9, ls="--")
    ax.set_xlim(a.box[0], a.box[1]); ax.set_ylim(bottom=0); ax.set_xlabel("Longitude"); ax.set_ylabel("Mean depth on land (m)"); ax.legend(frameon=False, fontsize=10, loc="upper right")
    fig.suptitle(f"Flood map of Louisiana100m, {a.lead} h ahead, valid {valid.replace(' ', 'T')} UTC. Dashed: 92.5\u00b0W. Circles: CRMS sites of the marsh level. Blue: water. Grey: leveed area or no map.", fontsize=11.5, y=0.975)
    fig.savefig(out, dpi=170); pd.DataFrame({"longitude_of_the_strip": x, **rows}).round(4).to_csv(out.with_suffix(".csv"), index=False); print("->", out)


if __name__ == "__main__":
    main()
