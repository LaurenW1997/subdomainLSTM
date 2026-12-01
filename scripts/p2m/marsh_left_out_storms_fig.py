"""Figure of marsh_left_out_storms.py: largest depth of the storm at the marsh gauges, map against observed, one panel per storm.

The map is the marsh half of the product with the coefficients used with the forecasts (leads 1 to 6), each storm left out of the
fit (Francine: after the training years), observed levels of the real-time gauges as inputs.
Input : --sites sites.csv and --storms storms.csv of marsh_left_out_storms.py
Output: --out PNG
Usage : python marsh_left_out_storms_fig.py --sites FILE --storms FILE --out FILE
"""
from __future__ import annotations

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 12})
SET = "coefficients used with the forecasts (leads 1 to 6)"; KIND = "map: level of the 4 nearest marsh gauges minus the ground of the grid"


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("sites", "storms", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); s = pd.read_csv(a.sites); t = pd.read_csv(a.storms); s = s[(s.coefficients == SET) & (s.depth_from == KIND)]; t = t[(t.coefficients == SET) & (t.depth_from == KIND)].set_index("storm")
    storms = list(t.index); fig, axs = plt.subplots(2, 5, figsize=(15, 7.6), sharex=True, sharey=True); top = 3.0
    for ax, k in zip(axs.ravel(), storms):
        g = s[s.storm == k]; r = t.loc[k]; ax.plot([0, top], [0, top], color="#8a8a86", lw=0.8); ax.axvline(1.2, color="#c9c9c4", lw=0.8, ls=(0, (4, 3)))
        ax.scatter(g.observed_largest_depth_m, g.largest_depth_m, s=13, color="#2f6db5", edgecolor="white", linewidth=0.3, alpha=0.9)
        ax.set_title(k.split(" (")[0], loc="left", fontsize=12.5); note = "after the training years" if "Francine" in k else "left out of the fit"
        ax.text(0.04, 0.96, f"{note}\n{int(r.marsh_gauges)} gauges\nRMSE {r.largest_depth_rmse_m:.2f} m\nmean error {r.largest_depth_mean_error_m:+.2f} m", transform=ax.transAxes, va="top", fontsize=11)
        ax.set_xlim(0, top); ax.set_ylim(0, top); ax.set_aspect("equal"); ax.spines[["top", "right"]].set_visible(False)
    for ax in axs[1]:
        ax.set_xlabel("observed largest depth (m)")
    for ax in axs[:, 0]:
        ax.set_ylabel("largest depth on the map (m)")
    fig.suptitle("Largest water depth of each storm at the marsh gauges: map against observed. Each storm is left out of the fit; observed levels of the real-time gauges as inputs.\n"
                 "Dashed line: 1.2 m observed, the core of the surge", x=0.012, ha="left", fontsize=12.5)
    fig.tight_layout(rect=(0, 0, 1, 0.93), h_pad=2.2); fig.savefig(a.out, dpi=170); print("->", a.out)


if __name__ == "__main__":
    main()
