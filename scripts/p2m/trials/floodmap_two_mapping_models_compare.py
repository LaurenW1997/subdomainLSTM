"""Two flood maps of Louisiana100m of the same forecast time, made from the same forecast with two mapping models: how far apart
they are. For every forecast time and lead: land cells with a depth in both maps (mean of the depth in each, mean and mean
absolute difference, area differing by more than 0.10 / 0.25 / 0.50 m, area deeper than 0.3 m in each) and the same for the
water level on the water cells. One cell of the grid is taken as 0.01 km2 (100 m).
Input : --a DIR and --b DIR, each with <forecast time>/floodmap.nc of floodmap_cycle.py; --names of the two; --times
Output: --out CSV (new), one row per forecast time, lead and kind (depth on land, water level)
Usage : python floodmap_two_mapping_models_compare.py --a .../louisiana/floodmaps --b .../louisiana_mapping_model_with_bertha/floodmaps \
          --names "mapping model in use" "mapping model with Bertha" --times 20261217T18 20261217T12 --out compare.csv
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import netCDF4
import numpy as np

CELL_KM2 = 0.01


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--a", required=True); ap.add_argument("--b", required=True); ap.add_argument("--names", nargs=2, required=True)
    ap.add_argument("--times", nargs="+", required=True); ap.add_argument("--out", required=True); a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"
    rows = []
    for t in a.times:
        na, nb = netCDF4.Dataset(Path(a.a) / t / "floodmap.nc"), netCDF4.Dataset(Path(a.b) / t / "floodmap.nc"); leads = [int(x) for x in na["lead"][:]]; assert leads == [int(x) for x in nb["lead"][:]]
        sa, sb = np.array(na["source"][:]), np.array(nb["source"][:])
        for kind, var in (("depth on land", "depth"), ("water level", "water_level")):
            if var not in na.variables or var not in nb.variables: continue
            for i, L in enumerate(leads):
                x = np.ma.filled(na[var][i].astype("f8"), np.nan); y = np.ma.filled(nb[var][i].astype("f8"), np.nan); ok = np.isfinite(x) & np.isfinite(y); d = (y - x)[ok]
                r = {"forecast_time": t, "lead_h": L, "kind": kind, "a": a.names[0], "b": a.names[1], "cells_in_both": int(ok.sum()), "cells_only_in_a": int((np.isfinite(x) & ~np.isfinite(y)).sum()), "cells_only_in_b": int((np.isfinite(y) & ~np.isfinite(x)).sum()),
                     "cells_where_the_source_differs": int((sa != sb).sum()), "mean_a_m": round(float(x[ok].mean()), 4), "mean_b_m": round(float(y[ok].mean()), 4), "mean_difference_b_minus_a_m": round(float(d.mean()), 4), "mean_absolute_difference_m": round(float(np.abs(d).mean()), 4),
                     "largest_absolute_difference_m": round(float(np.abs(d).max()), 3)}
                for th in (0.10, 0.25, 0.50): r[f"area_differing_more_than_{th:.2f}m_km2"] = round(float((np.abs(d) > th).sum()) * CELL_KM2, 1)
                if var == "depth": r["area_deeper_than_0.3m_a_km2"] = round(float((x[ok] > 0.3).sum()) * CELL_KM2, 1); r["area_deeper_than_0.3m_b_km2"] = round(float((y[ok] > 0.3).sum()) * CELL_KM2, 1)
                rows.append(r)
        na.close(); nb.close()
    keys = []; [keys.append(k) for r in rows for k in r if k not in keys]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    for r in rows:
        if r["lead_h"] in (0, 6): print(r["forecast_time"], f"lead {r['lead_h']} h", r["kind"], f"cells {r['cells_in_both']:,}", f"mean {r['mean_a_m']:.3f} -> {r['mean_b_m']:.3f} m", f"mean abs diff {r['mean_absolute_difference_m']:.3f} m", f">0.10 m {r['area_differing_more_than_0.10m_km2']:,} km2", f">0.25 m {r['area_differing_more_than_0.25m_km2']:,} km2", f"deeper than 0.3 m {r.get('area_deeper_than_0.3m_a_km2', '')} -> {r.get('area_deeper_than_0.3m_b_km2', '')} km2")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
