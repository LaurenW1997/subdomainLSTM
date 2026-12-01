"""Figure: does the depth that could be reached keep its promise on the map? Per storm, the share of gauge-hours with water in
which the observed depth is not above the upper map, with the ground of the grid, with the ground corrected from the surveyed
gauges (every gauge corrected from the other gauges only) and on the gauge's own surveyed surface (the level alone).
The margin of the upper level is the 0.9 quantile of the error of the level, so 90% is what it is built for.

Input : --storms storms.csv of marsh_ground_correction.py (with the upper columns)
Output: --out PNG
Usage : python marsh_upper_coverage_fig.py --storms FILE --out FILE
"""
from __future__ import annotations

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 12})
GRID = "ground of the grid (as in use)"; PASS = "surveyed surface within 0.3 m of it, passing to the grid by 0.7 m"; OWN = "the gauge's own surveyed surface (perfect ground)"; COL = "with_water_observed_under_upper"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--storms", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    t = pd.read_csv(a.storms); names = list(t[t.ground == GRID].storm); g = lambda w, c=COL: 100 * t[t.ground == w].set_index("storm")[c].reindex(names).to_numpy(); x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(13.5, 5.4)); ax.axhline(90, color="#444444", lw=1, ls=(0, (5, 4)), zorder=1); ax.text(len(names) - 0.45, 91, "built for: 90%", ha="right", va="bottom", fontsize=11, color="#444444")
    ax.vlines(x, g(GRID), g(OWN), color="#c9c9c4", lw=2, zorder=1)
    ax.scatter(x, g(GRID), s=64, color="#8a8a86", zorder=3, label="map with the ground of the grid")
    ax.scatter(x, g(PASS), s=64, color="#2f6db5", zorder=3, label="map with the ground corrected from the surveyed gauges (every gauge corrected from the others)")
    ax.scatter(x, g(OWN), s=44, facecolor="white", edgecolor="#1a1a1a", linewidth=1.4, zorder=3, label="on the gauge's own surveyed surface (the level alone, no map)")
    ax.set_xticks(x); ax.set_xticklabels([n.replace(" (after the training years, nothing left out)", "\n(not in the fit)").replace(" 20", "\n20") for n in names]); ax.set_ylim(40, 100); ax.set_ylabel("Gauge-hours with water in which the observed depth\nis not above the depth that could be reached (%)")
    ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#e4e4e0", lw=0.6); ax.set_axisbelow(True); ax.legend(frameon=False, loc="lower left", fontsize=11)
    ax.set_title("The depth that could be reached, ten storms: nine left out of the fit in turn, and Francine", loc="left", fontsize=12.5)
    fig.tight_layout(); fig.savefig(a.out, dpi=170); print(pd.DataFrame({"grid": g(GRID), "corrected": g(PASS), "own": g(OWN)}, index=names).round(0).to_string()); print("->", a.out)


if __name__ == "__main__":
    main()
