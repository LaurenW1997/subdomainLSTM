"""Figure and table of marsh_more_inputs_storms.py and marsh_left_out_storms.py: what the added wind and rainfall terms change where the
surge is highest, and how the largest depth on the map relates to the observed one.

Left: per storm, mean error of the largest depth at the gauges where more than 1.2 m was observed, for the fit as in use, with the wind
field over the coast, and with all added terms. Right: the gauge-storms of all ten storms grouped by what the map says; for each group
the mean and the 10th to 90th percentile of what was observed. Both for the coefficients used with the forecasts, depth through the
grid step of the product.
Input : --storms storms.csv of marsh_more_inputs_storms.py, --sites sites.csv of marsh_left_out_storms.py
Output: --out PNG, --table CSV (the groups of the right panel, and the same with the groups made on the observed depth)
Usage : python marsh_more_inputs_fig.py --storms FILE --sites FILE --out FILE --table FILE
"""
from __future__ import annotations

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 12})
SET = "coefficients used with the forecasts (leads 1 to 6)"; KIND = "map: level of the 4 nearest marsh gauges minus the ground of the grid"
SHOW = {"as in use": ("as in use", "#8a8a86"), "+ wind field over the coast": ("with the wind field over the coast", "#2f6db5"), "+ longer wind memory + wind field + rainfall": ("with wind field, longer wind memory and rainfall", "#d9772b")}
BINS = [0, 0.5, 1.0, 1.5, 2.0, 9]


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("storms", "sites", "out", "table"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); t = pd.read_csv(a.storms); t = t[(t.coefficients == SET) & (t.depth_from == KIND) & (t.core_gauges > 0)]; s = pd.read_csv(a.sites); s = s[(s.coefficients == SET) & (s.depth_from == KIND)]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(14, 5.4), gridspec_kw={"width_ratios": [1.25, 1]}); storms = list(dict.fromkeys(t.storm)); x = np.arange(len(storms)); w = 0.26
    for j, (k, (lab, c)) in enumerate(SHOW.items()):
        g = t[t.added == k].set_index("storm").reindex(storms); ax.bar(x + (j - 1) * w, g.core_mean_error_m, w * 0.92, color=c, label=lab)
    n = t[t.added == "as in use"].set_index("storm").reindex(storms).core_gauges.astype(int)
    ax.set_xticks(x); ax.set_xticklabels([f"{k.split(' (')[0].replace(' ', chr(10))}\n{n[k]} gauges" for k in storms], fontsize=11); ax.axhline(0, color="black", lw=0.8); ax.set_ylabel("mean error of the largest depth (m)")
    ax.set_title("Where more than 1.2 m was observed: the map is low, a little less with the wind field", loc="left", fontsize=12.5); ax.legend(frameon=False, loc="lower left"); ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#e4e4e0", lw=0.6); ax.set_axisbelow(True)

    rows = []
    for by, other, name in (("largest_depth_m", "observed_largest_depth_m", "grouped by the map"), ("observed_largest_depth_m", "largest_depth_m", "grouped by the observation")):
        for lo, hi in zip(BINS[:-1], BINS[1:]):
            g = s[(s[by] >= lo) & (s[by] < hi)]
            rows.append({"groups": name, "from_m": lo, "to_m": hi, "gauge_storms": len(g), "mean_of_the_group_variable_m": g[by].mean(), "mean_of_the_other_m": g[other].mean(), "p10_of_the_other_m": g[other].quantile(0.1), "p90_of_the_other_m": g[other].quantile(0.9),
                         "mean_error_map_minus_observed_m": (g.largest_depth_m - g.observed_largest_depth_m).mean()})
    r = pd.DataFrame(rows); r.to_csv(a.table, index=False); m = r[r.groups == "grouped by the map"].reset_index(drop=True); top = 3.0
    bx.plot([0, top], [0, top], color="#8a8a86", lw=0.8)
    for _, q in m.iterrows():
        bx.plot([q.mean_of_the_group_variable_m] * 2, [q.p10_of_the_other_m, q.p90_of_the_other_m], color="#2f6db5", lw=2); bx.plot(q.mean_of_the_group_variable_m, q.mean_of_the_other_m, "o", color="#2f6db5", ms=8, mec="white", mew=1.5)
        bx.annotate(f"{int(q.gauge_storms)}", (q.mean_of_the_group_variable_m, q.p90_of_the_other_m), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=10.5)
    bx.set_xlim(0, top); bx.set_ylim(0, top); bx.set_aspect("equal"); bx.set_xlabel("largest depth on the map (m), mean of the group"); bx.set_ylabel("observed largest depth (m)"); bx.spines[["top", "right"]].set_visible(False)
    bx.set_title("When the map says so much, what was observed\n(dot: mean; bar: 10th to 90th percentile;\nnumber: gauge-storms)", loc="left", fontsize=12.5)
    fig.suptitle("Marsh half of the flood map, ten storms (nine left out of the fit in turn, and Francine), observed levels of the real-time gauges as inputs", x=0.012, ha="left", fontsize=12.5)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(a.out, dpi=170); print(r.round(2).to_string(index=False)); print("->", a.out, a.table)


if __name__ == "__main__":
    main()
