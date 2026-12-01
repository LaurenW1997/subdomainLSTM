"""Flood map trial, marsh half: the ground of the grid against the surveyed marsh surface at the marsh gauges, and whether the
difference at one gauge can be told from the gauges around it.

The marsh half of the map is the fitted water level minus the ground of the grid. At the gauges the ground of the grid differs from
the surveyed marsh surface, gauge by gauge (marsh_left_out_storms.py), which makes the map too dry and doubles its hourly error.
A correction of the ground between the gauges only makes sense if the difference is alike at neighbouring gauges. Here, per gauge:
  difference = median ground of the map cells within --radius cells of the gauge - surveyed marsh surface of the gauge
and three checks of whether it carries from gauge to gauge: (1) the difference of a gauge estimated from the other gauges (the
k nearest within --reach km, weights 1/d2), against its own; (2) pairs of gauges by distance: how much their differences differ;
(3) the difference against the ground of the grid itself and the spread of the ground among the cells of the gauge.
Input : --model model.npz (sites, surveyed marsh surface), --cells cells.npz, --grid a floodmap.nc of the product
Output: --out DIR: gauges.csv (per gauge), summary.txt
Usage : python marsh_ground_at_gauges.py --model FILE --cells FILE --grid FILE --out DIR
"""
from __future__ import annotations

