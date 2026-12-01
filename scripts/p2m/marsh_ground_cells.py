"""Flood map trial, marsh half: the cells file with the ground corrected by the surveyed marsh surface (marsh_ground_correction.py).

For every cell of the marsh half (cells.npz of marsh_map.py --save-cells: its nearest marsh gauges, their weights, the ground
of the grid) the surface between the surveyed gauges is the weighted mean of the surveyed marsh surface of those gauges. Where
the ground of the grid lies within --marsh-like m of that surface the cell counts as marsh and takes the surface; elsewhere
(ridges, banks, levee crests, other ground that is clearly not marsh) it keeps the ground of the grid. The output has the same
arrays as the input, with 'ground' replaced, so floodmap_cycle.py --marsh-cells takes it without a change of the program; the
ground of the grid and the mark of the changed cells are kept beside it.
Input : --cells cells.npz, --model model.npz of marsh_obs_variants.py --save-model (site, marsh_surface)
Output: --out NPZ (jj, ii, neighbour, weight, ground, site, radius_km as the input; ground_of_the_grid, ground_from_survey, marsh_like_m)
Usage : python marsh_ground_cells.py --cells FILE --model FILE --out FILE
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("cells", "model", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--marsh-like", type=float, default=0.5); a = ap.parse_args(); assert not Path(a.out).exists(), f"{a.out} exists"
    cz = np.load(a.cells); m = np.load(a.model); surf = dict(zip([str(s) for s in m["site"]], m["marsh_surface"].astype(np.float64))); sc = np.array([surf.get(str(s), np.nan) for s in cz["site"]])      # per site of the cells file
    nb, wt, gr = cz["neighbour"], cz["weight"].astype(np.float64), cz["ground"].astype(np.float64); w = wt * np.isfinite(sc)[nb]; tot = w.sum(1); has = tot > 0
    M = (w * np.nan_to_num(sc)[nb]).sum(1) / np.where(has, tot, 1); take = has & (np.abs(gr - M) <= a.marsh_like); g2 = np.where(take, M, gr); d = (g2 - gr)[take]
    out = {k: cz[k] for k in cz.files}; out["ground"] = g2.astype(cz["ground"].dtype); out["ground_of_the_grid"] = cz["ground"]; out["ground_from_survey"] = take; out["marsh_like_m"] = np.float64(a.marsh_like)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); np.savez_compressed(a.out, **out)
    print(f"{len(gr):,} cells of the marsh half ({len(gr) * 0.01:,.0f} km2); sites with a surveyed surface: {int(np.isfinite(sc).sum())} of {len(sc)}")
    print(f"ground taken from the surface between the surveyed gauges: {int(take.sum()):,} cells ({take.sum() * 0.01:,.0f} km2, {100 * take.mean():.0f}%); kept from the grid: {int((~take).sum()):,} cells ({(~take).sum() * 0.01:,.0f} km2), "
          f"of them more than {a.marsh_like} m above the surface {int((has & (gr - M > a.marsh_like)).sum()):,}, more than {a.marsh_like} m below {int((has & (M - gr > a.marsh_like)).sum()):,}, without a surveyed gauge {int((~has).sum()):,}")
    print(f"change of the ground where taken (m): mean {d.mean():+.3f}, 5/25/50/75/95th percentile {np.round(np.percentile(d, [5, 25, 50, 75, 95]), 2)}; lowered by more than 0.1 m {100 * (d < -0.1).mean():.0f}%, raised by more than 0.1 m {100 * (d > 0.1).mean():.0f}%")
    print("->", a.out)


if __name__ == "__main__":
    main()
