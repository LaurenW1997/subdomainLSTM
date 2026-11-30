"""Flood map: does a mapping model trained on Hurricane Ida carry over to Hurricane Francine once control points are added in the
gap on the Terrebonne coast? Scores by region, and the reason seen at one added control point.

1. Every variant of control points (p2m_extra_control_points.py; fitted on the eleven Ida runs) is fed the control-point levels of
   the Francine hindcast; its largest depth at the marsh gauges (CRMS) is set against that of the hindcast itself, by region.
2. The relation the mapping would have to learn, at the added cell of Caillou Lake: depth on the marsh of the Terrebonne coast
   (median over its gauges) against the level of the numerical model at that cell (above its median of the first 72 h), hour by
   hour, in the Ida hindcast and in the Francine hindcast; a straight line fitted on the Ida hours, used on Francine.
Input : --run francine_run_at_marsh_gauges.npz, --variants NAME=sites.npz ... (`p2m_paper.py apply --cells`), --levels levels.npz (positions),
        --ida-marsh level_at_marsh_gauges of the Ida hindcast (p2m_run_level_at_sites.py), --francine-gauges / --ida-gauges NPZ of
        francine_case/run_at_gauges.py (model at the cells of the water-level gauges), --station id of the gauge whose cell was added
Output: --out PREFIX: _regions.csv, _relation.csv, .png
Usage : python p2m_extra_control_points_score.py --run FILE --variants "the 30 control points used so far=FILE" ... --levels FILE --ida-marsh FILE
            --francine-gauges FILE --ida-gauges FILE --out deliverables/35_floodmap/p2m_extra_control_points
"""
from __future__ import annotations

import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10.5, "axes.titlesize": 10.5, "axes.linewidth": 0.6, "mathtext.fontset": "stix"})
IDA, FRANCINE = "#2f6fb5", "#c2410c"
REGIONS = {"all": lambda d: np.ones(len(d), bool), "west of 90.8°W": lambda d: d.lon < -90.8, "east of 90.8°W": lambda d: d.lon >= -90.8, "Terrebonne coast (90.8 to 90.3°W, south of 29.5°N)": lambda d: (d.lon >= -90.8) & (d.lon < -90.3) & (d.lat < 29.5),
           "91.6 to 90.8°W, south of 29.5°N": lambda d: (d.lon >= -91.6) & (d.lon < -90.8) & (d.lat < 29.5), "90.3 to 89.9°W, north of 29.5°N": lambda d: (d.lon >= -90.3) & (d.lon < -89.9) & (d.lat >= 29.5)}
