"""Marsh gauges: how far a sensor was off inside a period marked as not reliable, from the gauges around (read only).

For the envelope of the flood map page the observed level of a marsh gauge in the nine storms is compared with the level of the
map. Where the sensor was off in such a storm (a drift, or a shift for some weeks), the observed level is corrected instead of
being thrown away, so the storm stays in the envelope of the gauge. For every period of the list:
  neighbours   up to 8 nearest gauges of the dataset within --radius km with a year or more in common (as in the screen)
  difference   hourly, the gauge minus a neighbour, minus the median of this pair in the --before days before the period (when
               the gauge has no record there: in the days after the period); the median over the neighbours is taken (3 or more)
  offset       the running median of that over --hours hours (centred): a sensor moves off slowly or in one step, and stays;
               what the water does differently at the gauge within a day or so (the surge itself) is left in the observed level
The corrected level is the observed level minus the offset. An hour of a period without an offset (fewer than 3 neighbours, or
too few hours around) has an empty offset: the observed value of that hour is not used.
Input : --dataset DIR (stations.csv, time.npy, values.npy), --unreliable CSV (site, start_utc, end_utc; days, both ends included)
Output: CSV on standard output (site, time_utc, offset_m, neighbours, spread_m = middle half of the neighbours at that hour),
        a summary on standard error
Usage : python marsh_gauge_offset_correction.py --dataset DIR --unreliable FILE > marsh_gauges_observed_offsets.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True); ap.add_argument("--unreliable", required=True); ap.add_argument("--radius", type=float, default=20.0); ap.add_argument("--before", type=int, default=20); ap.add_argument("--hours", type=int, default=49); a = ap.parse_args()
    ds = Path(a.dataset); sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r")
    box = sd[(sd.lat > 28.5) & (sd.lat < 31.0) & (sd.lon > -94.5) & (sd.lon < -88.0)].reset_index(drop=True); pos = {(s, i): k for k, (s, i) in enumerate(zip(box.source, box.station_id))}; KY = 111.2; KX = 111.2 * np.cos(np.deg2rad(29.6))
    t0 = int(np.searchsorted(tm, pd.Timestamp("2016-01-01"))); nd = (len(tm) - t0) // 24; out = []
    for r in pd.read_csv(a.unreliable).itertuples():
        k = pos[("CRMS", r.site)]; km = np.hypot((box.lat - box.lat[k]) * KY, (box.lon - box.lon[k]) * KX).to_numpy(); hk = np.asarray(vals[int(box.row[k]), t0:t0 + nd * 24:6]); o = []
        for j in np.argsort(km):
            if j != k and km[j] <= a.radius and (np.isfinite(hk) & np.isfinite(np.asarray(vals[int(box.row[j]), t0:t0 + nd * 24:6]))).sum() >= 365 * 4:
                o.append(j)
            if len(o) == 8:
                break
        p0, p1 = pd.Timestamp(r.start_utc), pd.Timestamp(r.end_utc) + pd.Timedelta(days=1); pad = pd.Timedelta(days=a.before); i0, i1 = int(np.searchsorted(tm, p0 - pad)), int(np.searchsorted(tm, p1 + pad)); t = tm[i0:i1]
        V = np.stack([np.asarray(vals[int(box.row[j]), i0:i1], np.float64) for j in [k] + o]); d = pd.DataFrame((V[0][None, :] - V[1:]).T, index=t); bef = d[t < p0]; aft = d[t >= p1]
        base = bef.median().where(bef.notna().sum() >= 120, aft.median().where(aft.notna().sum() >= 120)); dd = d - base; n = dd.notna().sum(axis=1); raw = dd.median(axis=1).where(n >= 3)
        off = raw.rolling(a.hours, center=True, min_periods=a.hours // 2 + 1).median().where(V[0] == V[0]); spread = (dd.quantile(0.75, axis=1) - dd.quantile(0.25, axis=1)).where(n >= 3); inp = (t >= p0) & (t < p1)
        for ti, v, m, sp in zip(t[inp], off[inp], n[inp], spread[inp]):
            out.append({"site": r.site, "time_utc": f"{ti:%Y-%m-%d %H:%M}", "offset_m": "" if not np.isfinite(v) else round(float(v), 3), "neighbours": int(m), "spread_m": "" if not np.isfinite(sp) else round(float(sp), 3)})
        x = off[inp]; has = np.isfinite(V[0][inp]); print(f"{r.site} {r.start_utc} to {r.end_utc}: {len(o)} neighbours within {km[o[-1]]:.0f} km, baseline from {int(base.notna().sum())} of them; hours with a record {int(has.sum())}, with an offset {int(x.notna().sum())}; offset {x.min():+.2f} to {x.max():+.2f} m, median {x.median():+.2f} m; "
              f"in the {a.before} days before the period {off[t < p0].abs().max():.2f} m at most, after it {off[t >= p1].abs().max():.2f} m at most", file=sys.stderr)
    pd.DataFrame(out).to_csv(sys.stdout, index=False)


if __name__ == "__main__":
    main()
