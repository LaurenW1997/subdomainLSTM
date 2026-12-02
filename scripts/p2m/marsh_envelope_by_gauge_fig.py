"""Figures of the envelope for every gauge (marsh_envelope_by_gauge.py, marsh_envelope_tradeoff.py).

1. --fields, --replay, --title-time, --out: three maps side by side for one replayed forecast time, 6 h ahead: the most likely
   depth, the level plus one margin for all gauges (0.9 quantile), the level plus the largest excess of each gauge (envelope).
2. --tradeoff CSV, --out-tradeoff PNG: what the depth added buys, one table for all gauges against a table for every gauge.
Usage : python marsh_envelope_by_gauge_fig.py --fields FILE --replay 20240911T18 --title-time "11 September 2024 18 UTC" --out FILE
        python marsh_envelope_by_gauge_fig.py --tradeoff FILE --out-tradeoff FILE
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "report"))
import floodmap_trial_figs as F  # noqa: E402

MARGIN = "margin of all gauges (0.9 quantile)"; ENV = "envelope of the gauge (largest excess in its own record)"
ALL = "one table for all gauges"; EACH = "a table for every gauge"; COL = {ALL: "#8a8a86", EACH: "#2f6db5"}


def tradeoff(src, out) -> None:
    plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 12}); t = pd.read_csv(src); fig, axs = plt.subplots(1, 3, figsize=(15.6, 5.0))
    for ax, (c, lab) in zip(axs, (("with_water_observed_under_upper", "Gauge-hours with water in which the observed\ndepth is not above the upper depth (%)"), ("core_under_upper", "Gauge-storms with more than 1.2 m observed whose\nlargest depth is not above the upper depth (%)"),
                                  ("dry_shown_wet_upper", "Gauge-hours without water\nshown with water (%)"))):
        for kind in (ALL, EACH):
            g = t[t.table == kind]; ax.plot(g.depth_added_with_water_m, 100 * g[c], "-o", color=COL[kind], lw=2, ms=6, mec="white", mew=1.2, label=kind)
            for x, y, q in zip(g.depth_added_with_water_m, 100 * g[c], g["quantile"]):
                ax.annotate("largest" if q >= 1 else f"{100 * q:g}%", (x, y), xytext=(0, 9 if kind == ALL else -15), textcoords="offset points", ha="center", fontsize=9.5, color=COL[kind])
        ax.set_xlabel("Depth added on average where there is water (m)"); ax.set_ylabel(lab); ax.set_xlim(0, 0.75); ax.set_ylim(30, 104); ax.spines[["top", "right"]].set_visible(False); ax.grid(color="#e4e4e0", lw=0.6); ax.set_axisbelow(True)
    axs[0].legend(frameon=False, loc="lower right", fontsize=11.5, title="excess taken from")
    fig.suptitle("Upper depth = fitted level plus an excess from the other storms: nine storms left out of the fit in turn, on the gauge's own surveyed surface.\nLabels: the quantile of observed minus fitted level that is added.", x=0.012, ha="left", fontsize=12.5)
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(out, dpi=170); print("->", out)


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("fields", "replay", "title-time", "out", "tradeoff", "out-tradeoff"):
        ap.add_argument(f"--{k}", default=None)
    a = ap.parse_args()
    if a.tradeoff:
        tradeoff(a.tradeoff, a.out_tradeoff)
    if a.fields:
        z = np.load(a.fields); c = np.load(F.DATA / "map_v3_map_coarse.npz"); assert z[f"{a.replay}_most likely"].shape == c["water_frac"].shape and np.abs(z["lat"] - c["lat"]).max() < 1e-3, "the fields are not on the grid of the figures"
        o = z[f"{a.replay}_observed"]; k = np.isfinite(o); out = Path(a.out); F.O = out.parent
        F.maps([(f"Most likely depth: forecast of {a.title_time}, 6 h ahead", z[f"{a.replay}_most likely"]), ("Level plus one margin for all gauges (90th percentile)", z[f"{a.replay}_{MARGIN}"]),
                ("Level plus the largest excess of each gauge (envelope)", z[f"{a.replay}_{ENV}"])], out.name, dots=(z["site_lon"][k], z["site_lat"][k], o[k]), width=18.6); print("->", out)


if __name__ == "__main__":
    main()
