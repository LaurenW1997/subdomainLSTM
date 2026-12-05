"""Atchafalaya floodway in the flood map of the trial product: the map before and after the floodway takes the level of its gauges.

Two replayed forecast times, 6 h ahead: the depth on land of the stored maps made without (--before) and with (--after) the
option --floodway of floodmap_cycle.py. The zone is drawn as a black line; north of it the map is the same in both.
Input : --before, --after NPZ of floodway_trial_fetch.py maps (the same box), --zone NPZ of floodway_zone.py, --gauges NPZ of
        floodway_trial_fetch.py gauges (positions and records), --times two forecast times with their words
Output: --out PNG; the areas inside the zone on standard output
Usage : python floodway_product_fig.py --before A.npz --after B.npz --zone Z.npz --gauges G.npz --out FILE.png
        python floodway_product_fig.py --product B.npz --zone Z.npz --gauges G.npz --out FILE.png
        (--product: the maps of the product as it runs only, one panel per forecast time, the leveed areas drawn and outlined)
"""
from __future__ import annotations

import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap

DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0, 20]
TIMES = {"20250607T05": "High river (Baton Rouge at 10 m), forecast of 7 June 2025 05 UTC", "20240911T18": "Hurricane Francine, forecast of 11 September 2024 18 UTC", "20240828T05": "Low river, forecast of 28 August 2024 05 UTC"}
SHOWN = ("Bayou Darby", "Arm of Grand Lake", "Buffalo Cove", "Chicot Pass", "Wax Lake Outlet", "Morgan City")
# label of a gauge: offset in points, horizontal and vertical alignment
PLACE = {"Bayou Darby": ((7, 9), "left", "bottom"), "Arm of Grand Lake": ((7, 0), "left", "center"), "Buffalo Cove": ((7, 0), "left", "center"), "Chicot Pass": ((7, 0), "left", "center"), "Wax Lake Outlet": ((-4, -8), "right", "top"), "Morgan City": ((-2, -24), "center", "top")}


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("before", "after", "product"):
        ap.add_argument(f"--{k}")
    for k in ("zone", "gauges", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--times", nargs=2, default=["20250607T05", "20240911T18"]); a = ap.parse_args()
    if a.product:
        return product(a)
    A, B, Z, g = np.load(a.before), np.load(a.after), np.load(a.zone), np.load(a.gauges, allow_pickle=True); lat, lon = B["lat"], B["lon"]; land = B["land"].astype(bool); lev = B["leveed"].astype(bool)
    zone = np.zeros(land.shape, bool); zone[Z["jj"] - int(B["j0"]), Z["ii"] - int(B["i0"])] = True; names = [str(x) for x in g["names"]]; rec = pd.DataFrame(g["observed"], columns=names, index=pd.to_datetime(g["time"])).astype(float)
    plt.rcParams.update({"font.family": ["Times New Roman", "STIXGeneral"], "font.size": 11, "mathtext.fontset": "stix"}); cm = ListedColormap(DEPTH); nm = BoundaryNorm(DEPTH_B, cm.N); ext = [lon[0], lon[-1], lat[0], lat[-1]]
    fig = plt.figure(figsize=(11.0, 12.6)); axs = np.array([[fig.add_axes([x, y, 0.40, 0.349]) for x in (0.075, 0.57)] for y in (0.555, 0.105)]); im = None
    for r, t in enumerate(a.times):
        valid = pd.Timestamp(t) + pd.Timedelta(hours=6)
        for c, (M, word) in enumerate(((A, "map before"), (B, "map now: the zone takes the level of its gauges"))):
            ax = axs[r, c]; d = M[f"depth_{t}"]; ax.imshow(np.where(lev, 0.55, np.where(land, 0.0, 0.25)), extent=ext, origin="lower", cmap="Greys", vmin=0, vmax=1, aspect="auto", interpolation="nearest")
            im = ax.imshow(np.where(land & ~lev & (d >= DEPTH_B[0]), d, np.nan), extent=ext, origin="lower", cmap=cm, norm=nm, aspect="auto", interpolation="nearest"); ax.contour(lon, lat, zone.astype(float), levels=[0.5], colors="k", linewidths=0.9)
            zl = zone & land; n3, n10 = (zl & (d > 0.3)).sum() / 100, (zl & (d > 1.0)).sum() / 100
            ax.set_title(f"({'abcd'[2 * r + c]}) {word}" + "\n" + f"zone: deeper than 0.3 m {n3:,.0f} km$^2$, than 1 m {n10:,.0f} km$^2$ (of {zl.sum() / 100:,.0f} km$^2$)", loc="left", fontsize=10.5, linespacing=1.3)
            for n in SHOWN:
                k = names.index(n); o = rec[n].get(valid, np.nan); ax.plot(g["lon"][k], g["lat"][k], "^", ms=6.5, mfc="#111111", mec="w", mew=0.6, zorder=5)
                if c == 1:
                    off, ha, va = PLACE[n]; ax.annotate(n + (f" {o:.2f} m" if np.isfinite(o) else ""), (g["lon"][k], g["lat"][k]), xytext=off, textcoords="offset points", ha=ha, va=va, fontsize=9.5, bbox=dict(boxstyle="round,pad=0.15", fc="w", ec="none", alpha=0.85), zorder=6)
            ax.set_xlim(-91.74, -91.03); ax.set_ylim(29.60, 30.22); ax.tick_params(labelsize=9.5, length=2.5); ax.xaxis.set_major_locator(plt.MultipleLocator(0.2)); ax.xaxis.set_major_formatter(lambda q, p_: f"{-q:.1f}°W"); ax.yaxis.set_major_formatter(lambda q, p_: f"{q:.1f}°N")
            print(t, word, f"zone land {zl.sum() / 100:.0f} km2; deeper than 0.1 / 0.3 / 1 m: {(zl & (d > 0.1)).sum() / 100:.0f} / {n3:.0f} / {n10:.0f} km2; median depth {np.nanmedian(np.where(zl, np.nan_to_num(d), np.nan)):.2f} m; cells with a depth {np.isfinite(d[zl]).sum() / 100:.0f} km2")
        fig.text(0.075, axs[r, 0].get_position().y1 + 0.043, TIMES.get(t, t) + f", 6 h ahead (valid {valid:%d %b %Y %H:%M} UTC)", fontsize=12.5, ha="left", va="bottom")
    cb = fig.colorbar(im, cax=fig.add_axes([0.27, 0.072, 0.46, 0.011]), ticks=DEPTH_B[:-1], spacing="uniform", orientation="horizontal"); cb.set_label("depth on land (m)", fontsize=10.5, labelpad=2); cb.ax.tick_params(labelsize=10)
    fig.text(0.5, 0.004, "Black line: the zone (Atchafalaya floodway south of 30.0°N). Dark grey: leveed areas, no map. Light grey: water.\nTriangles: gauges of the floodway, with the level observed at the valid time (m NAVD88).", fontsize=10, ha="center", va="bottom", linespacing=1.3)
    fig.savefig(a.out, dpi=170); print("->", a.out)


def product(a) -> None:
    B, Z, g = np.load(a.product), np.load(a.zone), np.load(a.gauges, allow_pickle=True); lat, lon = B["lat"], B["lon"]; land = B["land"].astype(bool); lev = B["leveed"].astype(bool)
    zone = np.zeros(land.shape, bool); zone[Z["jj"] - int(B["j0"]), Z["ii"] - int(B["i0"])] = True; names = [str(x) for x in g["names"]]; rec = pd.DataFrame(g["observed"], columns=names, index=pd.to_datetime(g["time"])).astype(float)
    plt.rcParams.update({"font.family": ["Times New Roman", "STIXGeneral"], "font.size": 11, "mathtext.fontset": "stix"}); cm = ListedColormap(DEPTH); nm = BoundaryNorm(DEPTH_B, cm.N); ext = [lon[0], lon[-1], lat[0], lat[-1]]
    fig = plt.figure(figsize=(11.6, 6.9)); axs = [fig.add_axes([x, 0.215, 0.415, 0.63]) for x in (0.065, 0.565)]; im = None
    for ax, t in zip(axs, a.times):
        valid = pd.Timestamp(t) + pd.Timedelta(hours=6); d = B[f"depth_{t}"]; ax.imshow(np.where(land, 0.0, 0.25), extent=ext, origin="lower", cmap="Greys", vmin=0, vmax=1, aspect="auto", interpolation="nearest")
        im = ax.imshow(np.where(land & (d >= DEPTH_B[0]), d, np.nan), extent=ext, origin="lower", cmap=cm, norm=nm, aspect="auto", interpolation="nearest"); ax.contour(lon, lat, lev.astype(float), levels=[0.5], colors="#666666", linewidths=0.5); ax.contour(lon, lat, zone.astype(float), levels=[0.5], colors="k", linewidths=1.0)
        zl = zone & land; n3, n10 = (zl & (d > 0.3)).sum() / 100, (zl & (d > 1.0)).sum() / 100
        ax.set_title(TIMES.get(t, t).replace(", forecast of", "\nforecast of") + f", 6 h ahead\nzone: deeper than 0.3 m {n3:,.0f} km$^2$, than 1 m {n10:,.0f} km$^2$ (of {zl.sum() / 100:,.0f} km$^2$)", loc="left", fontsize=11, linespacing=1.3)
        for n in SHOWN:
            k = names.index(n); o = rec[n].get(valid, np.nan); ax.plot(g["lon"][k], g["lat"][k], "^", ms=6.5, mfc="#111111", mec="w", mew=0.6, zorder=5); off, ha, va = PLACE[n]
            ax.annotate(n + (f" {o:.2f} m" if np.isfinite(o) else ""), (g["lon"][k], g["lat"][k]), xytext=off, textcoords="offset points", ha=ha, va=va, fontsize=9.5, bbox=dict(boxstyle="round,pad=0.15", fc="w", ec="none", alpha=0.85), zorder=6)
        ax.set_xlim(-91.74, -91.03); ax.set_ylim(29.60, 30.22); ax.tick_params(labelsize=9.5, length=2.5); ax.xaxis.set_major_locator(plt.MultipleLocator(0.2)); ax.xaxis.set_major_formatter(lambda q, p_: f"{-q:.1f}°W"); ax.yaxis.set_major_formatter(lambda q, p_: f"{q:.1f}°N")
        print(t, f"zone land {zl.sum() / 100:.0f} km2; deeper than 0.1 / 0.3 / 1 m: {(zl & (d > 0.1)).sum() / 100:.0f} / {n3:.0f} / {n10:.0f} km2; median depth {np.nanmedian(np.where(zl, np.nan_to_num(d), np.nan)):.2f} m")
    cb = fig.colorbar(im, cax=fig.add_axes([0.27, 0.15, 0.46, 0.018]), ticks=DEPTH_B[:-1], spacing="uniform", orientation="horizontal"); cb.set_label("depth on land (m)", fontsize=10.5, labelpad=2); cb.ax.tick_params(labelsize=10)
    fig.text(0.5, 0.008, "Black line: the zone (Atchafalaya floodway south of 30.0°N). Thin grey line: outline of the leveed areas. Light grey: water.\nTriangles: gauges of the floodway, with the level observed at the valid time (m NAVD88).", fontsize=10, ha="center", va="bottom", linespacing=1.3)
    fig.savefig(a.out, dpi=170); print("->", a.out)


if __name__ == "__main__":
    main()
