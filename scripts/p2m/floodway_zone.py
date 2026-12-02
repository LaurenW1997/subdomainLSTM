"""Atchafalaya floodway, southern part: the cells of the flood map that take the water level from the gauges of the floodway.

The Louisiana100m grid has no inflow on the Atchafalaya, so the numerical model and the mapping model fitted on it carry no river
stage in the floodway (deliverables/35_floodmap.md). Here the level comes from the forecasts of the water-level model at the gauges
of the floodway, as in the marsh half of the product: level at a cell = mean of the 8 gauges with a NAVD88 datum, weight
1 / distance^2 (distance at least --near km); depth on land = level - ground of the grid; on the water the level itself.
The zone: the cells joined to the cell of Chicot Pass over ground below --ground m, outside the leveed areas, between --south and
--north. The guide levees of the grid close it east and west. --north is where the check of floodway_trial.py stops passing:
Buffalo Cove (29.98 N) and Chicot Pass (29.89 N), left out in turn, are met within 0.16 m; Arm of Grand Lake (30.05 N) and the
gauges north of it are not (backwater lakes with a floor above the channel at low river).
Input : --box, --gauges NPZ of floodway_trial_fetch.py (box, gauges)
Output: --out NPZ (must not exist): jj, ii (cells of the full grid), weight [cell, gauge], gauge_source, gauge_id, gauge_name, gauge_lat,
        gauge_lon, gauge_lower_m, gauge_upper_m (the record since 2016 less --below m and plus --above m: a level outside is a bad
        reading), and the settings; the worst case of the left-out check with gauges missing goes to standard output
Usage : python floodway_zone.py --box floodway_box.npz --gauges floodway_gauges.npz --out floodway_south_of_30N.npz
"""
from __future__ import annotations

import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import ndimage as ndi

ANCHORS = ["Lake Pelba", "Butte La Rose", "Bayou Darby", "Arm of Grand Lake", "Buffalo Cove", "Chicot Pass", "Wax Lake Outlet", "Morgan City"]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--box", required=True); ap.add_argument("--gauges", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ground", type=float, default=6.0); ap.add_argument("--south", type=float, default=29.70); ap.add_argument("--north", type=float, default=30.00); ap.add_argument("--near", type=float, default=0.5); ap.add_argument("--below", type=float, default=1.5); ap.add_argument("--above", type=float, default=2.5); a = ap.parse_args()
    assert not Path(a.out).exists(), a.out; b = np.load(a.box); g = np.load(a.gauges, allow_pickle=True); lat, lon = b["lat"], b["lon"]; names = [str(x) for x in g["names"]]; k = [names.index(n) for n in ANCHORS]; gla, glo = g["lat"][k], g["lon"][k]
    jc = lambda q: int(np.argmin(np.abs(lat - q))); ic = lambda q: int(np.argmin(np.abs(lon - q))); c = ANCHORS.index("Chicot Pass")
    lab, _ = ndi.label((-b["h"] < a.ground) & ~b["leveed"].astype(bool) & (lat[:, None] > a.south)); zone = (lab == lab[jc(gla[c]), ic(glo[c])]) & (lat[:, None] <= a.north); jj, ii = np.nonzero(zone)
    KX = 111.2 * np.cos(np.deg2rad(29.9)); d = np.hypot((lat[jj][:, None] - gla[None, :]) * 111.2, (lon[ii][:, None] - glo[None, :]) * KX); w = (1.0 / np.maximum(d, a.near) ** 2).astype(np.float32)
    o = pd.DataFrame(g["observed"], columns=names).astype(float)[ANCHORS]; lo, hi = o.min().to_numpy() - a.below, o.max().to_numpy() + a.above
    np.savez_compressed(a.out, jj=(jj + int(b["j0"])).astype(np.int32), ii=(ii + int(b["i0"])).astype(np.int32), weight=w, gauge_source=np.array(["USGS"] * 8), gauge_id=g["ids"][k].astype(str), gauge_name=np.array(ANCHORS), gauge_lat=gla, gauge_lon=glo, gauge_lower_m=lo, gauge_upper_m=hi,
                        ground_below_m=a.ground, south=a.south, north=a.north, nearest_km=a.near, lat_first_cell=lat[jj[0]], lon_first_cell=lon[ii[0]])
    land = b["land"].astype(bool)[jj, ii]; print(f"zone: {len(jj) / 100:.0f} km2 ({land.sum() / 100:.0f} land, {(~land).sum() / 100:.0f} water), {lat[jj].min():.3f} to {lat[jj].max():.3f} N, {lon[ii].min():.3f} to {lon[ii].max():.3f} E; weight of the nearest gauge: median {np.median(w.max(1) / w.sum(1)):.2f}")
    print("largest weight by gauge (share of the cells):", {n: round(float((w.argmax(1) == q).mean()), 2) for q, n in enumerate(ANCHORS)}); print("bounds:", {n: (round(float(x), 2), round(float(y), 2)) for n, x, y in zip(ANCHORS, lo, hi)})
    # the left-out check with further gauges missing: what number of gauges the product should ask for
    D = np.hypot((gla[:, None] - gla[None, :]) * 111.2, (glo[:, None] - glo[None, :]) * KX); X = o.to_numpy()
    for t in ("Chicot Pass", "Buffalo Cove"):
        q = ANCHORS.index(t); rest = [x for x in range(8) if x != q]
        for miss in (0, 1, 2, 3):
            worst = (0.0, None)
            for m in itertools.combinations(rest, miss):
                A = [x for x in rest if x not in m]; wt = 1.0 / np.maximum(D[q, A], a.near) ** 2; ok = np.isfinite(X[:, A]); s = (ok * wt).sum(1); e = np.where(s > 0, (np.where(ok, X[:, A], 0) * wt).sum(1) / np.where(s > 0, s, 1), np.nan) - X[:, q]; r = float(np.sqrt(np.nanmean(e ** 2)))
                worst = max(worst, (r, [ANCHORS[x] for x in m]), key=lambda v: v[0])
            print(f"{t} left out and {miss} more gauges missing: worst RMSE {worst[0]:.2f} m, without {worst[1]}")


if __name__ == "__main__":
    main()
