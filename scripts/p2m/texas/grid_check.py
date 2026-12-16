"""Flood map, Texas100m: is the grid of the Harvey run shared by Ziyan Lei the grid of the operational Texas100m forecasts?

Only reads. Prints the shapes, the corner coordinates and the spacing of both grids, where the operational grid sits in the
grid of the Harvey run, the difference of the bed (h) and of the model mask on the common cells, what one hour of the Harvey
run holds in the wet, dry and land cells, and how many operational cycles keep both the ocean and the land files.
Usage: python grid_check.py [--hour 120]
"""
import argparse, glob, os
from pathlib import Path
import netCDF4 as nc
import numpy as np

S = Path("/work/zlei2/share/P2M"); A = Path("/work/zlei2/output/LSU_operational_system_qbd/results/Texas100m")
ap = argparse.ArgumentParser(); ap.add_argument("--hour", type=int, default=120); ap.add_argument("--branch", default="NAM"); ap.add_argument("--grid", default="/work/yixuan97/subdomainLSTM/gridmap/Texas100m_grid_small.nc"); a = ap.parse_args()

r = nc.Dataset(S / "ROMS_Harvey_Exp1_fully_coupled.nc"); r.set_auto_maskandscale(False); w = nc.Dataset(S / "WRFHydro_Harvey_Exp1_fully_coupled.nc"); w.set_auto_maskandscale(False)
lat, lon, h, m = (np.asarray(w[k][:]) for k in ("lat", "lon", "h", "domain_mask")); lr, lo, hr, mr = (np.asarray(r[k][:]) for k in ("lat", "lon", "h", "domain_mask"))
print(f"Harvey run, full grid {h.shape}: lat {lat[0]:.5f} to {lat[-1]:.5f} (step {np.diff(lat).mean():.6f}, spread {np.ptp(np.diff(lat)):.1e}), lon {lon[0]:.5f} to {lon[-1]:.5f} (step {np.diff(lon).mean():.6f}, spread {np.ptp(np.diff(lon)):.1e})")
print(f"  ocean-model part {hr.shape}: same as full[0:3548, 1279:3800]: lat {np.array_equal(lr, lat[:3548])}, lon {np.array_equal(lo, lon[1279:])}, h {np.array_equal(hr, h[:3548, 1279:])}, mask {np.array_equal(mr, m[:3548, 1279:])}")
print(f"  cells of the ocean model {int(m.sum())} ({m.mean() * 100:.1f}%), outside the ocean-model part {int(m.sum() - mr.sum())}; h from {h.min():.1f} to {h.max():.1f} m; land cells with h > 0: {int(((m == 0) & (h > 0)).sum())}, ocean cells with h < 0: {int(((m == 1) & (h < 0)).sum())}")

k = a.hour; t = float(r["time"][k]); z = np.asarray(r["zeta"][k]); wd = np.asarray(r["wetdry_mask_rho"][k]); kw = int(np.where(np.asarray(w["time"][:]) == t)[0][0]); s = np.asarray(w["sfcheadsubrt"][kw]) / 1000.0
oc = mr == 1; wet = oc & (wd == 1); dry = oc & (wd == 0); d = z + hr
print(f"hour {t:.0f} after 2017-08-23 00: ocean cells wet {int(wet.sum())}, dry {int(dry.sum())}")
print(f"  wet ocean cells: zeta {np.percentile(z[wet], [0, 1, 50, 99, 100]).round(2)}, depth zeta + h {np.percentile(d[wet], [0, 1, 5, 50]).round(3)}")
if dry.any(): print(f"  dry ocean cells: zeta + h {np.percentile(d[dry], [0, 1, 50, 99, 100]).round(3)}")
print(f"  land cells: surface water {np.percentile(s[m == 0], [50, 90, 99, 99.9, 100]).round(3)} m, deeper than 0.11 m {(s[m == 0] > 0.11).mean() * 100:.1f}%; ocean cells of the land file not zero {int((s[m == 1] != 0).sum())}")

