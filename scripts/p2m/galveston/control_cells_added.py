"""Flood map, Galveston100m: more control points on the inland rivers, added to those of control_cells_packed.py.

control_cells_packed.py asks for a cell that is water in every hour of every packed run; inland, the channels of the land model
fall dry at times and almost no gauge passes. Here a gauge that was not taken can stand on a cell that is water in at least
--min-water-share of the hours of the training run. In the hours the cell is dry its level is the level of its bed (depth - h
with no depth), and the observed input is not allowed below that level (inputs_packed.py, bed_level_m). The other rules are
those of control_cells_packed.py: cell within --radius cells of the gauge (5: the windows stored by pack_shared_run.py), not
near the line at which the two models meet, not near the edge; level of the cell compared with the observations within
--days days of the landfall of the training run; the best-correlated cell, or the nearest within --tolerance of it; used if
it has --min-hours observed hours, correlation at least --min-r and a standard deviation between --min-std and --max-std times
the observed one, and the LSTM forecasts it now. The gauge must also have --min-hours observed hours around the landfall of
the other run, because the comparison there needs them (availability only; its scores there choose nothing).
Input : --runs DIR, --obs NPZ, --first DIR (control_cells.csv, controls_used.csv, controls.npz of control_cells_packed.py)
Output: --out DIR (new): added_cells.csv (every gauge looked at), controls_used.csv and controls.npz (the first control points
        followed by the added ones)
Usage : python control_cells_added.py --runs DIR --obs FILE --first DIR --out DIR
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from control_cells_packed_v2 import grow, scores  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--obs", required=True); ap.add_argument("--first", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--run", default="Harvey"); ap.add_argument("--landfall", default="2017-08-26 03:00"); ap.add_argument("--check-run", default="Nicholas"); ap.add_argument("--check-landfall", default="2021-09-14 05:00")
ap.add_argument("--days", type=float, default=5); ap.add_argument("--min-water-share", type=float, default=0.9); ap.add_argument("--min-depth-ocean", type=float, default=0.25); ap.add_argument("--min-depth-land", type=float, default=0.1)
ap.add_argument("--interface-cells", type=int, default=3); ap.add_argument("--edge-cells", type=int, default=10); ap.add_argument("--tolerance", type=float, default=0.02)
ap.add_argument("--min-r", type=float, default=0.8); ap.add_argument("--min-std", type=float, default=0.5); ap.add_argument("--max-std", type=float, default=2.0); ap.add_argument("--min-hours", type=int, default=200)
a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); R = Path(a.runs); F = Path(a.first)
g = np.load(R / "grid.npz"); h = g["h"].astype(np.float64); roms = g["mask_rho"] == 1; lon, lat = g["lon"], g["lat"]; NY, NX = h.shape
iface = np.zeros((NY, NX), bool); iface[1:, :] |= roms[1:, :] != roms[:-1, :]; iface[:-1, :] |= roms[1:, :] != roms[:-1, :]; iface[:, 1:] |= roms[:, 1:] != roms[:, :-1]; iface[:, :-1] |= roms[:, 1:] != roms[:, :-1]
near = grow(iface, a.interface_cells - 1); JJg, IIg = np.meshgrid(np.arange(NY), np.arange(NX), indexing="ij"); edge = np.minimum.reduce([JJg, NY - 1 - JJg, IIg, NX - 1 - IIg]); ok_place = ~near & (edge >= a.edge_cells)
runs = [a.run, a.check_run]; info = {r: np.load(R / f"info_{r}.npz") for r in runs}; W = {r: info[r]["window"] for r in runs}; rad = int(info[a.run]["radius"]); nw = 2 * rad + 1
times = {r: pd.DatetimeIndex(pd.to_datetime(info[r]["times"])) for r in runs}; win = {r: np.asarray(np.abs((times[r] - pd.Timestamp(lf)) / pd.Timedelta(hours=1)) <= a.days * 24) for r, lf in zip(runs, (a.landfall, a.check_landfall))}
sid = {(s, i): k for k, (s, i) in enumerate(zip(info[a.run]["source"], info[a.run]["station_id"]))}; z = np.load(a.obs); okey = {(s, i): k for k, (s, i) in enumerate(zip(z["source"], z["station_id"]))}
C = pd.read_csv(F / "control_cells.csv", dtype={"station_id": str}); U0 = pd.read_csv(F / "controls_used.csv", dtype={"station_id": str}); c0 = np.load(F / "controls.npz"); assert list(U0.station_id) == list(c0["station_id"])
recs = []; series = {}
for q in C[~C.used].itertuples():
    key = (q.source, q.station_id); k = sid[key]; ko = okey[key]; add = float(q.to_navd88_add_m) if np.isfinite(q.to_navd88_add_m) else 0.0; j, i = int(info[a.run]["j_eta"][k]), int(info[a.run]["i_xi"][k])
    JJ, II = np.meshgrid(np.clip(j + np.arange(-rad, rad + 1), 0, NY - 1), np.clip(i + np.arange(-rad, rad + 1), 0, NX - 1), indexing="ij"); JJ, II = JJ.ravel(), II.ravel(); hc = h[JJ, II]
    D = W[a.run][:, k].reshape(len(times[a.run]), -1).astype(np.float64); water = D > np.where(roms[JJ, II], a.min_depth_ocean, a.min_depth_land - 1e-9)[None, :]; share = water.mean(0)
    obs = z[f"obs_{a.run}"][ko].astype(np.float64) + add; w = win[a.run]; r, bias, rm, sr, n = scores(obs[w], D[w] - hc[None, :]); obs1 = z[f"obs_{a.check_run}"][ko].astype(np.float64) + add; n1 = int(np.isfinite(obs1[win[a.check_run]]).sum())
    v = (share >= a.min_water_share) & ok_place[JJ, II] & np.isfinite(r); dist = np.hypot(JJ - j, II - i)
    rec = {"source": q.source, "station_id": q.station_id, "name": q.name, "lat": q.lat, "lon": q.lon, "status": q.status, "to_navd88_add_m": add, "obs_hours": n, f"obs_hours_{a.check_run}": n1, "cells_possible": int(v.sum()), "used": False}
    if v.any():
        best = float(np.nanmax(r[v])); cc = np.where(v & (r >= best - a.tolerance))[0]; cc = int(cc[np.argmin(dist[cc])]); bj, bi = int(JJ[cc]), int(II[cc])
        D1 = W[a.check_run][:, k].reshape(len(times[a.check_run]), -1)[:, cc].astype(np.float64); r1, b1, rm1, sr1, _ = scores(obs1[win[a.check_run]], (D1 - hc[cc])[win[a.check_run]][:, None])
        rec.update({"best_j": bj, "best_i": bi, "best_dist_cells": float(dist[cc]), "best_model": "ROMS" if roms[bj, bi] else "WRF-Hydro", "best_h_m": float(hc[cc]), "bed_level_m": float(-hc[cc]), "water_share_training_run": float(share[cc]),
                    "water_share_window": float(water[w, cc].mean()), f"water_share_{a.check_run}": float((D1 > a.min_depth_land - 1e-9).mean()), "cell_lat": float(lat[bj, bi]), "cell_lon": float(lon[bj, bi]), "best_r": float(r[cc]), "best_bias_m": float(bias[cc]),
                    "best_rmse_unbiased_m": float(rm[cc]), "best_std_ratio": float(sr[cc]), "check_r": float(r1[0]), "check_bias_m": float(b1[0]), "check_std_ratio": float(sr1[0])})
        rec["used"] = bool(q.status == "ok" and n >= a.min_hours and n1 >= a.min_hours and r[cc] >= a.min_r and a.min_std <= sr[cc] <= a.max_std)
        if rec["used"]:
            series[key] = {a.run: D[:, cc] - hc[cc], a.check_run: D1 - hc[cc], "obs_" + a.run: obs, "obs_" + a.check_run: obs1}
    recs.append(rec)
A = pd.DataFrame(recs); A.to_csv(out / "added_cells.csv", index=False); N = A[A.used].sort_values("station_id").reset_index(drop=True)
U0["kind"] = "water in every hour of both runs"; N["kind"] = f"water in at least {a.min_water_share:.0%} of the hours of {a.run}"; U = pd.concat([U0, N], ignore_index=True); U["used"] = True; U.to_csv(out / "controls_used.csv", index=False)
o = {"station_id": U.station_id.to_numpy(str), "source": U.source.to_numpy(str), "best_j": U.best_j.to_numpy(int), "best_i": U.best_i.to_numpy(int)}
for r in runs:
    o[f"model_{r}"] = np.concatenate([c0[f"model_{r}"], np.stack([series[(s, i)][r] for s, i in zip(N.source, N.station_id)], 1).astype(np.float32)], 1); o[f"times_{r}"] = c0[f"times_{r}"]
    o[f"observed_{r}"] = np.concatenate([c0[f"observed_{r}"], np.stack([series[(s, i)]["obs_" + r] for s, i in zip(N.source, N.station_id)], 1).astype(np.float32)], 1)
np.savez_compressed(out / "controls.npz", **o)
L = [f"gauges not taken by the first selection: {len(A)}", f"with a cell within {rad} cells that is water in at least {a.min_water_share:.0%} of the hours of {a.run} (and not near the interface or the edge): {int((A.cells_possible > 0).sum())}",
     f"of these, with at least {a.min_hours} observed hours around both landfalls and forecast now: {int(((A.cells_possible > 0) & (A.obs_hours >= a.min_hours) & (A[f'obs_hours_{a.check_run}'] >= a.min_hours) & (A.status == 'ok')).sum())}",
     f"and correlation at least {a.min_r} and standard deviation {a.min_std} to {a.max_std} times the observed: {len(N)} added", f"control points in all: {len(U)} ({len(U0)} of the first selection)"]
(out / "summary.txt").write_text("\n".join(L), encoding="utf-8"); print("\n".join(L)); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(N[["station_id", "name", "lat", "lon", "best_dist_cells", "water_share_training_run", f"water_share_{a.check_run}", "best_r", "best_std_ratio", "best_bias_m", "check_r", "check_bias_m"]].round(2).to_string())