BINS = [(-9, -0.1), (-0.1, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.45), (0.45, 0.6), (0.6, 9)]


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("run", "levels", "ida-marsh", "francine-gauges", "ida-gauges", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--variants", nargs="+", required=True); ap.add_argument("--station", default="07381349"); ap.add_argument("--station-name", default="Caillou Lake"); a = ap.parse_args()
    r = np.load(a.run); st = list(r["station"]); run = r["depth_cells_with_a_model"]; z = np.load(a.levels); site = list(z["site"]); V = dict(v.split("=", 1) for v in a.variants); M = {n: np.load(f) for n, f in V.items()}; rows = []
    for k, s in enumerate(st):
        if s in site and np.isfinite(run[:, k]).all() and all(s in m.files for m in M.values()):
            rows.append({"station": s, "lat": float(z["lat"][site.index(s)]), "lon": float(z["lon"][site.index(s)]), "hindcast": float(run[:, k].max()), **{n: float(m[s].max()) for n, m in M.items()}})
    d = pd.DataFrame(rows); R = []
    for nm, f in REGIONS.items():
        y = d[np.asarray(f(d))]
        for n in V:
            e = y[n] - y.hindcast; R.append({"gauges": nm, "n": len(y), "control_points": n, "largest_depth_francine_hindcast_median_m": y.hindcast.median(), "largest_depth_mapping_median_m": y[n].median(), "error_median_m": e.median(), "rmse_m": float(np.sqrt((e ** 2).mean())), "correlation": float(np.corrcoef(y[n], y.hindcast)[0, 1])})
    R = pd.DataFrame(R); R.to_csv(a.out + "_regions.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60); print(R.round(2).to_string())

    fr, ia, ig = np.load(a.francine_gauges), np.load(a.ida_gauges), np.load(a.ida_marsh); ist = list(ig["station"]); tg = pd.date_range("2024-09-06 22:00", periods=run.shape[0], freq="h")
    coast = [s for s in d.station[np.asarray(REGIONS["Terrebonne coast (90.8 to 90.3°W, south of 29.5°N)"](d))] if s in ist]
    lf = pd.Series(fr["depth"][:, list(fr["station_id"]).index(a.station)].astype(float), pd.to_datetime(fr["time"], unit="h", origin="1970-01-01")).reindex(tg).to_numpy(); li = ia["model"][:, list(ia["station_id"]).index(a.station)].astype(float)
    lf = lf - np.median(lf[:72]); li = li - np.median(li[:72]); df = np.median(np.stack([run[:, st.index(s)] for s in coast], 1), 1); di = np.nanmedian(np.stack([ig["depth_land"][:, ist.index(s)] for s in coast], 1), 1)
    b, c0 = np.polyfit(li, di, 1); pf = np.maximum(c0 + b * lf, 0); T = []
    for lo, hi in BINS:
        x, y = (li >= lo) & (li < hi), (lf >= lo) & (lf < hi); T.append({"level_from_m": lo, "level_to_m": hi, "ida_hours": int(x.sum()), "ida_depth_median_m": float(np.median(di[x])) if x.any() else np.nan, "francine_hours": int(y.sum()), "francine_depth_median_m": float(np.median(df[y])) if y.any() else np.nan})
    T = pd.DataFrame(T); T.attrs = {}; T.to_csv(a.out + "_relation.csv", index=False); print(T.round(2).to_string())
    print(f"{len(coast)} gauges; level at the cell: highest Ida {li.max():.2f} m, Francine {lf.max():.2f} m; standard deviation Ida {li.std():.2f} m, Francine {lf.std():.2f} m; line fitted on Ida: depth = {c0:.2f} + {b:.2f} x level; on Francine it gives a largest depth of {pf.max():.2f} m, the hindcast has {df.max():.2f} m")

    fig, ax = plt.subplots(figsize=(7.4, 5.2)); ax.scatter(li, di, s=16, color=IDA, alpha=0.75, edgecolor="none", label=f"Ida hindcast, {len(li)} hours"); ax.scatter(lf, df, s=20, color=FRANCINE, alpha=0.8, marker="^", edgecolor="none", label=f"Francine hindcast, {len(lf)} hours")
    xx = np.linspace(min(li.min(), lf.min()), lf.max(), 50); ax.plot(xx, np.maximum(c0 + b * xx, 0), color=IDA, lw=1.4, ls="--", label="straight line fitted on the Ida hours"); ax.axvline(li.max(), color=IDA, lw=0.8, ls=":"); ax.text(li.max() + 0.01, ax.get_ylim()[1] * 0.04, "highest level\nin the Ida hindcast", color=IDA, fontsize=9, va="bottom")
    ax.set_xlabel(f"Level of the numerical model at the cell of {a.station_name}, above its median of the first 72 h (m)"); ax.set_ylabel(f"Depth on the marsh of the Terrebonne coast (m)\nmedian over {len(coast)} marsh gauges, numerical model"); ax.grid(color="#e3e3df", lw=0.5); ax.set_axisbelow(True); ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=9.5, loc="upper left")
    ax.set_title("What a mapping trained on Ida has to go on at a control point of the Terrebonne coast:\nin the Ida runs the water there rose too little to show how deep the marsh gets", loc="left", fontsize=11, pad=8, linespacing=1.25)
    fig.tight_layout(); fig.savefig(a.out + ".png", dpi=170); print("->", a.out + "_regions.csv", a.out + "_relation.csv", a.out + ".png")


if __name__ == "__main__":
    main()
