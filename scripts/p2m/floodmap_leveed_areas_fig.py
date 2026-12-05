"""Figure: the trial flood map with the leveed areas left empty and with the leveed areas drawn, 6 h ahead, for a forecast
of a day without a storm and for the replay of a forecast time of Hurricane Francine (same forecast, same program; only the
option --leveed of floodmap_cycle.py differs). Depth: largest of each 400 m block; water blocks in one flat colour.
Input : --areas JSON (per case the land deeper than 0.3 m outside and inside the leveed areas, counted on the 100 m cells of the
        maps: {"quiet": {"outside_km2": .., "inside_km2": ..}, "francine": {..}}), --fields NPZ (keys "<case> | with mask | depth", "<case> | without mask | depth", "... | water_level", leveed, lat, lon;
        made on sv7 from the floodmap.nc files of floodmap_trial/check_no_leveed_mask_v1)
Output: --out PNG
        --box W E S N (default: south-east Louisiana)
Usage : python scripts/p2m/floodmap_leveed_areas_fig.py --fields data/p2m_leveed_areas_check_v1/fields_400m_for_figure.npz --areas data/p2m_leveed_areas_check_v1/areas_deeper_than_0.3_m_100m_cells.json --out deliverables/35_floodmap/NAME.png
"""
from __future__ import annotations

import argparse
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6"]; BOUNDS = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0]; DRY, WATER, INK = "#f5f4f0", "#dfe6ee", "#1a1a1a"
CASES = (("quiet", "Day without a storm: forecast of 4 December 2026 18 UTC, 6 h ahead"), ("francine", "Hurricane Francine: replay of the forecast of 11 September 2024 18 UTC, 6 h ahead (2 h after landfall)"))
COLS = (("with mask", "No map inside the leveed areas"), ("without mask", "Leveed areas drawn"))
BOX = (-92.75, -88.75, 28.95, 30.65)
SHORT = {"quiet": "Day without a storm: forecast of 4 December 2026 18 UTC, 6 h ahead", "francine": "Hurricane Francine: forecast of 11 September 2024 18 UTC, 6 h ahead (2 h after landfall)"}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--fields", required=True); ap.add_argument("--areas", required=True); ap.add_argument("--box", nargs=4, type=float, default=list(BOX), help="west east south north"); ap.add_argument("--drawn-only", action="store_true", help="one row, the maps with the leveed areas drawn only"); ap.add_argument("--out", required=True); a = ap.parse_args(); AR = json.load(open(a.areas))
    z = np.load(a.fields); lat, lon, lev = z["lat"], z["lon"], z["leveed"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]; inl = lev >= 0.5
    plt.rcParams.update({"font.family": ["Times New Roman", "Nimbus Roman", "STIXGeneral"], "font.size": 11, "mathtext.fontset": "stix", "hatch.linewidth": 0.5, "hatch.color": "#8a8a8a"})
    cm = ListedColormap(DEPTH); cm.set_over("#0d3570"); norm = BoundaryNorm(BOUNDS, cm.N); cols = COLS[1:] if a.drawn_only else COLS; fig, axs = plt.subplots(1, 2, figsize=(14.4, 5.3)) if a.drawn_only else plt.subplots(2, 2, figsize=(14.4, 9.6)); H = fig.get_figheight()
    for r, (case, row_title) in enumerate(CASES):
        for c, (col, col_title) in enumerate(cols):
            ax = axs[r] if a.drawn_only else axs[r, c]; d = z[f"{case} | {col} | depth"]; w = z[f"{case} | {col} | water_level"]; ax.set_facecolor(DRY)
            ax.imshow(np.where(np.isfinite(w) & ~np.isfinite(d), 1.0, np.nan), extent=ext, origin="lower", cmap=ListedColormap([WATER]), aspect="auto", interpolation="nearest")
            im = ax.imshow(np.where(d > 0.1, d, np.nan), extent=ext, origin="lower", cmap=cm, norm=norm, aspect="auto", interpolation="nearest")
            if col == "with mask":
                ax.contourf(lon, lat, inl.astype(float), levels=[0.5, 1.5], colors="none", hatches=["////"])
            ax.contour(lon, lat, inl.astype(float), levels=[0.5], colors="#555555", linewidths=0.45)
            n_in, n_out = AR[case]["inside_km2"], AR[case]["outside_km2"]
            sub = f"deeper than 0.3 m: outside the leveed areas {n_out:,.0f} km$^2$" + (f", inside {n_in:,.0f} km$^2$" if col == "without mask" else ", inside no map")
            ax.set_title(SHORT[case] + f"\ndeeper than 0.3 m: outside the leveed areas {n_out:,.0f} km$^2$, inside {n_in:,.0f} km$^2$" if a.drawn_only else (row_title + "\n" if c == 0 else "\n") + f"{col_title}\n{sub}", fontsize=11.5, loc="left"); ax.set_xlim(a.box[0], a.box[1]); ax.set_ylim(a.box[2], a.box[3]); ax.set_aspect(1 / np.cos(np.deg2rad(29.8)))
            ax.tick_params(labelsize=9, length=2.5); ax.xaxis.set_major_formatter(lambda q, p: f"{-q:.0f}°W"); ax.yaxis.set_major_formatter(lambda q, p: f"{q:.1f}°N"); ax.set_xticks(range(int(np.ceil(a.box[0])), int(np.floor(a.box[1])) + 1))
    fig.subplots_adjust(left=0.05, right=0.99, top=1 - 0.75 / H, bottom=1.15 / H, wspace=0.08, hspace=0.3); cax = fig.add_axes([0.08, 0.5 / H, 0.4, 0.16 / H]); cb = fig.colorbar(im, cax=cax, orientation="horizontal", extend="max", ticks=BOUNDS)
    cb.set_label("depth on land (m), largest of each 400 m block; the areas in the titles are counted on the 100 m cells", fontsize=10)
    fig.legend(handles=[Patch(facecolor=DRY, edgecolor="#555555", linewidth=0.6, label="outline: leveed areas (National Levee Database)")] + ([] if a.drawn_only else [Patch(facecolor=DRY, edgecolor="#8a8a8a", hatch="////", linewidth=0.3, label="no map")]) + [Patch(facecolor=WATER, edgecolor="none", label="water (river, lakes, bays, sea)")],
               loc="lower right", bbox_to_anchor=(0.99, 0.2 / H), ncol=3, frameon=False, fontsize=10)
    fig.savefig(a.out, dpi=170); print("->", a.out)


if __name__ == "__main__":
    main()
