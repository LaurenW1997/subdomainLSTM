"""Flood map trial: more forecast times of the test years that can be checked against the marsh gauges, picked by a rule.

The depth of a map can only be scored where the marsh gauges have observations (they are not real-time). To add replayed
forecast times without choosing them by eye: for every hour of --years the mean observed depth on the marsh (observed level
minus the surveyed marsh surface, not below zero) over the gauges with map cells, where at least --min-gauges of them report.
Per day the hour of the highest mean depth. Then, leaving out the days within --apart days of the times already replayed and
of each other:
  the --n-high days with the highest water;
  --n-mid days nearest the 85th percentile of the daily values, one per half-year;
  --n-low days nearest the median, one per half-year.
The forecast time of a replay is 6 h before the picked hour, so the 6 h map is valid at it.
Input : --dataset DIR, --model model.npz (sites, marsh surface), --gauges gauges.csv of marsh_ground_at_gauges.py (the gauges with map cells),
        --replay NPZ of forecast_inputs.py (the hours a forecast exists for), --used the forecast times already replayed
Output: --out CSV (forecast time, valid time, group, mean observed depth, gauges, share with water)
Usage : python floodmap_replay_times.py --dataset DIR --model FILE --gauges FILE --replay FILE --used "2024-06-20 12:00" ... --out FILE
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("dataset", "model", "gauges", "replay", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--used", nargs="*", default=[]); ap.add_argument("--years", nargs=2, default=["2024-01-01", "2026-01-01"]); ap.add_argument("--min-gauges", type=int, default=150); ap.add_argument("--apart", type=int, default=5)
    ap.add_argument("--n-high", type=int, default=5); ap.add_argument("--n-mid", type=int, default=4); ap.add_argument("--n-low", type=int, default=4); ap.add_argument("--wet", type=float, default=0.05); a = ap.parse_args(); assert not Path(a.out).exists(), f"{a.out} exists"
    ds = Path(a.dataset); m = np.load(a.model); g = set(pd.read_csv(a.gauges).site); st = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s, i) in enumerate(zip(st.source, st.station_id)) if s == "CRMS"}
    keep = np.array([str(s) in g for s in m["site"]]); rs = np.array([row[str(s)] for s in m["site"][keep]]); surf = m["marsh_surface"][keep]; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); i0, i1 = tm.get_indexer([pd.Timestamp(x) for x in a.years])
    d = np.maximum(np.asarray(np.load(ds / "values.npy", mmap_mode="r")[rs, i0:i1], np.float64) - surf[:, None], 0); n = np.isfinite(d).sum(0)
    with np.errstate(all="ignore"):
        h = pd.DataFrame({"valid": tm[i0:i1], "mean_observed_depth_m": np.nanmean(d, 0), "gauges": n, "share_with_water": np.nanmean(np.where(np.isfinite(d), d > a.wet, np.nan), 0)})
    z = np.load(a.replay); fv = pd.DatetimeIndex(z["valid"]); h = h[(h.gauges >= a.min_gauges) & (h.valid - pd.Timedelta(hours=6)).isin(fv) & h.valid.isin(fv)]
    day = h.loc[h.groupby(h.valid.dt.floor("D")).mean_observed_depth_m.idxmax()].reset_index(drop=True); taken = [pd.Timestamp(x) for x in a.used]; picks = []
    free = lambda t: all(abs((t - u).total_seconds()) > a.apart * 86400 for u in taken)

    def take(cands, group, k):
        got = 0
        for _, r in cands.iterrows():
            if got < k and free(r.valid):
                picks.append({"forecast_time_utc": r.valid - pd.Timedelta(hours=6), "valid_utc": r.valid, "group": group, "mean_observed_depth_m": r.mean_observed_depth_m, "gauges": int(r.gauges), "share_with_water": r.share_with_water}); taken.append(r.valid); got += 1

    take(day.sort_values("mean_observed_depth_m", ascending=False), "highest water", a.n_high)
    half = day.valid.dt.year.astype(str) + np.where(day.valid.dt.month <= 6, " first half", " second half")
    for q, group, k in ((0.85, "high water (85th percentile of the days)", a.n_mid), (0.5, "ordinary (median of the days)", a.n_low)):
        v = day.mean_observed_depth_m.quantile(q)
        for hname in sorted(half.unique())[:k]:
            c = day[half == hname]; take(c.assign(off=(c.mean_observed_depth_m - v).abs()).sort_values("off"), group, 1)
    t = pd.DataFrame(picks).sort_values("forecast_time_utc"); t.to_csv(a.out, index=False); pd.set_option("display.width", 200)
    print(f"{len(day)} days with at least {a.min_gauges} gauges and a forecast; mean observed depth of the daily highest hour: median {day.mean_observed_depth_m.median():.2f} m, 85th percentile {day.mean_observed_depth_m.quantile(0.85):.2f} m, highest {day.mean_observed_depth_m.max():.2f} m; days from {day.valid.min():%Y-%m-%d} to {day.valid.max():%Y-%m-%d}")
    print(t.round(2).to_string(index=False)); print("->", a.out)


if __name__ == "__main__":
    main()
