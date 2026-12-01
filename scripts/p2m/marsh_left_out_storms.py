"""Flood map trial, marsh half: storms of the training years, each left out of the fit in turn, scored as depth of the map.

The nine replayed forecast times hold one storm the marsh fit has not seen (Francine). The training years 2016 to 2023 hold
nine more (Harvey, Nate, Gordon, Barry, Cristobal, Laura, Delta, Zeta, Ida). For each of them the water level of the marsh
gauges is fitted again without the storm and the week before and after it (Ida: 15 Aug to 15 Sep 2021), with the settings of
the model in use (marsh_obs_variants.py --save-model), and the storm hours are put through the grid step of the product
(floodmap_cycle.py): a cell takes the level of its 4 nearest marsh gauges minus the ground of the grid. Scored as in
floodmap_replay_score.py: at every gauge the median of the map cells within --radius cells of it, against the observed depth
(observed level minus the surveyed marsh surface, not below zero).
Both sets of coefficients of the product are tested: the one used with the readings of the forecast time (lead 0) and the one
used with the forecasts (leads 1 to 6). The inputs here are the OBSERVED levels of the real-time gauges at the valid hour: the
water-level model was trained on these years, so its forecasts of these storms would prove nothing, and its error is not in
these scores. The means, percentiles and scales of the inputs are those of the model in use (all training hours); only the
regression leaves the storm out. The trench step of the product is not applied (it did not change the scores at the gauges).
Francine (after the training years, nothing left out, observed inputs) is scored the same way for comparison.
The fit with nothing left out must reproduce the coefficients of the model in use; the script stops if it does not.
Input : --dataset DIR (values, wind_u, wind_v), --model model.npz, --cells cells.npz (marsh_map.py --save-cells), --grid a floodmap.nc of the product (lat, lon)
Output: --out DIR: storms.csv (per storm, set of coefficients and kind of depth), sites.csv (per storm, set and gauge), summary.txt
Usage : python marsh_left_out_storms.py --dataset DIR --model FILE --cells FILE --grid FILE --out DIR
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from marsh_obs_fit import FR_STORM, IDA_OUT, IDA_STORM, fill  # noqa: E402
from marsh_obs_variants import PAD, VAL, VARIANTS, solve, sums, trail  # noqa: E402

SETS = {"observed": "coefficients used with the readings of the forecast time (lead 0)", "forecast": "coefficients used with the forecasts (leads 1 to 6)"}
KINDS = {"map": "map: level of the 4 nearest marsh gauges minus the ground of the grid", "own": "fitted level of the gauge itself on its surveyed marsh surface"}


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("dataset", "model", "cells", "grid", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--until", default="2024-12-31"); ap.add_argument("--noise", type=float, default=0.08); ap.add_argument("--d0", type=float, default=30.0); ap.add_argument("--radius", type=int, default=3)
    ap.add_argument("--wet", type=float, default=0.05, help="a depth above this counts as water on the marsh (m)"); ap.add_argument("--core", type=float, default=1.2, help="observed largest depth that counts as the core of the surge (m)")
    ap.add_argument("--min-hours", type=float, default=0.6, help="share of the storm hours a gauge must have observed to be scored")
    ap.add_argument("--save-levels", help="NPZ: the hourly level of every gauge in every storm from both sets of coefficients (the storm left out of the fit), with the observed level, the surveyed marsh surface and the normal level of the gauge"); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "summary.txt").exists(), f"{out} has results already"; t00 = time.time(); ds = Path(a.dataset)
    m = np.load(a.model); keys = list(zip(m["input_source"], m["input_station"])); P = len(keys); site = list(m["site"]); S = len(site); mu, cov, lam = m["input_mean"], m["input_cov"], float(m["fill_lam"]); NN = m["hinge_nearest"]; K = NN.shape[1]
    ok = m["fitted"]; surf = m["marsh_surface"]; lat, lon = m["lat"], m["lon"]; vname = {"observed": str(m["variant_observed_inputs"]), "forecast": str(m["variant_forecast_inputs"])}
    st = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); row = {(s, i): k for k, (s, i) in enumerate(zip(st.source, st.station_id))}
    tr = [str(x) for x in m["train"]]; i0, i1, i2 = (int(tm.get_indexer([pd.Timestamp(x)])[0]) for x in (tr[0], tr[1], a.until)); tt = tm[i0:i2]; T = len(tt); train = np.arange(T) < (i1 - i0)
    rin = [row[k] for k in keys]; rs = [row[("CRMS", i)] for i in site]
    X = np.asarray(vals[rin, i0:i2], np.float64).T; Y = np.asarray(vals[rs, i0:i2], np.float64).T; Xf = fill(X, mu, cov, lam)
    HG = np.concatenate([np.maximum(Xf - m["hinge_q95"][None, :], 0), np.maximum(Xf - m["hinge_q99"][None, :], 0)], 1) / m["hinge_scale"][None, :]
    wu = np.asarray(np.load(ds / "wind_u.npy", mmap_mode="r")[rs, i0:i2], np.float64).T; wv = np.asarray(np.load(ds / "wind_v.npy", mmap_mode="r")[rs, i0:i2], np.float64).T
    sp = np.hypot(wu, wv); tx, ty = np.nan_to_num(wu * sp), np.nan_to_num(wv * sp); W = np.stack([trail(tx, 3), trail(ty, 3), trail(tx, 12), trail(ty, 12)], 2) / m["wind_scale"][None]
    ilat = np.array([st.lat[r] for r in rin]); ilon = np.array([st.lon[r] for r in rin]); dist = np.hypot((lon[:, None] - ilon[None, :]) * np.cos(np.deg2rad(29.7)) * 111.2, (lat[:, None] - ilat[None, :]) * 111.2)
    print(f"{P} inputs, {S} gauges ({int(ok.sum())} fitted), {T} hours; prepared in {time.time() - t00:.0f} s", flush=True)

    # windows: (hours taken out of the fit, hours scored)
    win = {k: (np.asarray((tt >= pd.Timestamp(v[0]) - PAD) & (tt < pd.Timestamp(v[1]) + PAD)), np.where((tt >= v[0]) & (tt < v[1]))[0]) for k, v in VAL.items()}
    win["Ida 2021"] = (np.asarray((tt >= IDA_OUT[0]) & (tt < IDA_OUT[1])), np.where((tt >= IDA_STORM[0]) & (tt <= IDA_STORM[1]))[0])
    FR = "Francine 2024 (after the training years, nothing left out)"; evF = np.where((tt >= FR_STORM[0]) & (tt < FR_STORM[1]))[0]
    G = np.arange(P); HC = P + np.arange(2 * K); WC = P + 2 * K + np.arange(4); LV = {(k, v): np.full((len(w[1]), S), np.nan) for k, w in win.items() for v in SETS}; LV.update({(FR, v): np.full((len(evF), S), np.nan) for v in SETS}); worst = 0.0
    for s in np.where(ok)[0]:
        nn = NN[s]; nh = np.concatenate([nn, P + nn]); F = np.concatenate([Xf, HG[:, nh], W[:, s]], 1); y = Y[:, s]; mk = train & np.isfinite(y)
        tot = sums(F[mk], y[mk]); ws = {k: sums(F[mk & w[0]], y[mk & w[0]]) for k, w in win.items()}
        for v in SETS:
            near, hinge, wind = VARIANTS[vname[v]]; cols = np.concatenate([G] + ([HC] if hinge else []) + ([WC] if wind else []))
            sig2 = np.concatenate([a.noise ** 2 * (1 + (dist[s] / a.d0) ** 2 if near else np.ones(P))] + ([np.full(2 * K, 0.05 ** 2)] if hinge else []) + ([np.full(4, 0.05 ** 2)] if wind else []))
            b, c0 = solve(tot, cols, sig2); B = m[f"coef_{v}_inputs"][s]; worst = max(worst, float(np.abs(b - B[cols]).max()), abs(float(c0 - m[f"const_{v}_inputs"][s])))      # the model in use, reproduced
            LV[(FR, v)][:, s] = c0 + F[evF][:, cols] @ b
            for k, (wm, ev) in win.items():
                b, c0 = solve(tuple(x - y_ for x, y_ in zip(tot, ws[k])), cols, sig2); LV[(k, v)][:, s] = c0 + F[ev][:, cols] @ b
    assert worst < 1e-6, f"the fit with nothing left out differs from the model in use by {worst}"
    if a.save_levels:                                                     # the hourly levels of every storm, for marsh_upper_estimate.py
        assert not Path(a.save_levels).exists(), f"{a.save_levels} exists"; names = list(win) + [FR]; sv = {"storms": np.array(names), "site": np.array(site), "lat": lat, "lon": lon, "fitted": ok, "marsh_surface": surf}
        with np.errstate(all="ignore"):
            sv["normal_level"] = np.nanmedian(Y[train], 0)
        for j, k in enumerate(names):
            ev = evF if k == FR else win[k][1]; sv[f"hours_{j}"] = np.array(tt[ev].strftime("%Y-%m-%d %H:%M"), dtype=str); sv[f"observed_{j}"] = Y[ev].astype(np.float32)
            for v in SETS:
                sv[f"level_{v}_{j}"] = LV[(k, v)].astype(np.float32)
        np.savez_compressed(a.save_levels, **sv)
    lines = [f"fit with nothing left out against the coefficients of the model in use: largest difference {worst:.1e}", f"fits done, {time.time() - t00:.0f} s"]; print(lines[-1], flush=True)

    # grid step of the product, at the cells around every gauge
    cz = np.load(a.cells); pos = {s_: k for k, s_ in enumerate(site)}; col = np.array([pos[s_] for s_ in cz["site"]]); cj, ci, nb, wt, gr = cz["jj"], cz["ii"], col[cz["neighbour"]], cz["weight"].astype(np.float64), cz["ground"].astype(np.float64)
    nc = netCDF4.Dataset(a.grid); glat, glon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); nc.close(); idx = np.full((len(glat), len(glon)), -1, np.int64); idx[cj, ci] = np.arange(len(cj))
    R = a.radius; oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); kk = np.hypot(oj, oi) <= R + 0.5; oj, oi = oj[kk], oi[kk]; cells = []
    for y_, x_ in zip(lat, lon):
        c = idx[np.clip(int(np.abs(glat - y_).argmin()) + oj, 0, len(glat) - 1), np.clip(int(np.abs(glon - x_).argmin()) + oi, 0, len(glon) - 1)]; cells.append(c[c >= 0])
    lines.append(f"gauges with map cells of the marsh half within {R} cells: {sum(len(c) > 0 for c in cells)} of {S}")

    def at_gauges(L):                                                     # [hours, gauges]: median depth of the map cells around every gauge
        o = np.full(L.shape, np.nan)
        for s, c in enumerate(cells):
            if len(c):
                d = np.maximum((L[:, nb[c]] * wt[c][None]).sum(2) - gr[c][None, :], 0); o[:, s] = np.median(d, 1) if np.isfinite(d).all() else np.nanmedian(np.where(np.isfinite(d).all(0)[None, :], d, np.nan), 1)
        return o

    rows, srows = [], []
    for (k, v), L in LV.items():
        ev = evF if k == FR else win[k][1]; obs = np.maximum(Y[ev] - surf[None, :], 0)
        with np.errstate(all="ignore"):
            D = {"map": at_gauges(L), "own": np.maximum(L - surf[None, :], 0)}
        use = ok & (np.isfinite(obs).mean(0) >= a.min_hours) & np.isfinite(D["map"]).all(0) & np.isfinite(D["own"]).all(0); n = int(use.sum())
        if n < 10:
            continue
        o = obs[:, use]; f = np.isfinite(o); om = np.nanmax(o, 0)
        for kind, name in KINDS.items():
            d = D[kind][:, use]; e = (d - o)[f]; dm = np.where(f, d, np.nan); pk = np.nanmax(dm, 0); pe = pk - om; hi = om > a.core
            rows.append({"storm": k, "coefficients": SETS[v], "depth_from": name, "hours": len(ev), "marsh_gauges": n, "hourly_rmse_m": float(np.sqrt((e ** 2).mean())), "hourly_mean_error_m": float(e.mean()),
                         "observed_share_with_water": float((o[f] > a.wet).mean()), "map_share_with_water": float((d[f] > a.wet).mean()), "largest_depth_rmse_m": float(np.sqrt((pe ** 2).mean())), "largest_depth_mean_error_m": float(pe.mean()),
                         "largest_depth_correlation": float(np.corrcoef(pk, om)[0, 1]), "observed_largest_depth_median_m": float(np.median(om)), f"gauges_observed_above_{a.core}m": int(hi.sum()),
                         f"mean_error_where_observed_above_{a.core}m": float(pe[hi].mean()) if hi.any() else np.nan})
            for j, s in enumerate(np.where(use)[0]):
                srows.append({"storm": k, "coefficients": SETS[v], "depth_from": name, "site": site[s], "lat": lat[s], "lon": lon[s], "observed_largest_depth_m": float(om[j]), "largest_depth_m": float(pk[j]),
                              "hourly_rmse_m": float(np.sqrt(np.nanmean((dm[:, j] - o[:, j]) ** 2)))})
    t = pd.DataFrame(rows); t.to_csv(out / "storms.csv", index=False); pd.DataFrame(srows).to_csv(out / "sites.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
    for v in SETS.values():
        for name in KINDS.values():
            lines += ["", f"{v} | {name}", t[(t.coefficients == v) & (t.depth_from == name)].drop(columns=["coefficients", "depth_from"]).round(2).to_string(index=False)]
    (out / "summary.txt").write_text(chr(10).join(lines), encoding="utf-8"); print(chr(10).join(lines)); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