cyc = sorted(p for p in os.listdir(A) if p.isdigit()); both = []; ocean_only = []; closed = []
for c in cyc:
    f = A / c / a.branch
    if not os.access(f, os.R_OK | os.X_OK): closed.append(c); continue
    no, nh = len(glob.glob(str(f / "ocean_his_*.nc"))), len(glob.glob(str(f / "hydro_*.nc")))
    (both if no >= 24 and nh >= 24 else ocean_only).append((c, no, nh))
print(f"operational cycles: {len(cyc)} folders, with ocean and land files {len(both)} ({both[0][0] if both else ''} to {both[-1][0] if both else ''}), not both {len(ocean_only)}, no access {len(closed)}")
print("  not both:", " ".join(f"{c}({no},{nh})" for c, no, nh in ocean_only)[:1500])
if both:
    c = both[-1][0]; f = A / c / a.branch; of = sorted(glob.glob(str(f / "ocean_his_*.nc")))[0]; hf = sorted(glob.glob(str(f / "hydro_*.nc")))[0]
    o = nc.Dataset(of); o.set_auto_maskandscale(False); print(f"  ocean file: dimensions { {k: len(v) for k, v in o.dimensions.items()} }, variables {list(o.variables)}")
    g = nc.Dataset(a.grid) if "h" not in o.variables else o; g.set_auto_maskandscale(False); print(f"  h, mask and coordinates from {a.grid if g is not o else 'the ocean file'}; zeta {o['zeta'].shape}")
    ho = np.asarray(g["h"][:]); mo = np.asarray(g["mask_rho"][:]); la = np.asarray(g["lat_rho"][:]); ln = np.asarray(g["lon_rho"][:]); assert ho.shape == o["zeta"].shape[-2:], "the grid file has another shape than the forecast"
    print(f"operational cycle {c}: ocean file {Path(of).name}, grid {ho.shape}; lat {la.min():.5f} to {la.max():.5f}, lon {ln.min():.5f} to {ln.max():.5f}; lat varies along a row by {np.ptp(la, 1).max():.1e}, lon along a column by {np.ptp(ln, 0).max():.1e}")
    print(f"  step lat {np.diff(la[:, 0]).mean():.6f}, lon {np.diff(ln[0]).mean():.6f}; ocean-model cells {int((mo > 0.5).sum())}")
    x = nc.Dataset(hf); x.set_auto_maskandscale(False); print(f"  land file {Path(hf).name}: dimensions { {k: len(v) for k, v in x.dimensions.items()} }, variables {list(x.variables)[:12]}")
    sv = x["sfcheadsubrt"]; print(f"  sfcheadsubrt {sv.shape}")
    j0 = int(np.abs(lat - la[0, 0]).argmin()); i0 = int(np.abs(lon - ln[0, 0]).argmin()); print(f"  its first cell is cell (row {j0}, column {i0}) of the full Harvey grid: off by {abs(lat[j0] - la[0, 0]):.1e} deg lat, {abs(lon[i0] - ln[0, 0]):.1e} deg lon")
    ny, nx = min(ho.shape[0], h.shape[0] - j0), min(ho.shape[1], h.shape[1] - i0); H = h[j0:j0 + ny, i0:i0 + nx]; M = m[j0:j0 + ny, i0:i0 + nx]; O = ho[:ny, :nx]; MO = mo[:ny, :nx] > 0.5
    print(f"  common part {ny} x {nx}: lat off at the far end {abs(lat[j0 + ny - 1] - la[ny - 1, 0]):.1e}, lon {abs(lon[i0 + nx - 1] - ln[0, nx - 1]):.1e}")
    dh = np.abs(H - O); print(f"  h: cells that differ by more than 0.01 m {int((dh > 0.01).sum())} of {dh.size} ({(dh > 0.01).mean() * 100:.2f}%), by more than 0.5 m {int((dh > 0.5).sum())}; largest {dh.max():.2f} m, median of those that differ {np.median(dh[dh > 0.01]) if (dh > 0.01).any() else 0:.2f} m")
    print(f"  model mask: differs in {int((M.astype(bool) != MO).sum())} cells; ocean in Harvey only {int((M.astype(bool) & ~MO).sum())}, ocean in operational only {int((~M.astype(bool) & MO).sum())}")
    if sv.shape[-2:] == h.shape: print("  the land file of the operational run has the shape of the full Harvey grid")
