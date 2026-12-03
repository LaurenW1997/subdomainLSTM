"""Flood map: the mapping model beside the numerical model over the whole model grid, land and water, cut at an isobath.

Columns: numerical model | mapping model (after Bao et al. 2025) | mapping model minus numerical model. On land the depth of
water (largest of each block of 400 m), on water the water level (mean of the block, above the level zero of the numerical model).
The ocean deeper than --isobath m is left out (white), the isobath is drawn as a line. Rows: the hours of --times
(<out>_hours.png); one row for the largest value within five days of the landfall (<out>_largest.png).
The numbers above the right panels are counted cell by cell (100 m) on the land cells that have a mapping model (hourly.csv,
summary.csv of p2m_maps_whole_domain.py).
Input : --dir DIR with fields.npz, hourly.csv, summary.csv; --grid grid_coarse_400m.npz (ocean_depth, ocean_model_share);
        --storm NAME; --landfall; --times TAG ...; --fed TEXT; --model TEXT; --isobath M
Output: --out PREFIX -> PREFIX_hours.png, PREFIX_largest.png
Usage : python p2m_maps_whole_domain_fig.py --dir DIR --grid FILE --storm "Hurricane Ida" --landfall 2021-08-29T17 --times 20210829T12 20210829T18 --isobath 200 --out PREFIX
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
SEQ = LinearSegmentedColormap.from_list("blue", ["#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]); LEV = LinearSegmentedColormap.from_list("green", ["#eef7f1", "#bfe5d2", "#6cc7a1", "#1baf7a", "#0f7a56", "#084a35"])
DIV = LinearSegmentedColormap.from_list("blue_red", ["#0d366b", "#3987e5", "#f0efec", "#e34948", "#6e1414"])
DRY, NOMODEL, SHOW, VMAX, L0, L1, ROW, GROUP = "#f1efe8", "#bdbdb9", 0.1, 2.0, -0.5, 2.5, 2.62, "land with a model, whole grid"


def panel(x, z, G, tag, kind, cut):
    lon, lat = z["lon"], z["lat"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; asp = 1 / np.cos(np.deg2rad(29.9)); kw = dict(origin="lower", extent=ext, aspect=asp, interpolation="nearest")
    land = z["land_share"] >= 0.5; sea = G["ocean_model_share"] > 0.5; keep = ~(sea & (G["ocean_depth"] > cut)) if cut else np.ones(land.shape, bool); water = ~land & keep; im = [None, None]
    dn, dm = (z[f"depth_numerical_all | {tag}"] if kind == "numerical" else z[f"depth_mapping | {tag}"]), z[f"depth_mapping | {tag}"]; ln, lm = z[f"level_numerical | {tag}"], z[f"level_mapping | {tag}"]
    x.imshow(np.where(land, 1.0, np.nan), cmap=ListedColormap([NOMODEL]), zorder=1, **kw)
    if kind == "difference":
        f = np.where(land, dm - z[f"depth_numerical | {tag}"], np.where(water, lm - ln, np.nan)); im[0] = x.imshow(f, cmap=DIV, vmin=-1, vmax=1, zorder=3, **kw)
    else:
        d = dn if kind == "numerical" else dm; lv = ln if kind == "numerical" else lm; ok = land & np.isfinite(d)
        x.imshow(np.where(ok, 1.0, np.nan), cmap=ListedColormap([DRY]), zorder=2, **kw); im[0] = x.imshow(np.where(ok & (d >= SHOW), d, np.nan), cmap=SEQ, vmin=SHOW, vmax=VMAX, zorder=3, **kw)
        x.imshow(np.where(water & (z["water_model_share"] > 0) & ~np.isfinite(lv), 1.0, np.nan), cmap=ListedColormap([DRY]), zorder=2, **kw)          # water cells that hold no water in this hour
        im[1] = x.imshow(np.where(water, lv, np.nan), cmap=LEV, vmin=L0, vmax=L1, zorder=3, **kw)
    if cut:
        x.contour(lon, lat, np.where(sea, G["ocean_depth"], 0.0), levels=[cut], colors="#333333", linewidths=0.7, zorder=4)
    x.set_xlim(lon[0], lon[-1]); x.set_ylim(lat[0], lat[-1]); x.tick_params(length=2.5, width=0.5, labelsize=8.5); return im


def figure(z, G, rows, heads, texts, title, out, cut):
    n = len(rows); H = ROW * n + 1.95; fig, ax = plt.subplots(n, 3, figsize=(15.5, H), squeeze=False)
    for r, tag in enumerate(rows):
        im = panel(ax[r, 0], z, G, tag, "numerical", cut); panel(ax[r, 1], z, G, tag, "mapping", cut); dm = panel(ax[r, 2], z, G, tag, "difference", cut)[0]; ax[r, 0].set_ylabel(heads[r], fontsize=10.5)
        for c, t in enumerate(("Numerical model", "Mapping model (P2M)", "Mapping model minus numerical model")):
            ax[r, c].set_title((t + "\n" if r == 0 else "") + (texts[r] if c == 2 else (" " if r == 0 else "")), fontsize=11.5 if r == 0 and c < 2 else 9.3, linespacing=1.35)
            if r < n - 1:
                ax[r, c].set_xticklabels([])
            if c:
                ax[r, c].set_yticklabels([])
    fig.subplots_adjust(left=0.05, right=0.985, top=1 - 1.05 / H, bottom=0.95 / H, wspace=0.05, hspace=0.16)
    p0, p1, p2 = ax[-1, 0].get_position(), ax[-1, 1].get_position(), ax[-1, 2].get_position(); y = 0.33 / H; hh = 0.13 / H; w = (p1.x1 - p0.x0 - 0.06) / 2
    for k, (m, lab, e) in enumerate(((im[0], "depth of water on land (m); pale: less than 0.1 m; grey: no mapping model", "max"), (im[1], "water level on water (m above the level zero of the numerical model); pale: no water", "both"))):
        cb = fig.colorbar(m, cax=fig.add_axes([p0.x0 + 0.01 + k * (w + 0.04), y, w, hh]), orientation="horizontal", extend=e); cb.set_label(lab, fontsize=9.3, labelpad=2); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)
    cb = fig.colorbar(dm, cax=fig.add_axes([p2.x0 + 0.03, y, p2.x1 - p2.x0 - 0.06, hh]), orientation="horizontal", extend="both"); cb.set_label("difference of depth (land) or level (water) (m)", fontsize=9.3, labelpad=2); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)
    fig.suptitle(title, fontsize=12, y=1 - 0.1 / H, va="top", linespacing=1.3); fig.savefig(out, dpi=170); plt.close(fig); print("->", out)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--grid", required=True); ap.add_argument("--storm", required=True); ap.add_argument("--landfall", required=True); ap.add_argument("--times", nargs="+", required=True)
    ap.add_argument("--model", default=""); ap.add_argument("--fed", default="the water level of this run at its 30 control points"); ap.add_argument("--isobath", type=float, default=0.0); ap.add_argument("--out", required=True)
    a = ap.parse_args(); d = Path(a.dir); z = np.load(d / "fields.npz"); G = np.load(a.grid); H = pd.read_csv(d / "hourly.csv"); S = pd.read_csv(d / "summary.csv"); lf = pd.Timestamp(a.landfall); heads, texts = [], []
    col = lambda name: f"{name} | {GROUP}"
    for tag in a.times:
        t = pd.Timestamp(tag); h = H[H.time_utc == t.strftime("%Y-%m-%d %H:%M")].iloc[0]; k = int(round((t - lf) / pd.Timedelta(hours=1)))
        heads.append(f"{t:%d %b %H} UTC\n" + ("at landfall" if k == 0 else f"landfall {'+' if k > 0 else '−'}{abs(k)} h"))
        texts.append(f"land: RMSE {h[col('rmse_m')]:.2f} m; deeper than 0.3 m: numerical {h[col('above_0.3m_numerical_model_km2')]:,.0f}, mapping {h[col('above_0.3m_mapping_model_km2')]:,.0f}, both {h[col('above_0.3m_both_km2')]:,.0f} km²")
    cut = f" The ocean deeper than {a.isobath:.0f} m is left out (line: the {a.isobath:.0f} m isobath)." if a.isobath else ""
    tail = "\nThe mapping model is fed with " + a.fed + (". " + a.model + "." if a.model else ".") + cut
    figure(z, G, list(a.times), heads, texts, f"{a.storm}: depth of water on land and water level on water at four hours, numerical model and mapping model{tail}", a.out + "_hours.png", a.isobath)
    L = S[S.region.str.startswith("land")]; w = L.with_a_model_km2.to_numpy(float); rm = float(np.sqrt((L.largest_rmse_m.fillna(0).to_numpy() ** 2 * w).sum() / w.sum())); sm = lambda c: float(L[c].fillna(0).sum())
    txt = (f"land: RMSE {rm:.2f} m; deeper than 0.3 m: numerical {sm('largest_above_0.3m_numerical_model_km2'):,.0f}, mapping {sm('largest_above_0.3m_mapping_model_km2'):,.0f}, both {sm('largest_above_0.3m_both_km2'):,.0f} km²\n"
           f"deeper than 1 m: numerical {sm('largest_above_1.0m_numerical_model_km2'):,.0f}, mapping {sm('largest_above_1.0m_mapping_model_km2'):,.0f}, both {sm('largest_above_1.0m_both_km2'):,.0f} km²")
    figure(z, G, ["largest"], ["largest value"], [txt], f"{a.storm}: largest depth on land and largest level on water within five days of the landfall, numerical model and mapping model{tail}", a.out + "_largest.png", a.isobath)


if __name__ == "__main__":
    main()
