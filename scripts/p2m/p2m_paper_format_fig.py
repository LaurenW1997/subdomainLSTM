"""Flood map: figures and table of the mapping model against the numerical model, laid out as in Bao et al. (2025).

From the output of p2m_paper_format.py:
  <out>_peak_maps.png         as the paper's Fig. 3: peak of the numerical model on top, below it the mapping model for every input
                              series (the lead times 1 to 6 h). On land the peak depth of water, on water the peak water level.
  <out>_peak_differences.png  as the paper's Fig. 4: mapping model minus numerical model for every input series, with the colour scale
                              of that figure (+-1.5 m, pale); --difference-scale darker writes <out>_peak_differences_darker_scale.png
  <out>_peak_maps_and_difference.png   with one input series only (Hurricane Ida: observed levels): numerical model, mapping model
                              and their difference in one row, in place of the two figures above
  <out>_table.png, .csv       as the paper's Table 1: NSE, RMSE, averaged flood peak, flooded area above 0.1 ... 3.0 m; one block
                              for the entire area (land and water, as the paper) and one for the land alone
The ocean deeper than --isobath m is left out (white); with --grid the isobath is drawn as a line.
Input : --dir DIR (fields.npz, metrics.csv); --grid grid_coarse_400m.npz (ocean_depth, ocean_model_share; same blocks as fields.npz);
        --storm NAME; --columns NAME ... (input series to show, default all); --fed TEXT; --land-note TEXT; --cells 'cells with a mapping model' (default: the
        cells without one, low flood risk in the paper, are left out of the table as the paper leaves them out of its mapping model) | 'all cells'
Output: --out PREFIX
Usage : python p2m_paper_format_fig.py --dir DIR --grid FILE --storm "Hurricane Francine (2024)" --isobath 200 --out PREFIX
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
DRY, NOMODEL, SHOW, VMAX, L0, L1, DMAX = "#f1efe8", "#bdbdb9", 0.1, 2.0, -0.5, 2.5, 1.0
ABC = "abcdefghijklmnop"; THR = (0.1, 0.5, 1.0, 1.5, 2.0, 3.0)
WORDS = {"nomodel": " or, in the mapping model, no model (low flood risk)", "nomodel2": "\nor, in the mapping model, no model (low flood risk)", "level": "peak water level on water (m above the level zero of the numerical model)", "column": "P2M"}   # wording, changed by --product


def panel(x, z, G, name, kind, cut, lim):
    lon, lat = z["lon"], z["lat"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; kw = dict(origin="lower", extent=ext, aspect=1 / np.cos(np.deg2rad(29.9)), interpolation="nearest")
    cell = (z["cell_share"] > 0) & (z["area_share"] >= 0.5); land = (z["land_share"] >= 0.5) & cell; water = ~(z["land_share"] >= 0.5) & cell; im = [None, None]
    x.imshow(np.where(land, 1.0, np.nan), cmap=ListedColormap([NOMODEL or ("#ffffff" if kind == "difference" else DRY)]), zorder=1, **kw)
    if kind == "difference":
        im[0] = x.imshow(np.where(cell, z[f"difference | {name}"], np.nan), cmap=DIV, vmin=-DMAX, vmax=DMAX, zorder=3, **kw)
    else:
        d = z["depth | numerical model, all land" if name == "numerical model" else f"depth | {name}"]; lv = z["level | numerical model, all water"] if name == "numerical model" and "level | numerical model, all water" in z else z[f"level | {name}"]; ok = land & np.isfinite(d)
        x.imshow(np.where(ok, 1.0, np.nan), cmap=ListedColormap([DRY]), zorder=2, **kw); im[0] = x.imshow(np.where(ok & (d >= SHOW), d, np.nan), cmap=SEQ, vmin=SHOW, vmax=VMAX, zorder=3, **kw)
        x.imshow(np.where(water & (z["water_model_share"] > 0) & ~np.isfinite(lv), 1.0, np.nan), cmap=ListedColormap([DRY]), zorder=2, **kw); im[1] = x.imshow(np.where(water, lv, np.nan), cmap=LEV, vmin=L0, vmax=L1, zorder=3, **kw)
    if cut and G is not None:
        x.contour(lon, lat, np.where(G["ocean_model_share"] > 0.5, G["ocean_depth"], 0.0), levels=[cut], colors="#333333", linewidths=0.7, zorder=4)
    x.set_xlim(*lim[:2]); x.set_ylim(*lim[2:]); x.tick_params(length=2.5, width=0.5, labelsize=8.5); return im


def bars(fig, items, y, hh, x0, x1):
    w = (x1 - x0 - 0.05 * (len(items) - 1)) / len(items)
    for k, (m, lab, e) in enumerate(items):
        cb = fig.colorbar(m, cax=fig.add_axes([x0 + k * (w + 0.05), y, w, hh]), orientation="horizontal", extend=e); cb.set_label(lab, fontsize=9.3, labelpad=2); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)


def maps(z, G, cols, title, out, cut, lim, word):
    n = len(cols); nr = int(np.ceil(n / 3)); asp = (lim[3] - lim[2]) / ((lim[1] - lim[0]) * np.cos(np.deg2rad(29.9))); pw = 4.75; ph = pw * asp; H = (nr + 1) * (ph + 0.42) + 1.95
    fig = plt.figure(figsize=(15.5, H)); gs = fig.add_gridspec(nr + 1, 3, left=0.045, right=0.985, top=1 - 1.15 / H, bottom=0.95 / H, wspace=0.07, hspace=0.42 / ph)
    x = fig.add_subplot(gs[0, 1]); im = panel(x, z, G, "numerical model", "numerical", cut, lim); x.set_title(f"(a) {WORDS.get('numerical_title', 'Numerical model')}")
    for k, name in enumerate(cols):
        x = fig.add_subplot(gs[1 + k // 3, k % 3]); panel(x, z, G, name, "mapping", cut, lim); x.set_title(f"({ABC[k + 1]}) {name} {word}" if word else f"({ABC[k + 1]}) {name}")
        if k % 3:
            x.set_yticklabels([])
    bars(fig, [(im[0], "peak depth of water on land (m); pale: less than 0.1 m" + ("; grey: no mapping model" if NOMODEL else WORDS["nomodel"]), "max"), (im[1], WORDS["level"], "both")], 0.36 / H, 0.13 / H, 0.12, 0.88)
    fig.suptitle(title, fontsize=12, y=1 - 0.1 / H, va="top", linespacing=1.3); fig.savefig(out, dpi=170); plt.close(fig); print("->", out)


def differences(z, G, cols, title, out, cut, lim, word, paper=True):
    n = len(cols); nr = int(np.ceil(n / 3)); asp = (lim[3] - lim[2]) / ((lim[1] - lim[0]) * np.cos(np.deg2rad(29.9))); pw = 4.75; ph = pw * asp; H = nr * (ph + 0.42) + 1.95
    fig = plt.figure(figsize=(15.5, H)); gs = fig.add_gridspec(nr, 3, left=0.045, right=0.985, top=1 - 1.15 / H, bottom=0.95 / H, wspace=0.07, hspace=0.42 / ph)
    for k, name in enumerate(cols):
        x = fig.add_subplot(gs[k // 3, k % 3]); im = panel(x, z, G, name, "difference", cut, lim); x.set_title(f"({ABC[k]}) {name} {word} − numerical model" if word else f"({ABC[k]}) {name} − numerical model")
        if k % 3:
            x.set_yticklabels([])
    bars(fig, [(im[0], "difference of the peak (m): depth on land, level on water" + ("; grey: land without a mapping model" if NOMODEL else "") + ("; colour scale as in Fig. 4 of Bao et al. (2025)" if paper else ""), "both")], 0.36 / H, 0.13 / H, 0.3, 0.7)
    fig.suptitle(title, fontsize=12, y=1 - 0.1 / H, va="top", linespacing=1.3); fig.savefig(out, dpi=170); plt.close(fig); print("->", out)


def single(z, G, name, title, out, cut, lim, paper=True):
    """One input series only: numerical model | mapping model | difference, in one row."""
    asp = (lim[3] - lim[2]) / ((lim[1] - lim[0]) * np.cos(np.deg2rad(29.9))); pw = 4.75; ph = pw * asp; H = ph + 0.42 + 2.1
    fig = plt.figure(figsize=(15.5, H)); gs = fig.add_gridspec(1, 3, left=0.045, right=0.985, top=1 - 1.15 / H, bottom=1.1 / H, wspace=0.07); ax = [fig.add_subplot(gs[0, k]) for k in range(3)]
    im = panel(ax[0], z, G, "numerical model", "numerical", cut, lim); panel(ax[1], z, G, name, "mapping", cut, lim); dm = panel(ax[2], z, G, name, "difference", cut, lim)[0]
    for k, t in enumerate(("(a) Numerical model", f"(b) Mapping model (P2M) {name}", "(c) Mapping model − numerical model")):
        ax[k].set_title(t)
        if k:
            ax[k].set_yticklabels([])
    p0, p1, p2 = (x.get_position() for x in ax); y, hh = 0.5 / H, 0.13 / H
    bars(fig, [(im[0], "peak depth of water on land (m); pale: less than 0.1 m" + ("\ngrey: no mapping model" if NOMODEL else "\nor, in the mapping model, no model (low flood risk)"), "max")], y, hh, p0.x0 + 0.02, p0.x1 - 0.02)
    bars(fig, [(im[1], "peak water level on water\n(m above the level zero of the numerical model)", "both")], y, hh, p1.x0 + 0.02, p1.x1 - 0.02)
    bars(fig, [(dm, "difference of the peak (m): depth on land, level on water" + ("\ncolour scale as in Fig. 4 of Bao et al. (2025)" if paper else ""), "both")], y, hh, p2.x0 + 0.02, p2.x1 - 0.02)
    fig.suptitle(title, fontsize=12, y=1 - 0.1 / H, va="top", linespacing=1.3); fig.savefig(out, dpi=170); plt.close(fig); print("->", out)


def table(M, cols, groups, cells, title, note, out):
    rows = []; F = {"NSE": ("nse", "{:.2f}"), "RMSE (m)": ("rmse_m", "{:.2f}"), "Averaged flood peak (m)": (None, "{:.2f}")}
    for g in groups:
        S = M[(M.group == g) & (M.cells == cells)].set_index("input")
        if S.empty:
            continue
        rows.append([g[0].upper() + g[1:] + f" ({S.area_km2.iloc[0]:,.0f} km²)"] + [""] * (len(cols) + 1))
        for lab, (c, f) in F.items():
            rows.append(["  " + lab, "–" if c else f.format(S.averaged_flood_peak_numerical_model_m.iloc[0])] + [f.format(S.loc[n, c or "averaged_flood_peak_mapping_model_m"]) for n in cols])
        rows.append(["  Flooded area for flood depths exceeding a threshold (km²)"] + [""] * (len(cols) + 1))
        for th in THR:
            rows.append([f"      > {th:.1f} m", f"{S[f'above_{th}m_numerical_model_km2'].iloc[0]:,.0f}"] + [f"{S.loc[n, f'above_{th}m_mapping_model_km2']:,.0f}" for n in cols])
    head = ["", "Numerical model"] + [f"{WORDS['column']} {n}" for n in cols]; pd.DataFrame(rows, columns=head).to_csv(out + "_table.csv", index=False, encoding="utf-8-sig")
    nrow = len(rows); H = 0.27 * (nrow + 1) + 1.35; cw = max(1.25, 6.2 / (len(cols) + 1)); W = 4.6 + cw * (len(cols) + 1); fig = plt.figure(figsize=(W, H)); x = fig.add_axes([0, 0, 1, 1]); x.axis("off"); x.set_xlim(0, W); x.set_ylim(0, H)
    xs = [0.25] + [4.6 + cw * (k + 0.5) for k in range(len(cols) + 1)]; y0 = H - 0.75
    x.text(0.25, H - 0.2, title, fontsize=11.5, va="top", linespacing=1.3); x.plot([0.2, W - 0.2], [y0 + 0.2] * 2, color="k", lw=0.9)
    for k, t in enumerate(head):
        x.text(xs[k], y0, t, ha="left" if k == 0 else "center", va="center", fontsize=10.5)
    x.plot([0.2, W - 0.2], [y0 - 0.17] * 2, color="k", lw=0.6)
    for r, row in enumerate(rows):
        y = y0 - 0.27 * (r + 1) - 0.05; bold = row[1] == "" and not row[0].startswith("  ")
        if bold and r:
            x.plot([0.2, W - 0.2], [y + 0.16] * 2, color="k", lw=0.4)
        for k, t in enumerate(row):
            x.text(xs[k], y, t, ha="left" if k == 0 else "center", va="center", fontsize=10.5, fontweight="bold" if bold else "normal")
    yb = y0 - 0.27 * (nrow + 1) + 0.03; x.plot([0.2, W - 0.2], [yb] * 2, color="k", lw=0.9); x.text(0.25, yb - 0.08, note, fontsize=8.8, va="top", linespacing=1.3)
    fig.savefig(out + "_table.png", dpi=200); plt.close(fig); print("->", out + "_table.png")


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--grid"); ap.add_argument("--storm", required=True); ap.add_argument("--columns", nargs="+"); ap.add_argument("--word", default="prediction")
    ap.add_argument("--fed", default="the forecasts of the water-level model (LSTM) at the 30 control points"); ap.add_argument("--area", default="the whole grid of the numerical model"); ap.add_argument("--isobath", type=float, default=0.0)
    ap.add_argument("--difference-scale", choices=["paper", "darker"], default="paper", help="paper (default, decided by the author of the grid, 3 December 2026): the scale of the paper's Fig. 4 (+-1.5 m, pale blue - white - pale red); darker: +-1 m, dark colours")
    ap.add_argument("--no-model", choices=["dry", "grey"], default="dry", help="land without a mapping model (never or hardly flooded in the training runs; low flood risk in the paper): drawn as dry, as the paper does (default), or in grey")
    ap.add_argument("--land-note", default="Land: cells that stay dry in the run without a hurricane.", help="how 'land' is defined, for the note under the table")
    ap.add_argument("--cells", default="cells with a mapping model"); ap.add_argument("--groups", nargs="+", default=["entire area (land and water)", "land"]); ap.add_argument("--out", required=True)
    ap.add_argument("--product", help="the columns are the maps of the flood map product (floodmap_product_paper_format.py), not the mapping model alone: this text says what the product is made of")
    ap.add_argument("--numerical-level", default="its own level zero", help="the level zero of the numerical model, for the label of the colour scale of the water level (product); an empty text leaves it out of the label"); ap.add_argument("--numerical-title", default="Numerical model", help="title of the panel of the numerical model (product)")
    ap.add_argument("--numerical-note", default="the numerical model has its own level zero", help="what is said of the level zero of the numerical model under the table of a product (floodmap_product_paper_format.py --numerical-add)")
    ap.add_argument("--peak-note", default="peak = largest depth within five days of the landfall", help="how the peak is taken, for the note under the table")
    a = ap.parse_args(); d = Path(a.dir); global DIV, DMAX, NOMODEL
    if a.difference_scale == "paper":
        DIV, DMAX = LinearSegmentedColormap.from_list("paper", ["#7f7fff", "#ffffff", "#e0606a"]), 1.5
    if a.no_model == "dry":
        NOMODEL = None
    z = np.load(d / "fields.npz"); G = np.load(a.grid) if a.grid else None; M = pd.read_csv(d / "metrics.csv"); cols = a.columns or [str(n) for n in z["names"]]
    lon, lat = z["lon"], z["lat"]; c = (z["cell_share"] > 0) & (z["area_share"] >= 0.5); jj, ii = np.where(c); mx, my = 0.02 * (lon[ii.max()] - lon[ii.min()]), 0.03 * (lat[jj.max()] - lat[jj.min()])
    lim = (max(lon[ii.min()] - mx, lon[0]), min(lon[ii.max()] + mx, lon[-1]), max(lat[jj.min()] - my, lat[0]), min(lat[jj.max()] + my, lat[-1]))
    cut = f" The ocean deeper than {a.isobath:.0f} m is left out (line: the {a.isobath:.0f} m isobath)." if a.isobath and G is not None and (G["ocean_depth"][c] > a.isobath - 1).any() else ""
    tail = f"\nThe mapping model (P2M, after Bao et al. 2025) is fed with {a.fed}.\nArea: {a.area}.{cut}"; other = "mapping model"
    if a.product:
        tail = f"\nFlood map product: {a.product}, fed with {a.fed}.\nArea: {a.area}.{cut}"; other = "flood map product"
        WORDS.update(nomodel=" or no map", nomodel2="\nor no map", level="peak water level on water (m; product: NAVD88, tied to the gauges" + (f"; numerical model: {a.numerical_level}" if a.numerical_level else "") + ")", column="Product", numerical_title=a.numerical_title)
    if len(cols) == 1:
        single(z, G, cols[0], f"{a.storm}: peak depth of water on land and peak water level on water, numerical model and {other}{tail}", a.out + ("_peak_maps_and_difference.png" if a.difference_scale == "paper" else "_peak_maps_and_difference_darker_scale.png"), a.isobath if cut else 0, lim, a.difference_scale == "paper")
    else:
      maps(z, G, cols, f"{a.storm}: peak depth of water on land and peak water level on water, numerical model and {other}{tail}", a.out + "_peak_maps.png", a.isobath if cut else 0, lim, a.word)
      differences(z, G, cols, f"{a.storm}: difference of the peak, {other} minus numerical model{tail}", a.out + ("_peak_differences.png" if a.difference_scale == "paper" else "_peak_differences_darker_scale.png"), a.isobath if cut else 0, lim, a.word, a.difference_scale == "paper")
    lead = ""; hours = int(M.hours.iloc[0]); what = "a cell without a mapping model counts as dry in the mapping model" if a.cells == "all cells" else "the cells without a mapping model (low flood risk, as in the paper) are left out"
    if a.product:
        what = "a cell without a map counts as dry in the product" if a.cells == "all cells" else "the cells where the product has no map are left out"
        nn = a.numerical_note; lead = f"Flood map product: {a.product}. On water its level is tied to the gauges (NAVD88)" + (f"; {nn}.\n" if len(nn) < 60 else f".\n{nn[0].upper()}{nn[1:]}.\n")
    note = (lead + f"NSE and RMSE: of the peak depth, cell by cell (100 m), {a.peak_note} ({hours} hours); {what}.\n"
            f"{a.land_note} Water: depth of water, so the deep cells of the sea and the river lift NSE of the entire area.")
    table(M, cols, a.groups, a.cells, (f"{a.storm}: numerical model and flood map product fed with {a.fed}.\nArea: {a.area}." if a.product else f"{a.storm}: numerical model and mapping model (P2M) fed with {a.fed}.\nArea: {a.area}.") + (f" The ocean deeper than {a.isobath:.0f} m is left out." if cut else ""), note, a.out)


if __name__ == "__main__":
    main()
