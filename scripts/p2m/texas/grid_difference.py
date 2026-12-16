"""Flood map, Texas100m: where the bed of the Harvey run of Ziyan Lei (Control terrain) differs from the grid of the operational forecasts.

Both lie on the same cells (grid_check.py). Only reads; prints counts by kind of cell, by size and sign of the difference, and
the half-degree boxes that hold most of the cells that differ. Writes nothing but, with --out, a small map of the difference
(blocks of 4 x 4 cells: share of cells that differ, mean difference) for a figure.
Usage: python grid_difference.py [--out FILE.npz]
"""
import argparse
from pathlib import Path
import netCDF4 as nc
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("--harvey", default="/work/zlei2/share/P2M/WRFHydro_Harvey_Exp1_fully_coupled.nc"); ap.add_argument("--grid", default="/work/yixuan97/subdomainLSTM/gridmap/Texas100m_grid_small.nc"); ap.add_argument("--out"); a = ap.parse_args()
w = nc.Dataset(a.harvey); w.set_auto_maskandscale(False); lat, lon = np.asarray(w["lat"][:]), np.asarray(w["lon"][:]); h = np.asarray(w["h"][:], np.float64); m = np.asarray(w["domain_mask"][:]) == 1
g = nc.Dataset(a.grid); g.set_auto_maskandscale(False); ho = np.asarray(g["h"][:], np.float64); mo = np.asarray(g["mask_rho"][:]) > 0.5; la = np.asarray(g["lat_rho"][:, 0]); ln = np.asarray(g["lon_rho"][0])
j0 = int(np.abs(lat - la[0]).argmin()); i0 = int(np.abs(lon - ln[0]).argmin()); ny, nx = ho.shape; assert np.allclose(lat[j0:j0 + ny], la) and np.allclose(lon[i0:i0 + nx], ln)
H = h[j0:j0 + ny, i0:i0 + nx]; M = m[j0:j0 + ny, i0:i0 + nx]; d = ho - H; dif = np.abs(d) > 0.01; LA, LO = lat[j0:j0 + ny], lon[i0:i0 + nx]
print(f"common part {ny} x {nx}; cells that differ by more than 0.01 m: {int(dif.sum())} ({dif.mean() * 100:.2f}%)")
for name, sel in (("ocean model in both", M & mo), ("land model in both", ~M & ~mo), ("ocean model in the Harvey run only", M & ~mo), ("ocean model in the operational grid only", ~M & mo)):
    x = d[sel & dif]; print(f"  {name}: {int(sel.sum())} cells, differ {int((sel & dif).sum())}" + (f"; operational deeper in {int((x > 0).sum())}, shallower in {int((x < 0).sum())}; difference (operational - Harvey, positive = deeper) percentiles 5/50/95: {np.percentile(x, [5, 50, 95]).round(2)}" if len(x) else ""))
for lo_, hi_ in ((0.01, 0.1), (0.1, 0.5), (0.5, 1), (1, 2), (2, 5), (5, 99)):
    print(f"  |difference| {lo_} to {hi_} m: {int(((np.abs(d) > lo_) & (np.abs(d) <= hi_)).sum())}")
print(f"  bed of the cells that differ (Harvey run, positive down) percentiles 5/25/50/75/95: {np.percentile(H[dif], [5, 25, 50, 75, 95]).round(2)}")
jj, ii = np.where(dif); bj = np.floor(LA[jj] * 2) / 2; bi = np.floor(LO[ii] * 2) / 2; key, cnt = np.unique(np.stack([bj, bi], 1), axis=0, return_counts=True); o = np.argsort(-cnt)[:12]
print("  half-degree boxes with most cells that differ (south-west corner lat, lon: cells): " + "; ".join(f"{key[k][0]:.1f}, {key[k][1]:.1f}: {cnt[k]}" for k in o))
rows = dif.any(1); cols = dif.any(0); print(f"  rows with a difference {int(rows.sum())} of {ny} (lat {LA[rows].min():.3f} to {LA[rows].max():.3f}); columns {int(cols.sum())} of {nx} (lon {LO[cols].min():.3f} to {LO[cols].max():.3f})")
print(f"  rows of the full grid outside the operational ocean part: 0-{j0 - 1 if j0 else 'none'} and {j0 + ny}-{len(lat) - 1}; the Harvey ocean part ends at row 3547, the operational one at row {j0 + ny - 1}; ocean cells of the operational grid beyond row 3547: {int(mo[3548 - j0:].sum()) if ny > 3548 - j0 else 0}")
if a.out:
    assert not Path(a.out).exists(); s = 4; Y, X = ny // s, nx // s; B = lambda v: v[:Y * s, :X * s].reshape(Y, s, X, s).mean((1, 3))
    np.savez_compressed(a.out, share=B(dif.astype(np.float32)), mean_difference=B(np.where(dif, d, 0).astype(np.float32)), mask_differs=B((M != mo).astype(np.float32)), lat=LA[:Y * s].reshape(Y, s).mean(1), lon=LO[:X * s].reshape(X, s).mean(1), h=B(H.astype(np.float32)))