import argparse
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("model", "cells", "grid", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--radius", type=int, default=3); ap.add_argument("--reach", type=float, default=20.0); ap.add_argument("--k", type=int, default=4); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "summary.txt").exists(), f"{out} has results already"
    m = np.load(a.model); cz = np.load(a.cells); nc = netCDF4.Dataset(a.grid); glat, glon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); nc.close(); NY, NX = len(glat), len(glon)
    idx = np.full((NY, NX), -1, np.int64); idx[cz["jj"], cz["ii"]] = np.arange(len(cz["jj"])); gr = cz["ground"].astype(np.float64)
    R = a.radius; oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); k = np.hypot(oj, oi) <= R + 0.5; oj, oi = oj[k], oi[k]; rows = []
    for s, y, x, sf, f in zip(m["site"], m["lat"], m["lon"], m["marsh_surface"], m["fitted"]):
        j0, i0 = int(np.abs(glat - y).argmin()), int(np.abs(glon - x).argmin()); c = idx[np.clip(j0 + oj, 0, NY - 1), np.clip(i0 + oi, 0, NX - 1)]; c = c[c >= 0]
        if len(c) and f and np.isfinite(sf):
            g = gr[c]; rows.append({"site": str(s), "lat": y, "lon": x, "marsh_surface_m": sf, "map_cells": len(c), "ground_median_m": np.median(g), "ground_p10_m": np.percentile(g, 10), "ground_p90_m": np.percentile(g, 90),
                                    "ground_of_the_cell_of_the_gauge_m": gr[idx[j0, i0]] if idx[j0, i0] >= 0 else np.nan, "difference_m": np.median(g) - sf})
    t = pd.DataFrame(rows); n = len(t); d = t.difference_m.to_numpy(); X = np.stack([t.lon.to_numpy() * np.cos(np.deg2rad(29.7)) * 111.2, t.lat.to_numpy() * 111.2], 1); D = np.hypot(X[:, None, 0] - X[None, :, 0], X[:, None, 1] - X[None, :, 1]); np.fill_diagonal(D, np.inf)
    est = np.full(n, np.nan); nn1 = np.full(n, np.nan)
    for s in range(n):                                                    # the difference of a gauge from the gauges around it
        o = np.argsort(D[s])[:a.k]; o = o[D[s][o] <= a.reach]; nn1[s] = D[s].min()
        if len(o):
            w = 1 / np.maximum(D[s][o], 0.1) ** 2; est[s] = (w * d[o]).sum() / w.sum()
    t["distance_to_the_nearest_other_gauge_km"] = nn1; t["difference_from_the_gauges_around_m"] = est; t.to_csv(out / "gauges.csv", index=False)
    q = lambda v: np.round(np.percentile(v, [5, 10, 25, 50, 75, 90, 95]), 2)
    lines = [f"{n} fitted gauges with map cells within {R} cells", f"ground of the grid (median of the cells of the gauge) minus surveyed marsh surface (m): mean {d.mean():.2f}, 5/10/25/50/75/90/95th percentile {q(d)}",
             f"more than 0.1 m too high at {100 * (d > 0.1).mean():.0f}%, more than 0.1 m too low at {100 * (d < -0.1).mean():.0f}%, within 0.1 m at {100 * (np.abs(d) <= 0.1).mean():.0f}%; beyond 1 m at {int((np.abs(d) > 1).sum())} gauges",
             "gauges beyond 1 m:", t[np.abs(d) > 1][["site", "lat", "lon", "marsh_surface_m", "ground_median_m", "ground_p10_m", "ground_p90_m", "difference_m"]].round(2).to_string(index=False)]
    for name, keep in (("all gauges", np.isfinite(est)), ("gauges within 1 m", np.isfinite(est) & (np.abs(d) <= 1) & (np.abs(np.nan_to_num(est)) <= 1))):
        e0, e1 = d[keep], (d - est)[keep]; lines.append(f"{name} ({int(keep.sum())}): difference from the {a.k} nearest other gauges within {a.reach:.0f} km against its own: correlation {np.corrcoef(d[keep], est[keep])[0, 1]:.2f}; "
                                                         f"spread of the difference {np.sqrt((e0 ** 2).mean()):.2f} m (root mean square), {np.median(np.abs(e0)):.2f} m (median size); after taking off the estimate {np.sqrt((e1 ** 2).mean()):.2f} m, {np.median(np.abs(e1)):.2f} m")
    iu = np.triu_indices(n, 1); dd = D[iu]; ad = np.abs(d[:, None] - d[None, :])[iu]; okp = (np.abs(d)[:, None] <= 1)[iu[0], 0] if False else (np.abs(d[iu[0]]) <= 1) & (np.abs(d[iu[1]]) <= 1)
    lines.append("pairs of gauges (both within 1 m), by distance: number, median size of the difference between their two differences (m)")
    for lo, hi in ((0, 2), (2, 5), (5, 10), (10, 20), (20, 50), (50, 400)):
        kk = okp & (dd >= lo) & (dd < hi); lines.append(f"  {lo:>3}-{hi:<3} km: {int(kk.sum()):5d}  {np.median(ad[kk]):.2f}" if kk.any() else f"  {lo}-{hi} km: none")
    w1 = np.abs(d) <= 1; lines += [f"gauges within 1 m: correlation of the difference with the ground of the grid {np.corrcoef(d[w1], t.ground_median_m[w1])[0, 1]:.2f}, with the surveyed marsh surface {np.corrcoef(d[w1], t.marsh_surface_m[w1])[0, 1]:.2f}, "
                                   f"with the spread of the ground among the cells of the gauge (90th - 10th percentile) {np.corrcoef(d[w1], (t.ground_p90_m - t.ground_p10_m)[w1])[0, 1]:.2f}, with longitude {np.corrcoef(d[w1], t.lon[w1])[0, 1]:.2f}, with latitude {np.corrcoef(d[w1], t.lat[w1])[0, 1]:.2f}",
                                   f"ground of the grid at the gauges: 10/50/90th percentile {np.round(np.percentile(t.ground_median_m[w1], [10, 50, 90]), 2)} m; surveyed marsh surface {np.round(np.percentile(t.marsh_surface_m[w1], [10, 50, 90]), 2)} m; "
                                   f"spread of the ground among the cells of a gauge, median {np.median((t.ground_p90_m - t.ground_p10_m)[w1]):.2f} m"]
    (out / "summary.txt").write_text(chr(10).join(lines), encoding="utf-8"); print(chr(10).join(lines)); print("->", out)


if __name__ == "__main__":
    main()
