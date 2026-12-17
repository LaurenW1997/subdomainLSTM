"""Flood map: the inputs of the mapping model for a storm of the real-time period, from the readings and the hourly forecasts.

For a storm after the years of the data set (Tropical Storm Bertha, July 2026) the inputs cannot be made by forecast_inputs.py
and forecast_map_check.py, which read the data set. This program writes the same file (inputs.npz) from what the forecast
program of the real-time tests leaves: the readings of the whole period (fetch_levels_span.py) and, if given, the folder with
the forecasts from every hour (forecast.py --levels-all). Per valid hour v of the run and control point:
    lead0       the observed level at v (hourly value as the forecast program makes it: single outliers removed, mean of the hour)
    lead1..6    the forecast issued at v - lead for v
    run         the level of the numerical model itself at the control points (sums_<run>.npz): the mapping model alone
moved to the level of the numerical model: + the shift to NAVD88 of the station table, + the datum difference of each station,
- the reference level of the sums. The datum difference (numerical model minus observed) is that of THIS run: the median over
the first --calm-hours hours of the run's own window (the days before the storm inside landfall plus and minus five days; the
spin-up is not used). It differs from run to run (river inflow, boundary), so the one of the Ida hindcast (stations.csv of
observed_inputs.py, --offsets) is not carried over; it is used only for a control point with fewer than 24 observed hours in
those hours, and with --offsets-of-ida for comparison. A control point without a value at an hour is filled with its expectation given the others (covariance of the
runs --stat-runs, assumed error --noise); control points that are not used take the mean. Nothing is fitted.
Input : --levels PKL, [--forecasts DIR with <forecast time>/forecast.csv] (or --fc NPZ of forecast_inputs.py, a storm of the data set), --sums DIR (xref.npy, controls_used.csv, sums_<run>.npz),
        --offsets CSV, --table CSV, --run NAME with --run-start (first hour of the run, UTC), --common DIR of scripts/data (common.py)
Output: --out NPZ (new): times [T], lead0 [, lead1 .. lead6], run [T, control points]; beside it <out>.csv: per control point the hours
        observed, the hours filled, and the RMSE of the observed level and of the forecast of every lead against the numerical model
Usage : python storm_inputs_for_the_mapping_model.py --levels FILE --forecasts DIR --sums DIR --offsets FILE --table FILE
            --run Bertha_landfall_10_days --run-start "2026-07-17 19:00" --common DIR --out inputs_bertha.npz
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

IDA11 = ["Exp2_no_wind", "Exp3_no_precipitation", "Exp4_river_only", "Exp5_Ida_base", "Exp6_absolute_base", "Exp7_wind_base", "Exp8_precipitation_base",
         "drought_river_storm", "drought_river_no_storm", "flood_river_storm", "flood_river_no_storm"]


def conditional(C, xm, lam, X, use, ct, mt) -> np.ndarray:
    """As in observed_inputs.py: expectation of targets (covariance ct [P, K], mean mt [K]) given the finite columns of X among `use`."""
    T = X.shape[0]; out = np.full((T, ct.shape[1]), np.nan); fin = np.isfinite(X) & use[None, :]
    pat, inv = np.unique(fin, axis=0, return_inverse=True); inv = np.asarray(inv).ravel()
    for k, A in enumerate(pat):
        if A.sum() < 5:
            continue
        w = np.linalg.solve(C[np.ix_(A, A)] + lam * np.eye(int(A.sum())), ct[A])
        rows = np.where(inv == k)[0]; out[rows] = mt[None, :] + (X[np.ix_(rows, np.where(A)[0])] - xm[A][None, :]) @ w
    return out


def naive(i) -> pd.DatetimeIndex:
    i = pd.DatetimeIndex(i)
    return i.tz_convert("UTC").tz_localize(None) if i.tz is not None else i


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--levels"); ap.add_argument("--forecasts"); ap.add_argument("--fc", help="instead of --levels / --forecasts: NPZ of forecast_inputs.py (a storm inside the years of the data set)"); ap.add_argument("--sums", required=True); ap.add_argument("--offsets", required=True); ap.add_argument("--table", required=True)
    ap.add_argument("--run", required=True); ap.add_argument("--run-start", required=True); ap.add_argument("--stat-runs", nargs="+", default=IDA11); ap.add_argument("--noise", type=float, default=0.12)
    ap.add_argument("--calm-hours", type=int, default=72); ap.add_argument("--offsets-of-ida", action="store_true", help="use the datum difference of the Ida hindcast instead of the one of this run (for comparison only)")
    ap.add_argument("--common", required=True, help="folder of common.py of the forecast program (scripts/data)"); ap.add_argument("--out", required=True)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; sys.path.insert(0, a.common)
    from common import despike_readings, to_hourly  # noqa: E402

    sd = Path(a.sums); c = pd.read_csv(sd / "controls_used.csv", dtype={"station_id": str}); P = len(c); used = c.used.to_numpy(bool); xref = np.load(sd / "xref.npy"); keys = [(r.source, r.station_id) for r in c.itertuples()]
    of = pd.read_csv(a.offsets, dtype={"station_id": str}); off_of = {(r.source, r.station_id): float(r.offset_m) for r in of.itertuples()}; off = np.array([off_of.get(k, np.nan) for k in keys]); assert np.isfinite(off[used]).all()
    tab = pd.read_csv(a.table, dtype=str, keep_default_na=False); tab = tab[tab.domain == "Louisiana100m_full"]; add_of = {(r.source, r.station_id): float(r.to_navd88_add_m) for r in tab.itertuples() if r.to_navd88_add_m != ""}
    add = np.array([add_of.get(k, 0.0) for k in keys]); n = 0; Sx = np.zeros(P); Sxx = np.zeros((P, P))
    for r in a.stat_runs:
        s = np.load(sd / f"sums_{r}.npz"); n += int(s["n"]); Sx += s["Sx"]; Sxx += s["Sxx"]
    xm = Sx / n; C = Sxx - n * np.outer(xm, xm); lam = n * a.noise ** 2
    Xrun = np.load(sd / f"sums_{a.run}.npz")["X"].astype(np.float64); T = len(Xrun); valid = pd.date_range(a.run_start, periods=T, freq="h"); pos = {t: k for k, t in enumerate(valid)}

    L = {0: np.full((T, P), np.nan)}; assert bool(a.levels) != bool(a.fc), "give --levels or --fc"
    if a.fc:
        z = np.load(a.fc); vt = pd.DatetimeIndex(z["valid"]); F, O = z["forecast"].astype(np.float64), z["observed"].astype(np.float64); n0 = F.shape[0]; kc = {(s_, i_): k for k, (s_, i_) in enumerate(zip(z["source"], z["station_id"]))}
        L.update({h: np.full((T, P), np.nan) for h in range(1, 7)})
        for p, k in enumerate(keys):
            if k in kc:
                L[0][:, p] = pd.Series(O[:, kc[k]], vt).reindex(valid).to_numpy(float)
                for h in range(1, 7):
                    L[h][:, p] = pd.Series(F[:, h - 1, kc[k]], vt[h:h + n0]).reindex(valid).to_numpy(float)
    else:
        lev = pd.read_pickle(a.levels)
        for p, k in enumerate(keys):
            if k in lev and len(lev[k]):
                s = lev[k].copy(); s.index = naive(s.index); h = to_hourly(despike_readings(s.sort_index())[0]); h.index = naive(h.index); L[0][:, p] = h.reindex(valid).to_numpy(float)
    off_ida = off.copy(); d = (Xrun + xref[None, :] - (L[0] + add[None, :]))[:a.calm_hours]; own = np.where(np.isfinite(d).sum(0) >= 24, np.nanmedian(np.where(np.isfinite(d).any(0)[None, :], d, 0.0), 0), np.nan)
    if not a.offsets_of_ida:
        off = np.where(np.isfinite(own), own, off_ida)
    print(f"datum difference (numerical model minus observed), first {a.calm_hours} h of the run, {valid[0]} .. {valid[a.calm_hours - 1]}: of this run at {int(np.isfinite(own[used]).sum())} of {int(used.sum())} control points in use; "
          f"this run minus the Ida hindcast: mean {np.nanmean((own - off_ida)[used]):+.3f}, median {np.nanmedian((own - off_ida)[used]):+.3f}, largest {np.nanmax(np.abs((own - off_ida)[used])):.3f} m; used here: {'the Ida hindcast' if a.offsets_of_ida else 'this run'}")
    if a.forecasts:
        for h in range(1, 7):
            L[h] = np.full((T, P), np.nan)
        col = {k: p for p, k in enumerate(keys)}; nf = 0
        for d in sorted(Path(a.forecasts).iterdir()):
            f = d / "forecast.csv"
            if not f.exists():
                continue
            x = pd.read_csv(f, dtype={"station_id": str}); x = x[x.status == "ok"]; t0 = pd.Timestamp(naive([pd.Timestamp(x.cycle_utc.iloc[0])])[0]); nf += 1
            for r in x.itertuples():
                p = col.get((r.source, r.station_id))
                if p is None:
                    continue
                for h in range(1, 7):
                    k = pos.get(t0 + pd.Timedelta(hours=h))
                    if k is not None:
                        L[h][k, p] = getattr(r, f"fcst_{h}h_m")
        print(f"{nf} forecast times read from {a.forecasts}")
    save = {"times": np.array(valid.strftime("%Y-%m-%d %H:%M"), dtype=str), "run": Xrun}; rows = [{"source": k[0], "station_id": k[1], "name": nm, "used": bool(u), "datum_difference_of_this_run_m": o1, "datum_difference_of_the_ida_hindcast_m": o2, "datum_difference_used_m": o3} for k, nm, u, o1, o2, o3 in zip(keys, c.name, used, own, off_ida, off)]
    for h, v in L.items():
        x = v + add[None, :] + off[None, :] - xref[None, :]; x[:, ~used] = np.nan; xf = x.copy(); xf[:, ~used] = xm[None, ~used]; miss = ~np.isfinite(xf)
        for s in np.where(miss.any(0))[0]:
            use = used.copy(); use[s] = False; xf[miss[:, s], s] = conditional(C, xm, lam, x[miss[:, s]], use, C[:, [s]], xm[[s]])[:, 0]
        bad = ~np.isfinite(xf).all(1)
        if bad.any():                                                      # hours no forecast reaches (the first hours of the run): left out of every series
            print(f"lead {h}: {int(bad.sum())} hours without inputs, {valid[bad][0]} .. {valid[bad][-1]}")
        save[f"lead{h}"] = xf
        e = x - Xrun
        for p in range(P):
            rows[p][f"hours_lead{h}"] = int(np.isfinite(x[:, p]).sum()); rows[p][f"rmse_against_the_run_lead{h}_m"] = float(np.sqrt(np.nanmean(e[:, p] ** 2))) if np.isfinite(e[:, p]).any() else np.nan
            rows[p][f"mean_difference_lead{h}_m"] = float(np.nanmean(e[:, p])) if np.isfinite(e[:, p]).any() else np.nan
        q = np.array([rows[p][f"rmse_against_the_run_lead{h}_m"] for p in np.where(used)[0]]); m = np.array([rows[p][f"mean_difference_lead{h}_m"] for p in np.where(used)[0]])
        print(f"lead {h}: values missing and filled {int(miss[:, used].sum())} of {T * int(used.sum())}; against the level of the run at the {int(used.sum())} control points in use: RMSE mean {np.nanmean(q):.3f}, median {np.nanmedian(q):.3f} m; "
              f"mean difference, mean over the control points {np.nanmean(m):+.3f}, median {np.nanmedian(m):+.3f} m")
    ok = np.logical_and.reduce([np.isfinite(save[k]).all(1) for k in save if k.startswith("lead")]); save = {k: v[ok] for k, v in save.items()}; print(f"hours with every series: {int(ok.sum())} of {T}")
    np.savez(out, **save); pd.DataFrame(rows).to_csv(out.with_suffix(".csv"), index=False); print(f"{T} hours {valid[0]} .. {valid[-1]} -> {out}")


if __name__ == "__main__":
    main()
