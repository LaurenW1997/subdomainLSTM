"""Flood map trial, marsh half: does information the gauges do not carry reduce the low bias where the surge is highest?

The water level of a marsh gauge is fitted on the levels of the real-time gauges and on the wind at the gauge itself (last 3 h
and 12 h). Where the surge is highest the fit is low in storm after storm (marsh_left_out_storms.py). Terms added here, all
linear and all from fields a forecast has (wind and rainfall, AORC in these years, HRRR in real time):
  longer wind memory at the site   wind stress at the gauge, mean of the last 24 h and 48 h
  wind field over the coast        the first --npc principal components of the wind stress at the real-time gauges (the pattern of
                                   the wind over the whole coast: where the storm is and how strong), means of the last 3, 12 and 24 h
  rainfall at the site             rainfall around the gauge, sum of the last 24 h and 72 h
Each set of terms is added to both sets of coefficients of the product (used with the readings of the forecast time, lead 0;
used with the forecasts, leads 1 to 6). The test is that of marsh_left_out_storms.py: nine storms of the training years, each
left out of the fit in turn with the week before and after, scored as depth at the marsh gauges (on the surveyed marsh surface
of the gauge, and through the grid step of the product); Francine (after the training years) with nothing left out; inputs are
the observed levels of the real-time gauges. So that a gain in storms is not paid for on ordinary days, the level of all hours
of 2024 outside Francine (after the training years) is scored too.
Input : --dataset DIR (values, wind_u, wind_v, rain_p15), --model model.npz, --cells cells.npz, --grid a floodmap.nc of the product
Output: --out DIR: storms.csv (per storm, coefficients, added terms, kind of depth), pooled.csv (the nine left-out storms together, Francine, 2024), summary.txt
Usage : python marsh_more_inputs_storms.py --dataset DIR --model FILE --cells FILE --grid FILE --out DIR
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
KINDS = {"own": "fitted level of the gauge itself on its surveyed marsh surface", "map": "map: level of the 4 nearest marsh gauges minus the ground of the grid"}
ADDED = {"as in use": (0, 0, 0), "+ longer wind memory at the site": (1, 0, 0), "+ wind field over the coast": (0, 1, 0), "+ rainfall at the site": (0, 0, 1),
         "+ longer wind memory + wind field": (1, 1, 0), "+ longer wind memory + wind field + rainfall": (1, 1, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("dataset", "model", "cells", "grid", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--until", default="2024-12-31"); ap.add_argument("--noise", type=float, default=0.08); ap.add_argument("--d0", type=float, default=30.0); ap.add_argument("--radius", type=int, default=3); ap.add_argument("--npc", type=int, default=8)
    ap.add_argument("--penalty", type=float, default=0.05, help="assumed error of the added terms (they are scaled to unit spread), as for the wind terms of the model in use")
    ap.add_argument("--wet", type=float, default=0.05); ap.add_argument("--core", type=float, default=1.2, help="observed largest depth that counts as the core of the surge (m)"); ap.add_argument("--min-hours", type=float, default=0.6); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "summary.txt").exists(), f"{out} has results already"; t00 = time.time(); ds = Path(a.dataset)
    m = np.load(a.model); keys = list(zip(m["input_source"], m["input_station"])); P = len(keys); site = list(m["site"]); S = len(site); mu, cov, lam = m["input_mean"], m["input_cov"], float(m["fill_lam"]); NN = m["hinge_nearest"]; K = NN.shape[1]
    ok = m["fitted"]; surf = m["marsh_surface"]; lat, lon = m["lat"], m["lon"]; vname = {"observed": str(m["variant_observed_inputs"]), "forecast": str(m["variant_forecast_inputs"])}
    st = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); row = {(s, i): k for k, (s, i) in enumerate(zip(st.source, st.station_id))}
    tr = [str(x) for x in m["train"]]; i0, i1, i2 = (int(tm.get_indexer([pd.Timestamp(x)])[0]) for x in (tr[0], tr[1], a.until)); tt = tm[i0:i2]; T = len(tt); train = np.arange(T) < (i1 - i0)
    rin = [row[k] for k in keys]; rs = [row[("CRMS", i)] for i in site]
    X = np.asarray(vals[rin, i0:i2], np.float64).T; Y = np.asarray(vals[rs, i0:i2], np.float64).T; Xf = fill(X, mu, cov, lam)
    HG = np.concatenate([np.maximum(Xf - m["hinge_q95"][None, :], 0), np.maximum(Xf - m["hinge_q99"][None, :], 0)], 1) / m["hinge_scale"][None, :]
    WU = np.load(ds / "wind_u.npy", mmap_mode="r"); WV = np.load(ds / "wind_v.npy", mmap_mode="r")

    def stress(rows):
        u = np.asarray(WU[rows, i0:i2], np.float64).T; v = np.asarray(WV[rows, i0:i2], np.float64).T; sp = np.hypot(u, v); return np.nan_to_num(u * sp), np.nan_to_num(v * sp), np.isfinite(u).mean(0)

    unit = lambda A: A / A[train].std(0)[None]
    tx, ty, _ = stress(rs); W = np.stack([trail(tx, 3), trail(ty, 3), trail(tx, 12), trail(ty, 12)], 2) / m["wind_scale"][None]          # as in the model in use
    M4 = unit(np.stack([trail(tx, 24), trail(ty, 24), trail(tx, 48), trail(ty, 48)], 2))                                                # longer memory, [T, S, 4]
    gx, gy, gc = stress(rin); gw = gc >= 0.99; Z = np.concatenate([gx[:, gw], gy[:, gw]], 1); Z12 = trail(Z, 12); zm = Z12[train].mean(0); C = np.cov((Z12[train] - zm[None, :]).T)
    ev_, vec = np.linalg.eigh(C); order = np.argsort(ev_)[::-1][:a.npc]; vec = vec[:, order]; share = ev_[order].sum() / ev_.sum()
    WF = unit(np.concatenate([(trail(Z, w) - zm[None, :]) @ vec for w in (3, 12, 24)], 1)); del Z, Z12                                  # wind field, [T, 3 npc]
    rn = np.nan_to_num(np.asarray(np.load(ds / "rain_p15.npy", mmap_mode="r")[rs, i0:i2], np.float64).T); RN = unit(np.stack([trail(rn, 24) * 24, trail(rn, 72) * 72], 2))   # [T, S, 2]
    ilat = np.array([st.lat[r] for r in rin]); ilon = np.array([st.lon[r] for r in rin]); dist = np.hypot((lon[:, None] - ilon[None, :]) * np.cos(np.deg2rad(29.7)) * 111.2, (lat[:, None] - ilat[None, :]) * 111.2)
    lines = [f"{P} inputs, {S} gauges ({int(ok.sum())} fitted), {T} hours", f"wind field: {int(gw.sum())} of {P} real-time gauges have wind; the first {a.npc} principal components hold {100 * share:.0f}% of the variance of the 12 h mean wind stress"]
    print(lines[-1], f"prepared in {time.time() - t00:.0f} s", flush=True)

    win = {k: (np.asarray((tt >= pd.Timestamp(v[0]) - PAD) & (tt < pd.Timestamp(v[1]) + PAD)), np.where((tt >= v[0]) & (tt < v[1]))[0]) for k, v in VAL.items()}
    win["Ida 2021"] = (np.asarray((tt >= IDA_OUT[0]) & (tt < IDA_OUT[1])), np.where((tt >= IDA_STORM[0]) & (tt <= IDA_STORM[1]))[0])
    FR = "Francine 2024 (after the training years, nothing left out)"; evF = np.where((tt >= FR_STORM[0]) & (tt < FR_STORM[1]))[0]
    ORD = "2024 outside Francine (after the training years)"; evO = np.where(np.asarray((tt >= tr[1]) & ~((tt >= pd.Timestamp(FR_STORM[0]) - PAD) & (tt < pd.Timestamp(FR_STORM[1]) + PAD))))[0]
    G = np.arange(P); HC = P + np.arange(2 * K); WC = P + 2 * K + np.arange(4); B0 = P + 2 * K + 4; XC = (B0 + np.arange(4), B0 + 4 + np.arange(3 * a.npc), B0 + 4 + 3 * a.npc + np.arange(2))
    ev_of = {**{k: w[1] for k, w in win.items()}, FR: evF, ORD: evO}; LV = {(k, v, x): np.full((len(e), S), np.nan, np.float32) for k, e in ev_of.items() for v in SETS for x in ADDED}; worst = 0.0
    for s in np.where(ok)[0]:
        nn = NN[s]; nh = np.concatenate([nn, P + nn]); F = np.concatenate([Xf, HG[:, nh], W[:, s], M4[:, s], WF, RN[:, s]], 1); y = Y[:, s]; mk = train & np.isfinite(y)
        tot = sums(F[mk], y[mk]); ws = {k: sums(F[mk & w[0]], y[mk & w[0]]) for k, w in win.items()}
        for v in SETS:
            near, hinge, wind = VARIANTS[vname[v]]
            for x, flags in ADDED.items():
                ex = [XC[j] for j in range(3) if flags[j]]; cols = np.concatenate([G] + ([HC] if hinge else []) + ([WC] if wind else []) + ex)
                sig2 = np.concatenate([a.noise ** 2 * (1 + (dist[s] / a.d0) ** 2 if near else np.ones(P))] + ([np.full(2 * K, 0.05 ** 2)] if hinge else []) + ([np.full(4, 0.05 ** 2)] if wind else []) + [np.full(len(e_), a.penalty ** 2) for e_ in ex])
                b, c0 = solve(tot, cols, sig2)
                if x == "as in use":                                       # the model in use, reproduced
                    worst = max(worst, float(np.abs(b - m[f"coef_{v}_inputs"][s][cols]).max()), abs(float(c0 - m[f"const_{v}_inputs"][s])))
                LV[(FR, v, x)][:, s] = c0 + F[evF][:, cols] @ b; LV[(ORD, v, x)][:, s] = c0 + F[evO][:, cols] @ b
                for k, (wm, ev) in win.items():
                    b, c0 = solve(tuple(p_ - q_ for p_, q_ in zip(tot, ws[k])), cols, sig2); LV[(k, v, x)][:, s] = c0 + F[ev][:, cols] @ b
    assert worst < 1e-6, f"the fit with nothing left out and nothing added differs from the model in use by {worst}"
    lines += [f"fit with nothing left out and nothing added against the coefficients of the model in use: largest difference {worst:.1e}", f"fits done, {time.time() - t00:.0f} s"]; print(lines[-1], flush=True)

    cz = np.load(a.cells); pos = {s_: k for k, s_ in enumerate(site)}; col = np.array([pos[s_] for s_ in cz["site"]]); cj, ci, nb, wt, gr = cz["jj"], cz["ii"], col[cz["neighbour"]], cz["weight"].astype(np.float64), cz["ground"].astype(np.float64)
    nc = netCDF4.Dataset(a.grid); glat, glon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); nc.close(); idx = np.full((len(glat), len(glon)), -1, np.int64); idx[cj, ci] = np.arange(len(cj))
    R = a.radius; oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); kk = np.hypot(oj, oi) <= R + 0.5; oj, oi = oj[kk], oi[kk]; cells = []
    for y_, x_ in zip(lat, lon):
        c = idx[np.clip(int(np.abs(glat - y_).argmin()) + oj, 0, len(glat) - 1), np.clip(int(np.abs(glon - x_).argmin()) + oi, 0, len(glon) - 1)]; cells.append(c[c >= 0])

    def at_gauges(L):
        o = np.full(L.shape, np.nan)
        for s, c in enumerate(cells):
            if len(c):
                d = np.maximum((L[:, nb[c]] * wt[c][None]).sum(2) - gr[c][None, :], 0); o[:, s] = np.median(d, 1) if np.isfinite(d).all() else np.nanmedian(np.where(np.isfinite(d).all(0)[None, :], d, np.nan), 1)
        return o

    rows, pk = [], []; use_of = {}
    for (k, v, x), L in LV.items():
        L = L.astype(np.float64); ev = ev_of[k]
        if k == ORD:                                                      # ordinary time: the level itself, every fitted gauge
            e = L - Y[ev]; f = np.isfinite(e) & ok[None, :]; per = np.sqrt(np.nanmean(np.where(f, e, np.nan) ** 2, 0)); rows.append({"storm": k, "coefficients": SETS[v], "added": x, "depth_from": "water level at the gauge", "hours": len(ev), "marsh_gauges": int(np.isfinite(per).sum()),
                                                                                                                                 "hourly_rmse_m": float(np.sqrt((e[f] ** 2).mean())), "hourly_rmse_median_of_gauges_m": float(np.nanmedian(per)), "hourly_mean_error_m": float(e[f].mean())}); continue
        obs = np.maximum(Y[ev] - surf[None, :], 0)
        with np.errstate(all="ignore"):
            D = {"own": np.maximum(L - surf[None, :], 0), "map": at_gauges(L)}
        if k not in use_of:                                               # the same gauges for every set of terms
            use_of[k] = ok & (np.isfinite(obs).mean(0) >= a.min_hours) & np.isfinite(D["map"]).all(0) & np.isfinite(D["own"]).all(0)
        use = use_of[k]; o = obs[:, use]; f = np.isfinite(o); om = np.nanmax(o, 0); hi = om > a.core
        for kind, name in KINDS.items():
            d = D[kind][:, use]; e = (d - o)[f]; p = np.nanmax(np.where(f, d, np.nan), 0); pe = p - om
            rows.append({"storm": k, "coefficients": SETS[v], "added": x, "depth_from": name, "hours": len(ev), "marsh_gauges": int(use.sum()), "hourly_rmse_m": float(np.sqrt((e ** 2).mean())), "hourly_mean_error_m": float(e.mean()),
                         "largest_depth_rmse_m": float(np.sqrt((pe ** 2).mean())), "largest_depth_mean_error_m": float(pe.mean()), "largest_depth_correlation": float(np.corrcoef(p, om)[0, 1]),
                         "core_gauges": int(hi.sum()), "core_mean_error_m": float(pe[hi].mean()) if hi.any() else np.nan, "core_rmse_m": float(np.sqrt((pe[hi] ** 2).mean())) if hi.any() else np.nan})
            pk.append(pd.DataFrame({"storm": k, "coefficients": SETS[v], "added": x, "depth_from": name, "pe": pe, "core": hi, "sse": np.nansum(np.where(f, (d - o) ** 2, 0), 0), "n": f.sum(0)}))
    t = pd.DataFrame(rows); t.to_csv(out / "storms.csv", index=False); q = pd.concat(pk); q["group"] = np.where(q.storm == FR, "Francine 2024, after the training years", "nine storms left out in turn")
    po = q.groupby(["coefficients", "depth_from", "group", "added"], sort=False).apply(lambda g: pd.Series({"gauge_storms": len(g), "hourly_rmse_m": np.sqrt(g.sse.sum() / g.n.sum()), "largest_depth_rmse_m": np.sqrt((g.pe ** 2).mean()), "largest_depth_mean_error_m": g.pe.mean(),
                                                                                                              "core_gauge_storms": int(g.core.sum()), "core_mean_error_m": g.pe[g.core].mean(), "core_rmse_m": np.sqrt((g.pe[g.core] ** 2).mean()),
                                                                                                              "others_rmse_m": np.sqrt((g.pe[~g.core] ** 2).mean()), "others_mean_error_m": g.pe[~g.core].mean()}), include_groups=False).reset_index()
    po.to_csv(out / "pooled.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_colwidth", 60)
    for v in SETS.values():
        for name in KINDS.values():
            for grp in po.group.unique():
                lines += ["", f"{v} | {name} | {grp}", po[(po.coefficients == v) & (po.depth_from == name) & (po.group == grp)].drop(columns=["coefficients", "depth_from", "group"]).round(3).to_string(index=False)]
        lines += ["", f"{v} | {ORD}: water level at the gauge", t[(t.coefficients == v) & (t.storm == ORD)][["added", "marsh_gauges", "hours", "hourly_rmse_m", "hourly_rmse_median_of_gauges_m", "hourly_mean_error_m"]].round(4).to_string(index=False)]
    (out / "summary.txt").write_text(chr(10).join(lines), encoding="utf-8"); print(chr(10).join(lines)); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
