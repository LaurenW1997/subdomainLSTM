"""Flood map trial, marsh half: the cells file with the ground corrected by the surveyed marsh surface (marsh_ground_correction.py).

For every cell of the marsh half (cells.npz of marsh_map.py --save-cells: its nearest marsh gauges, their weights, the ground
of the grid) the surface between the surveyed gauges is the weighted mean of the surveyed marsh surface of those gauges. Where
the ground of the grid lies within --marsh-like m of that surface the cell counts as marsh and takes the surface; elsewhere
(ridges, banks, levee crests, other ground that is clearly not marsh) it keeps the ground of the grid.
With --pass-to the limit has no step: a cell takes the surface where the grid is within --marsh-like m of it, the ground of the
grid where it is --pass-to m or more off, and in between it passes from one to the other in proportion
(ground = grid + k (surface - grid), k from 1 to 0), so two neighbouring cells that are alike in the grid stay alike
(tested in marsh_ground_correction.py). The output has the same arrays as the input, with 'ground' replaced, so
floodmap_cycle.py --marsh-cells takes it without a change of the program; the ground of the grid, the mark of the changed
cells and the share k of the surveyed surface are kept beside it.
Input : --cells cells.npz, --model model.npz of marsh_obs_variants.py --save-model (site, marsh_surface)
Output: --out NPZ (jj, ii, neighbour, weight, ground, site, radius_km as the input; ground_of_the_grid, ground_from_survey, share_of_the_surveyed_surface,
        marsh_like_m, pass_to_m)
Usage : python marsh_ground_cells.py --cells FILE --model FILE --out FILE [--marsh-like 0.3 --pass-to 0.7]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("cells", "model", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--marsh-like", type=float, default=0.5); ap.add_argument("--pass-to", type=float, default=None, help="without it a hard limit at --marsh-like; with it the ground passes from the surface to the grid between --marsh-like and this (m)")
    a = ap.parse_args(); assert not Path(a.out).exists(), f"{a.out} exists"; hi = a.marsh_like if a.pass_to is None else a.pass_to; assert hi >= a.marsh_like
    cz = np.load(a.cells); m = np.load(a.model); surf = dict(zip([str(s) for s in m["site"]], m["marsh_surface"].astype(np.float64))); sc = np.array([surf.get(str(s), np.nan) for s in cz["site"]])      # per site of the cells file
    nb, wt, gr = cz["neighbour"], cz["weight"].astype(np.float64), cz["ground"].astype(np.float64); w = wt * np.isfinite(sc)[nb]; tot = w.sum(1); has = tot > 0
    M = (w * np.nan_to_num(sc)[nb]).sum(1) / np.where(has, tot, 1); off = np.abs(gr - M)
    k = np.where(has, (off <= a.marsh_like).astype(np.float64) if hi == a.marsh_like else np.clip((hi - off) / (hi - a.marsh_like), 0, 1), 0.0)      # share of the surveyed surface in the ground of the cell
    take = k > 0; full = k >= 1; g2 = np.where(full, M, gr + k * (M - gr)); d = (g2 - gr)[take]
    out = {f: cz[f] for f in cz.files}; out["ground"] = g2.astype(cz["ground"].dtype); out["ground_of_the_grid"] = cz["ground"]; out["ground_from_survey"] = take; out["share_of_the_surveyed_surface"] = k.astype(np.float32); out["marsh_like_m"] = np.float64(a.marsh_like); out["pass_to_m"] = np.float64(hi)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); np.savez_compressed(a.out, **out)
    print(f"{len(gr):,} cells of the marsh half ({len(gr) * 0.01:,.0f} km2); sites with a surveyed surface: {int(np.isfinite(sc).sum())} of {len(sc)}")
    print(f"ground on the surface between the surveyed gauges: {int(full.sum()):,} cells ({full.sum() * 0.01:,.0f} km2, {100 * full.mean():.0f}%); between the surface and the grid: {int((take & ~full).sum()):,} cells ({(take & ~full).sum() * 0.01:,.0f} km2); "
          f"kept from the grid: {int((~take).sum()):,} cells ({(~take).sum() * 0.01:,.0f} km2), of them {hi} m or more above the surface {int((has & (gr - M >= hi) & ~take).sum()):,}, {hi} m or more below {int((has & (M - gr >= hi) & ~take).sum()):,}, without a surveyed gauge {int((~has).sum()):,}")
    print(f"change of the ground where it changed (m): mean {d.mean():+.3f}, 5/25/50/75/95th percentile {np.round(np.percentile(d, [5, 25, 50, 75, 95]), 2)}; lowered by more than 0.1 m {100 * (d < -0.1).mean():.0f}%, raised by more than 0.1 m {100 * (d > 0.1).mean():.0f}%")
    print("->", a.out)


if __name__ == "__main__":
    main()
