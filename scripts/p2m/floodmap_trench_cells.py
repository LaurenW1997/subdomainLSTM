"""Flood map trial: the land cells of the grid that lie in a narrow trench of the terrain file, beside the levees.

The terrain of the grid has narrow trenches along the levees (along the Mississippi River the ground beside the levee is 4 m and
more below the land around). They hold deep water in every run of the numerical model and show on the flood map as thin lines
of deep water whatever the weather. They are found from the terrain alone: a land cell whose ground lies more than --below m
under the median ground of the land cells within --radius cells of it, and (--leveed) that lies within --near-boundary cells of
the boundary of a leveed area. Without the second condition the valleys of creeks in the hills of the north are caught too,
which are no fault of the terrain file. floodmap_cycle.py gives a trench cell the depth of the land around it (--trench-cells).
Input : --ida DIR (grid), --land eval_<run>.npz (dmax_no_storm), --leveed leveed_area_mask.npz (leveed_mask.py)
Output: --out NPZ: jj, ii (cells in a trench), ground_m, ground_of_the_land_around_m, below_m, radius_cells, near_boundary_cells
Usage : python floodmap_trench_cells.py --ida DIR --land FILE --leveed FILE --out FILE [--below 1.5] [--radius 5] [--near-boundary 5]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapping_fit import grid  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("ida", "land", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--below", type=float, default=1.5); ap.add_argument("--radius", type=int, default=5); ap.add_argument("--rows", type=int, default=60); ap.add_argument("--leveed", help="leveed_area_mask.npz of leveed_mask.py: keep only the cells beside a levee"); ap.add_argument("--near-boundary", type=int, default=5); a = ap.parse_args(); assert not Path(a.out).exists(), f"{a.out} exists"
    h, roms, lat, lon = grid(Path(a.ida)); g = (-h).astype(np.float32); land = np.load(a.land)["dmax_no_storm"] <= 0.1; NY, NX = g.shape; R = a.radius
    pad = np.pad(np.where(land, g, np.nan).astype(np.float32), R, constant_values=np.nan); med = np.full((NY, NX), np.nan, np.float32); rows = np.where(land.any(1))[0]
    for j0 in range(rows[0], rows[-1] + 1, a.rows):                        # median of the land within the square, a band of rows at a time
        j1 = min(j0 + a.rows, rows[-1] + 1)
        with np.errstate(all="ignore"), __import__("warnings").catch_warnings():
            __import__("warnings").simplefilter("ignore"); med[j0:j1] = np.nanmedian(np.stack([pad[j0 + p:j1 + p, q:q + NX] for p in range(2 * R + 1) for q in range(2 * R + 1)], 0), 0)
    t = land & np.isfinite(med) & (med - g > a.below); n_all = int(t.sum())
    if a.leveed:                                                          # only beside a levee: within --near-boundary cells of the boundary of a leveed area
        lev = np.load(a.leveed)["mask"].astype(bool); r = a.near_boundary; near = lev.copy(); far = (~lev).copy(); p, q = np.pad(lev, r), np.pad(~lev, r)
        for i in range(2 * r + 1):
            for j in range(2 * r + 1):
                near |= p[i:i + NY, j:j + NX]; far |= q[i:i + NY, j:j + NX]
        t &= near & far                                                   # a leveed cell and a cell outside both within reach
    jj, ii = np.where(t)
    np.savez_compressed(a.out, jj=jj.astype(np.int32), ii=ii.astype(np.int32), ground_m=g[t], ground_of_the_land_around_m=med[t], below_m=a.below, radius_cells=R, near_boundary_cells=a.near_boundary if a.leveed else -1)
    print(f"{int(land.sum()) / 100:.0f} km2 of land; more than {a.below} m under the land within {R} cells: {n_all / 100:.1f} km2" + (f"; of these within {a.near_boundary} cells of the boundary of a leveed area: {len(jj) / 100:.1f} km2" if a.leveed else "")
          + f"; ground of the cells kept median {np.median(g[t]):.2f} m, the land around median {np.median(med[t]):.2f} m -> {a.out}")


if __name__ == "__main__":
    main()
