"""Flood map, Galveston100m: the control points, chosen by the rules used for Louisiana (control_points.py, control_cells.py).

A control point is a gauge the LSTM forecasts now, with a cell of the numerical model that behaves like the gauge. For every
gauge of the domain the water level of the cells within --radius cells (depth - h) is compared with the hourly observations
within --days days of the landfall of the run the mapping model is trained on (--run). A cell can stand for a gauge if it is
  always water   deeper than --min-depth-ocean (ocean-model cell; the ocean model keeps 0.1 m on a dry cell) or --min-depth-land
                 (land-model cell: channel or lake, not flooded land) in every hour of every packed run
  interface      not within --interface-cells cells of the line at which the two models meet (mask_rho changes)
  boundary       not within --edge-cells cells of the edge of the grid
Among these the best-correlated cell is found and the nearest cell whose correlation is within --tolerance of it is taken.
The gauge is used if it has --min-hours observed hours in the window, correlation at least --min-r, a standard deviation of
the model between --min-std and --max-std times the observed one, and a forecast now (status ok).
The same scores at the chosen cell in the other run (--check-run) are written for information; they choose nothing.
With --check-run "" there is one run only (Texas100m: the Harvey run of Ziyan Lei; scripts/p2m/texas).
Input : --runs DIR (depth_<run>.npy, info_<run>.npz, grid.npz of pack_shared_run.py), --obs NPZ (observations_of_the_runs.py),
        --table CSV (gauges of the domain with i_xi, j_eta, to_navd88_add_m)
Output: --out DIR (new): control_cells.csv (every gauge), controls_used.csv (the control points, by station_id),
        controls.npz (level of the model and observed level in NAVD88 at the control points for every hour of both runs)
Usage : python control_cells_packed.py --runs DIR --obs FILE --table FILE --out DIR
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def grow(mask: np.ndarray, k: int) -> np.ndarray:
    m = mask.copy()
    for _ in range(k):
        n = m.copy()
        n[1:, :] |= m[:-1, :]; n[:-1, :] |= m[1:, :]; n[:, 1:] |= m[:, :-1]; n[:, :-1] |= m[:, 1:]
        n[1:, 1:] |= m[:-1, :-1]; n[:-1, :-1] |= m[1:, 1:]; n[1:, :-1] |= m[:-1, 1:]; n[:-1, 1:] |= m[1:, :-1]
        m = n
    return m


def scores(obs: np.ndarray, M: np.ndarray):
    """obs [T], M [T, n] -> correlation, bias (model - observed), RMSE after the bias, ratio of standard deviations, hours; per column."""
    ok = np.isfinite(obs); n = int(ok.sum()); nan = np.full(M.shape[1], np.nan)
    if n < 48 or np.std(obs[ok]) < 1e-4:
        return nan, nan, nan, nan, n
    o = obs[ok].astype(np.float64); m = M[ok].astype(np.float64); bias = (m - o[:, None]).mean(0); so = o.std(); sm = m.std(0)
    with np.errstate(all="ignore"):
        r = ((m - m.mean(0)) * (o - o.mean())[:, None]).mean(0) / (sm * so); r[sm < 1e-4] = np.nan
    return r, bias, np.sqrt(((m - bias[None, :] - o[:, None]) ** 2).mean(0)), sm / so, n


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--obs", required=True); ap.add_argument("--table", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--run", default="Harvey"); ap.add_argument("--landfall", default="2017-08-26 03:00"); ap.add_argument("--check-run", default="Nicholas"); ap.add_argument("--check-landfall", default="2021-09-14 05:00")
    ap.add_argument("--days", type=float, default=5); ap.add_argument("--radius", type=int, default=20); ap.add_argument("--min-depth-ocean", type=float, default=0.25); ap.add_argument("--min-depth-land", type=float, default=0.1)
    ap.add_argument("--interface-cells", type=int, default=3); ap.add_argument("--edge-cells", type=int, default=10); ap.add_argument("--tolerance", type=float, default=0.02)
    ap.add_argument("--min-r", type=float, default=0.8); ap.add_argument("--min-std", type=float, default=0.5); ap.add_argument("--max-std", type=float, default=2.0); ap.add_argument("--min-hours", type=int, default=200)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); R = Path(a.runs)
    g = np.load(R / "grid.npz"); h = g["h"].astype(np.float64); roms = g["mask_rho"] == 1; lon, lat = g["lon"], g["lat"]; NY, NX = h.shape
    runs = [a.run] + ([a.check_run] if a.check_run else []); info = {r: np.load(R / f"info_{r}.npz") for r in runs}; mm = {r: np.load(R / f"depth_{r}.npy", mmap_mode="r") for r in runs}
    times = {r: pd.DatetimeIndex(pd.to_datetime(info[r]["times"])) for r in runs}; dmin = np.minimum.reduce([info[r]["dmin"] for r in runs])
    always = np.where(roms, dmin > a.min_depth_ocean, dmin >= a.min_depth_land)
    iface = np.zeros((NY, NX), bool); iface[1:, :] |= roms[1:, :] != roms[:-1, :]; iface[:-1, :] |= roms[1:, :] != roms[:-1, :]; iface[:, 1:] |= roms[:, 1:] != roms[:, :-1]; iface[:, :-1] |= roms[:, 1:] != roms[:, :-1]
    near = grow(iface, a.interface_cells - 1); edge = np.minimum.reduce([np.arange(NY)[:, None] + 0 * np.arange(NX)[None, :], (NY - 1 - np.arange(NY))[:, None] + 0 * np.arange(NX)[None, :],
                                                                         np.arange(NX)[None, :] + 0 * np.arange(NY)[:, None], (NX - 1 - np.arange(NX))[None, :] + 0 * np.arange(NY)[:, None]])
    valid = always & ~near & (edge >= a.edge_cells)
    print(f"cells that are always water {int(always.sum())}; near the interface {int(near.sum())}; cells a gauge can use {int(valid.sum())}")
    win = {}
    for r, lf in zip(runs, (a.landfall, a.check_landfall)):
        dt = np.abs((times[r] - pd.Timestamp(lf)) / pd.Timedelta(hours=1)); win[r] = np.where(dt <= a.days * 24)[0]; print(f"{r}: hours compared {times[r][win[r][0]]} to {times[r][win[r][-1]]} ({len(win[r])})")
    z = np.load(a.obs); okey = {(s, i): k for k, (s, i) in enumerate(zip(z["source"], z["station_id"]))}
    for r in runs:
        assert list(z[f"time_{r}"]) == [t.strftime("%Y-%m-%d %H:%M:%S") for t in times[r]], f"the observations do not cover the hours of {r}"
    tab = pd.read_csv(a.table, dtype={"station_id": str}); recs = []; tab = tab[[(s, i) in okey for s, i in zip(tab.source, tab.station_id)]].reset_index(drop=True)
    box = [(max(0, int(j) - a.radius), min(NY, int(j) + a.radius + 1), max(0, int(i) - a.radius), min(NX, int(i) + a.radius + 1)) for j, i in zip(tab.j_eta, tab.i_xi)]
    w = win[a.run]; blks = [np.empty((len(w), b[1] - b[0], b[3] - b[2]), np.float32) for b in box]
    for n, k_ in enumerate(w):                                              # whole hours are read one after the other (fast on the file system), the windows cut from them
        x = np.asarray(mm[a.run][k_])
        for b, B in zip(box, blks):
            B[n] = x[b[0]:b[1], b[2]:b[3]]
    print(f"{a.run}: {len(w)} hours read for {len(tab)} gauges", flush=True)
    for q in tab.itertuples():
        key = (q.source, q.station_id)
        k = okey[key]; add = float(q.to_navd88_add_m) if np.isfinite(q.to_navd88_add_m) else 0.0; j, i = int(q.j_eta), int(q.i_xi); r0 = a.run; w = win[r0]
        obs = z[f"obs_{r0}"][k, w].astype(np.float64) + add; j0, j1, i0, i1 = box[q.Index]
        blk = blks[q.Index].astype(np.float64) - h[None, j0:j1, i0:i1]
        r, bias, rm, sr, n = scores(obs, blk.reshape(len(w), -1)); JJ, II = np.meshgrid(np.arange(j0, j1), np.arange(i0, i1), indexing="ij"); JJ, II = JJ.ravel(), II.ravel()
        dist = np.hypot(JJ - j, II - i); own = int(np.where((JJ == j) & (II == i))[0][0]); v = valid[JJ, II] & np.isfinite(r)
        rec = {"source": q.source, "station_id": q.station_id, "name": q.name, "lat": q.lat, "lon": q.lon, "status": str(z["status"][k]), "datum_known": bool(np.isfinite(q.to_navd88_add_m)), "to_navd88_add_m": add,
               "obs_hours": int(np.isfinite(obs).sum()), "obs_range_m": float(np.nanmax(obs) - np.nanmin(obs)) if np.isfinite(obs).any() else np.nan, "j": j, "i": i,
               "own_model": "ROMS" if roms[j, i] else "WRF-Hydro", "own_h_m": float(h[j, i]), "own_always_water": bool(always[j, i]), "own_r": float(r[own]), "own_std_ratio": float(sr[own]),
               "valid_cells_within_radius": int(valid[JJ, II].sum())}
        if v.any():
            best = float(np.nanmax(r[v])); c = np.where(v & (r >= best - a.tolerance))[0]; c = int(c[np.argmin(dist[c])]); bj, bi = int(JJ[c]), int(II[c])
            rec.update({"best_j": bj, "best_i": bi, "best_dist_cells": float(dist[c]), "best_model": "ROMS" if roms[bj, bi] else "WRF-Hydro", "best_h_m": float(h[bj, bi]), "best_min_depth_m": float(dmin[bj, bi]),
                        "cell_lat": float(lat[bj, bi]), "cell_lon": float(lon[bj, bi]), "best_r": float(r[c]), "best_bias_m": float(bias[c]), "best_rmse_unbiased_m": float(rm[c]), "best_std_ratio": float(sr[c]), "best_r_any_valid_cell": best})
        recs.append(rec)
    C = pd.DataFrame(recs); r1 = a.check_run or a.run; w1 = win[r1] if a.check_run else []; cj = C.best_j.fillna(0).to_numpy(int); ci = C.best_i.fillna(0).to_numpy(int); M1 = np.empty((len(w1), len(C)))
    for n, k_ in enumerate(w1):
        M1[n] = np.asarray(mm[r1][k_])[cj, ci] - h[cj, ci]
    for n in range(len(C)):                                                # the chosen cell in the other run, for information
        if a.check_run and np.isfinite(C.best_r[n]):
            o1 = z[f"obs_{r1}"][okey[(C.source[n], C.station_id[n])], w1].astype(np.float64) + C.to_navd88_add_m[n]; s1 = scores(o1, M1[:, [n]])
            for c_, v_ in zip(("check_obs_hours", "check_r", "check_bias_m", "check_rmse_unbiased_m", "check_std_ratio"), (s1[4], float(s1[0][0]), float(s1[1][0]), float(s1[2][0]), float(s1[3][0]))):
                C.loc[n, c_] = v_
    C["used"] = (C.obs_hours >= a.min_hours) & (C.best_r >= a.min_r) & (C.best_std_ratio >= a.min_std) & (C.best_std_ratio <= a.max_std) & (C.status == "ok")
    C.to_csv(out / "control_cells.csv", index=False); U = C[C.used].sort_values("station_id").reset_index(drop=True); U.to_csv(out / "controls_used.csv", index=False)
    has = C.obs_hours >= a.min_hours
    L = [f"gauges of the domain with a row in the dataset: {len(C)}", f"with at least {a.min_hours} observed hours within {a.days:g} days of the landfall of {a.run}: {int(has.sum())}",
         f"of these, with a cell that is always water within {a.radius} cells: {int((has & C.best_r.notna()).sum())}", f"correlation at least {a.min_r}: {int((has & (C.best_r >= a.min_r)).sum())}",
         f"and standard deviation of the model {a.min_std} to {a.max_std} times the observed: {int((has & (C.best_r >= a.min_r) & (C.best_std_ratio >= a.min_std) & (C.best_std_ratio <= a.max_std)).sum())}",
         f"and forecast by the LSTM now, used as control points: {len(U)}"]
    (out / "summary.txt").write_text("\n".join(L), encoding="utf-8"); print("\n".join(L))
    o = {"station_id": U.station_id.to_numpy(str), "source": U.source.to_numpy(str), "best_j": U.best_j.to_numpy(int), "best_i": U.best_i.to_numpy(int)}; bj, bi = o["best_j"], o["best_i"]
    for r in runs:
        x = np.empty((len(times[r]), len(U)), np.float32)
        for k0 in range(len(x)):
            x[k0] = np.asarray(mm[r][k0])[bj, bi] - h[bj, bi].astype(np.float32)
        o[f"model_{r}"] = x; o[f"times_{r}"] = info[r]["times"]
        o[f"observed_{r}"] = np.stack([z[f"obs_{r}"][okey[(s, i)]] for s, i in zip(U.source, U.station_id)], 1) + U.to_navd88_add_m.to_numpy(np.float32)[None, :]
    np.savez_compressed(out / "controls.npz", **o); pd.set_option("display.width", 250)
    print(U[["station_id", "name", "best_model", "best_h_m", "best_dist_cells", "best_r", "best_bias_m", "best_rmse_unbiased_m", "best_std_ratio"] + (["check_r", "check_bias_m", "check_std_ratio"] if a.check_run else [])].round(2).to_string()); print("->", out)


if __name__ == "__main__":
    main()
