"""Marsh cells without the west limit of 92.5 W: what was added, and is the rest the same as the file in use?

The marsh half of the flood map (floodmap_cycle.py --marsh-cells) covers the land within 10 km of a CRMS site and outside the
leveed areas. The cells file in use (marsh_map.py --save-cells, then marsh_ground_cells.py) was made with --west-limit -92.5, so
west of that line the map falls back on the mapping model and the two meet in a straight edge. The marsh-level model itself has
the CRMS sites west of the line (71 of 330). This program compares a cells file made without the limit with the one in use:
    east of the limit   the same cells, neighbours, weights and ground (so nothing changes there)
    west of the limit   area added, how its ground is set, how many sites stand in it
and, from sites.csv of marsh_map.py, the check at the sites (level taken from the nearest OTHER sites, ground of the grid cells
next to the site, against the depth observed on the marsh in Francine) for the sites west and east of the limit.
Input : --new cells.npz, --reference cells.npz (in use), --grid NPZ with lat, lon of the grid, --sites sites.csv of the new run
Output: printed; --out CSV with the rows
Usage : python marsh_cells_west_check.py --new FILE --reference FILE --grid FILE [--sites FILE --limit -92.5 --out FILE]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("new", "reference", "grid"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--sites"); ap.add_argument("--limit", type=float, default=-92.5); ap.add_argument("--out")
    a = ap.parse_args(); assert not a.out or not Path(a.out).exists(), f"{a.out} exists"
    n, r, g = np.load(a.new), np.load(a.reference), np.load(a.grid); lon = g["lon"]; lat = g["lat"]; NX = len(lon); rows = []
    assert [str(s) for s in n["site"]] == [str(s) for s in r["site"]], "the two files do not have the same sites in the same order"
    east = lon[n["ii"]] >= a.limit; kn = n["jj"].astype(np.int64) * NX + n["ii"]; kr = r["jj"].astype(np.int64) * NX + r["ii"]
    print(f"new file {len(kn):,} cells ({len(kn) / 100:,.0f} km2), in use {len(kr):,} cells ({len(kr) / 100:,.0f} km2); new cells west of {-a.limit} W: {int((~east).sum()):,} ({(~east).sum() / 100:,.0f} km2)")
    same_cells = np.array_equal(kn[east], kr); print(f"east of {-a.limit} W the cells are the same and in the same order: {same_cells}")
    rows.append({"item": f"cells east of {-a.limit} W the same as in use", "value": same_cells})
    if same_cells:
        for f in ("neighbour", "weight", "ground") + tuple(k for k in ("ground_of_the_grid", "share_of_the_surveyed_surface") if k in n.files and k in r.files):
            d = np.abs(n[f][east].astype(np.float64) - r[f].astype(np.float64)).max(); print(f"  {f}: largest difference {d:.6f}"); rows.append({"item": f"east, largest difference of {f}", "value": float(d)})
    w = ~east; gw = n["ground"][w]; print(f"west of {-a.limit} W: longitude {lon[n['ii'][w]].min():.2f} to {lon[n['ii'][w]].max():.2f}, latitude {lat[n['jj'][w]].min():.2f} to {lat[n['jj'][w]].max():.2f}; "
                                          f"ground 5/25/50/75/95th percentile {np.round(np.percentile(gw, [5, 25, 50, 75, 95]), 2).tolist()} m; below 1 m {100 * (gw < 1).mean():.0f}%")
    rows += [{"item": f"area added west of {-a.limit} W (km2)", "value": float(w.sum() / 100)}, {"item": "of it with ground below 1 m (km2)", "value": float((gw < 1).sum() / 100)}]
    if "share_of_the_surveyed_surface" in n.files:
        k = n["share_of_the_surveyed_surface"]
        for lab, m in ((f"west of {-a.limit} W", w), (f"east of {-a.limit} W", east)):
            print(f"  ground, {lab}: on the surveyed surface {100 * (k[m] >= 1).mean():.0f}%, between {100 * ((k[m] > 0) & (k[m] < 1)).mean():.0f}%, of the grid {100 * (k[m] <= 0).mean():.0f}%")
            rows.append({"item": f"share of cells with the ground on the surveyed surface, {lab}", "value": float((k[m] >= 1).mean())})
    if a.sites:
        s = pd.read_csv(a.sites); print(f"\nsites.csv: {len(s)} sites, columns {list(s.columns)[:14]} ...")
        lc = "lon" if "lon" in s.columns else [c for c in s.columns if "lon" in c][0]; s["side"] = np.where(s[lc] < a.limit, f"west of {-a.limit} W", f"east of {-a.limit} W")
        num = [c for c in s.columns if s[c].dtype.kind in "fb" and c not in (lc, "lat")]
        t = s.groupby("side")[num].agg(["count", "mean", "median"]).T; pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400); print(t.round(3).to_string())
        for (c, st), v in t.iterrows():
            rows += [{"item": f"sites | {c} | {st} | {side}", "value": float(v[side])} for side in t.columns]
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True); pd.DataFrame(rows).to_csv(a.out, index=False); print("->", a.out)


if __name__ == "__main__":
    main()
