"""Figure of marsh_ground_correction.py: what each way of correcting the ground near the marsh gauges does, nine storms left out of
the fit in turn, every gauge corrected from the other gauges only.

Left: hourly RMSE of the depth of the map at the gauges. Right: share of the gauge-hours with water, observed (line) and on the map.
Input : --summary summary.txt of marsh_ground_correction.py (the table of the nine storms together is read from it)
Output: --out PNG
Usage : python marsh_ground_correction_fig.py --summary FILE --out FILE
"""
from __future__ import annotations

import argparse
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 12})
LABEL = {"ground of the grid (as in use)": "ground of\nthe grid\n(as in use)", "shifted by the difference at the gauges around": "grid, shifted by\nthe difference\nat the gauges", "half of the detail of the grid": "half of the\ndetail of\nthe grid",
         "surface between the surveyed gauges around": "surface\nbetween the\nsurveyed gauges", "surveyed surface where the grid is within reach of it, the grid elsewhere": "surveyed surface\nwhere the grid is\nwithin 0.5 m of it",
         "the gauge's own surveyed surface (perfect ground)": "the gauge's own\nsurveyed surface\n(perfect ground)"}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--summary", required=True); ap.add_argument("--out", required=True); a = ap.parse_args(); rows = []
    for ln in open(a.summary, encoding="utf-8").read().split("Francine (after")[0].splitlines():
        for k in LABEL:
            if ln.strip().startswith(k):
                v = [float(x) for x in re.findall(r"-?\d+\.\d+|-?\d+", ln.strip()[len(k):])]; rows.append((k, v[1], v[2], v[3]))      # hourly RMSE, observed share with water, map share with water
    assert len(rows) == len(LABEL), rows; fig, (ax, bx) = plt.subplots(1, 2, figsize=(14.5, 5.2)); x = range(len(rows)); col = ["#8a8a86"] + ["#2f6db5"] * (len(rows) - 2) + ["#c9c9c4"]
    ax.bar(x, [r[1] for r in rows], 0.62, color=col); bx.bar(x, [100 * r[3] for r in rows], 0.62, color=col); bx.axhline(100 * rows[0][2], color="black", lw=1, ls=(0, (5, 3))); bx.text(len(rows) - 0.55, 100 * rows[0][2] + 1.2, "observed", ha="right", fontsize=11)
    for r, xi in zip(rows, x):
        ax.text(xi, r[1] + 0.004, f"{r[1]:.2f}", ha="center", fontsize=11); bx.text(xi, 100 * r[3] - 5, f"{100 * r[3]:.0f}%", ha="center", fontsize=11, color="white" if xi < len(rows) - 1 else "black")
    for p, yl, ti in ((ax, "RMSE of the hourly depth (m)", "Error of the depth of the map at the marsh gauges"), (bx, "gauge-hours with water (%)", "How often the map has water where water was observed or not")):
        p.set_xticks(list(x)); p.set_xticklabels([LABEL[r[0]] for r in rows], fontsize=9.5); p.set_ylabel(yl); p.set_title(ti, loc="left", fontsize=12.5); p.spines[["top", "right"]].set_visible(False)
    bx.set_ylim(0, 90); fig.suptitle("Ground under the marsh half of the map: nine storms left out of the fit in turn; the cells of a gauge are corrected from the other gauges only", x=0.012, ha="left", fontsize=12.5)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(a.out, dpi=170); print("->", a.out)


if __name__ == "__main__":
    main()
