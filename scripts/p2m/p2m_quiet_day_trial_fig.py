"""Figure of the quiet-day trial (p2m_quiet_day_trial.py): depth on the land of the mapping model on a day without a storm,
one panel per variant (--show: names as in fields_400m.npz, --titles), the area the control points surround outlined, and under
every panel the area deeper than 0.3 m inside and outside it (from quiet_days.csv, the first case).
Input : --dir DIR (fields_400m.npz, quiet_days.csv)
Output: --out PNG
Usage : python scripts/p2m/p2m_quiet_day_trial_fig.py --dir data/p2m_quiet_day_trial_v1/results_v2 --show "..." --titles "..." --out deliverables/35_floodmap/NAME.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--show", nargs="+", required=True); ap.add_argument("--titles", nargs="+", required=True); ap.add_argument("--suptitle", default=""); ap.add_argument("--cols", type=int, default=2); ap.add_argument("--out", required=True)
    a = ap.parse_args(); assert len(a.show) == len(a.titles); d = Path(a.dir); z = np.load(d / "fields_400m.npz", allow_pickle=True); names = [str(x) for x in z["names"]]; Q = pd.read_csv(d / "quiet_days.csv"); case = Q.valid_utc.iloc[0]; Q = Q[Q.valid_utc == case]
    lat, lon, hull = z["lat"], z["lon"], z["hull"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]
    plt.rcParams.update({"font.family": ["Times New Roman", "Nimbus Roman", "STIXGeneral"], "font.size": 11, "mathtext.fontset": "stix"})
    bounds = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0]; cm = ListedColormap(["#deebf7", "#bdd7ee", "#8fbce6", "#5a9bdc", "#2f78c9", "#1d4f9c"]); cm.set_over("#0d2c63"); norm = BoundaryNorm(bounds, cm.N)
    n = len(a.show); nc = a.cols; nr = -(-n // nc); fig, axs = plt.subplots(nr, nc, figsize=(7.2 * nc, 3.9 * nr + 1.2), squeeze=False)
    for ax, key, title in zip(axs.ravel(), a.show, a.titles):
        f = z["fields"][names.index(key)]; ax.set_facecolor("#f3f2ee"); im = ax.imshow(np.where(f > 0.1, f, np.nan), extent=ext, origin="lower", cmap=cm, norm=norm, aspect="auto", interpolation="nearest")
        ax.contour(lon, lat, hull, levels=[0.5], colors="#444444", linewidths=0.7); nm, vn = key.split(" | "); r = Q[(Q.mapping_model == nm) & (Q.inputs == vn)].iloc[0]
        ax.set_title(f"{title}\ndeeper than 0.3 m: inside the outline {r['inside_deeper_than_0.3_m_km2']:,.0f} km$^2$, outside {r['outside_deeper_than_0.3_m_km2']:,.0f} km$^2$", fontsize=11, loc="left")
        ax.set_aspect(1 / np.cos(np.deg2rad(29.9))); ax.tick_params(labelsize=9, length=2.5); ax.xaxis.set_major_formatter(lambda q, p: f"{-q:.0f}°W"); ax.yaxis.set_major_formatter(lambda q, p: f"{q:.1f}°N")
    for ax in axs.ravel()[n:]:
        ax.set_visible(False)
    H = fig.get_figheight()      # margins in inches, so that one row of panels keeps its titles and the label of the colour bar
    fig.subplots_adjust(left=0.05, right=0.99, top=1 - (0.9 if a.suptitle else 0.45) / H, bottom=1.17 / H, wspace=0.1, hspace=0.32); cax = fig.add_axes([0.3, 0.45 / H, 0.4, 0.16 / H]); cb = fig.colorbar(im, cax=cax, orientation="horizontal", extend="max", ticks=bounds); cb.set_label("depth on the land of the mapping model (m), largest of each 400 m block; outline: the area the control points surround", fontsize=10)
    if a.suptitle:
        fig.suptitle(a.suptitle, fontsize=12.5, x=0.05, ha="left")
    fig.savefig(a.out, dpi=170); print("->", a.out)


if __name__ == "__main__":
    main()
