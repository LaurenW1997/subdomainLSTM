"""Flood map: the mapping model beside the numerical model, as maps at chosen hours of one storm and as the largest depth.

Columns: numerical model | mapping model (after Bao et al. 2025), fed with the water level of the run itself at the control points |
mapping model minus numerical model. Rows: the hours of --times (figure <out>_hours.png); one row for the largest depth within
five days of the landfall (figure <out>_largest.png). Fields are the largest value of blocks of 4 x 4 cells (400 m), as on the
page of the trial product. The numbers written into the panels are counted cell by cell (100 m) on the land cells that have a
mapping model (hourly.csv and summary.csv of p2m_maps_at_times.py).
Input : --dir DIR with fields.npz, hourly.csv, summary.csv; --storm NAME; --landfall; --times TAG ...; --fed TEXT (what the mapping model is fed with); --model TEXT
Output: --out PREFIX -> PREFIX_hours.png, PREFIX_largest.png
Usage : python p2m_maps_at_times_fig.py --dir DIR --storm "Hurricane Ida" --landfall 2021-08-29T17 --times 20210829T12 20210829T18 --out deliverables/35_floodmap/NAME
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

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10, "axes.titlesize": 11.5, "axes.linewidth": 0.6})
SEQ = LinearSegmentedColormap.from_list("blue", ["#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]); DIV = LinearSegmentedColormap.from_list("blue_red", ["#0d366b", "#3987e5", "#f0efec", "#e34948", "#6e1414"])
DRY, NOMODEL, SHOW, VMAX = "#f1efe8", "#bdbdb9", 0.1, 2.0
XL, YL, ROW = (-92.55, -88.7), (28.66, 30.6), 2.85


def panel(x, ext, land, field, kind):
    asp = 1 / np.cos(np.deg2rad(29.8)); kw = dict(origin="lower", extent=ext, aspect=asp, interpolation="nearest")
    x.imshow(np.where(land, 1.0, np.nan), cmap=ListedColormap([NOMODEL]), zorder=1, **kw); ok = land & np.isfinite(field)
    if kind == "depth":
        x.imshow(np.where(ok, 1.0, np.nan), cmap=ListedColormap([DRY]), zorder=2, **kw); im = x.imshow(np.where(ok & (field >= SHOW), field, np.nan), cmap=SEQ, vmin=SHOW, vmax=VMAX, zorder=3, **kw)
    else:
        im = x.imshow(np.where(ok, field, np.nan), cmap=DIV, vmin=-1, vmax=1, zorder=3, **kw)
    x.set_xlim(*XL); x.set_ylim(*YL); x.tick_params(length=2.5, width=0.5, labelsize=8.5); return im


def figure(z, rows, heads, texts, title, out):
    lon, lat = z["lon"], z["lat"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; land = z["land_share"] > 0.5; n = len(rows)
    fig, ax = plt.subplots(n, 3, figsize=(15.5, ROW * n + 1.85), squeeze=False)
    for r, tag in enumerate(rows):
        nm_all, nm, mm = z[f"numerical_model_all | {tag}"], z[f"numerical_model | {tag}"], z[f"mapping_model | {tag}"]
        im = panel(ax[r, 0], ext, land, nm_all, "depth"); panel(ax[r, 1], ext, land, mm, "depth"); dm = panel(ax[r, 2], ext, land, mm - nm, "diff")
        ax[r, 0].set_ylabel(heads[r], fontsize=10.5); ax[r, 2].text(0.5, 0.03, texts[r], transform=ax[r, 2].transAxes, ha="center", va="bottom", fontsize=9.3, linespacing=1.25, zorder=5)
        for c in range(3):
            if r < n - 1:
                ax[r, c].set_xticklabels([])
            if c:
                ax[r, c].set_yticklabels([])
    for c, t in enumerate(("Numerical model", "Mapping model (P2M)", "Mapping model minus numerical model")):
        ax[0, c].set_title(t)
    fig.subplots_adjust(left=0.05, right=0.985, top=1 - 0.9 / (ROW * n + 1.85), bottom=0.95 / (ROW * n + 1.85), wspace=0.07, hspace=0.07)
    p0, p1, p2 = ax[-1, 0].get_position(), ax[-1, 1].get_position(), ax[-1, 2].get_position(); y = 0.33 / (ROW * n + 1.85); hh = 0.13 / (ROW * n + 1.85)
    cb = fig.colorbar(im, cax=fig.add_axes([p0.x0 + 0.08, y, p1.x1 - p0.x0 - 0.16, hh]), orientation="horizontal", extend="max"); cb.set_label("depth of water on land (m); pale: land with less than 0.1 m; grey: land without a mapping model", fontsize=9.5, labelpad=2); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)
    cb = fig.colorbar(dm, cax=fig.add_axes([p2.x0 + 0.03, y, p2.x1 - p2.x0 - 0.06, hh]), orientation="horizontal", extend="both"); cb.set_label("difference (m)", fontsize=9.5, labelpad=2); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)
    fig.suptitle(title, fontsize=12, y=1 - 0.1 / (ROW * n + 1.85), va="top", linespacing=1.3); fig.savefig(out, dpi=170); plt.close(fig); print("->", out)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--storm", required=True); ap.add_argument("--landfall", required=True); ap.add_argument("--times", nargs="+", required=True)
    ap.add_argument("--model", default=""); ap.add_argument("--fed", default="the water level of this run at its 30 control points"); ap.add_argument("--out", required=True)
    a = ap.parse_args(); d = Path(a.dir); z = np.load(d / "fields.npz"); H = pd.read_csv(d / "hourly.csv"); S = pd.read_csv(d / "summary.csv"); lf = pd.Timestamp(a.landfall); heads, texts = [], []
    for tag in a.times:
        t = pd.Timestamp(tag); h = H[H.time_utc == t.strftime("%Y-%m-%d %H:%M")].iloc[0]; k = int(round((t - lf) / pd.Timedelta(hours=1)))
        heads.append(f"{t:%d %b %H} UTC\n" + ("at landfall" if k == 0 else f"landfall {'+' if k > 0 else '−'}{abs(k)} h"))
        texts.append(f"RMSE {h.rmse_m:.2f} m.  Deeper than 0.3 m:" + chr(10) + f"numerical model {h['above_0.3m_numerical_model_km2']:,.0f} km², mapping model {h['above_0.3m_mapping_model_km2']:,.0f} km², both {h['above_0.3m_both_km2']:,.0f} km²")
    tail = chr(10) + "The mapping model is fed with " + a.fed + (". " + a.model if a.model else "")
    figure(z, [t for t in a.times], heads, texts, f"{a.storm}: depth of water on land at four hours, numerical model and mapping model{tail}", a.out + "_hours.png")
    p = S[S.what == "largest depth of the window"].iloc[0]; e = S[S.what == "every hour of the window"].iloc[0]
    txt = (f"RMSE {p.rmse_m:.2f} m\nDeeper than 0.3 m: numerical {p['above_0.3m_numerical_model_km2']:,.0f} km², mapping {p['above_0.3m_mapping_model_km2']:,.0f} km², both {p['above_0.3m_both_km2']:,.0f} km²\n"
           + f"Deeper than 1 m: numerical {p['above_1.0m_numerical_model_km2']:,.0f} km², mapping {p['above_1.0m_mapping_model_km2']:,.0f} km², both {p['above_1.0m_both_km2']:,.0f} km²")
    figure(z, ["largest"], ["largest depth"], [txt], f"{a.storm}: largest depth of water on land within five days of the landfall, numerical model and mapping model{tail}", a.out + "_largest.png")
    print(f"every hour of the window: NSE {e.nse:.2f}, RMSE {e.rmse_m:.3f} m, {int(e.hours)} hours, {e.land_cells_with_a_model_km2:,.0f} km2 of {e.land_cells_of_the_prediction_area_km2:,.0f} km2")


if __name__ == "__main__":
    main()
