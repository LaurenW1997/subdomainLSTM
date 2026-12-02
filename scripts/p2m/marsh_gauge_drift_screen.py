"""Marsh gauges: screen the records for periods in which a gauge moves away from all its neighbours (read only).

A marsh gauge whose record drifts (CRMS0376-H01 from 10 Aug 2024: 0.03 m a day above every gauge within 12 km, back to normal
after a gap) gives a wrong "observed" level to the checks. For every marsh gauge of the marsh model:
  neighbours   up to 8 nearest gauges of the dataset within --radius km (marsh gauges and real-time gauges)
  difference   daily mean of the gauge minus daily mean of a neighbour, minus its running median over a year (361 days), so
               what stays is what the gauge does on its own for days to months; the median over the neighbours is taken (3 or
               more), so one neighbour that is off does not count
  period       days on end with the difference beyond --limit m, --days or more
  step         a lasting shift: median of the 90 days after minus the 90 days before, beyond --step m (median over neighbours)
For a period: how it runs (slope and how straight it is), the jump back at its end, and whether the hourly rise and fall still
follows the nearest neighbour (it does when the sensor is off by an amount; it does not when the marsh is cut off and ponded).
Kinds: "ramp, then back at once" (drift of a sensor), "shifted for a time" (in and out at once), "other" (may be real water).
Input : --dataset DIR (stations.csv, time.npy, values.npy), --marsh-model model.npz (site, lat, lon)
Output: CSV on standard output (periods and steps), summary on standard error
Usage : python marsh_gauge_drift_screen.py --dataset DIR --marsh-model FILE > marsh_gauge_drift_periods.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True); ap.add_argument("--marsh-model", required=True); ap.add_argument("--start", default="2016-01-01"); ap.add_argument("--radius", type=float, default=20.0)
    ap.add_argument("--limit", type=float, default=0.15); ap.add_argument("--days", type=int, default=5); ap.add_argument("--step", type=float, default=0.10); a = ap.parse_args()
    ds = Path(a.dataset); sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r")
    m = np.load(a.marsh_model); site = [str(s) for s in m["site"]]; fitted = m["fitted"]
    t0 = int(np.searchsorted(tm, pd.Timestamp(a.start))); nd = (len(tm) - t0) // 24; days = pd.DatetimeIndex(tm[t0:t0 + nd * 24:24]); box = sd[(sd.lat > 28.5) & (sd.lat < 31.0) & (sd.lon > -94.5) & (sd.lon < -88.0)].reset_index(drop=True)
    H = np.stack([np.asarray(vals[int(r), t0:t0 + nd * 24], np.float32) for r in box.row]); n = np.isfinite(H).reshape(len(box), nd, 24).sum(2)
    with np.errstate(all="ignore"):
        D = np.where(n >= 12, np.nanmean(H.reshape(len(box), nd, 24), 2), np.nan)                 # daily means, 12 hours or more
    pos = {(s, i): k for k, (s, i) in enumerate(zip(box.source, box.station_id))}; KY = 111.2; KX = 111.2 * np.cos(np.deg2rad(29.6)); rows = []; quiet = []; skipped = []
    for g, s in enumerate(site):
        if ("CRMS", s) not in pos:
            skipped.append(s); continue
        k = pos[("CRMS", s)]; km = np.hypot((box.lat - box.lat[k]) * KY, (box.lon - box.lon[k]) * KX).to_numpy(); o = [j for j in np.argsort(km) if j != k and km[j] <= a.radius and (np.isfinite(D[k]) & np.isfinite(D[j])).sum() >= 365][:8]
        if len(o) < 3:
            skipped.append(s); continue
        d = pd.DataFrame(D[k][:, None] - D[o].T, index=days); base = d.rolling(361, center=True, min_periods=60).median(); an = (d - base).to_numpy(); cnt = np.isfinite(an).sum(1)
        with np.errstate(all="ignore"):
            A = np.where(cnt >= 3, np.nanmedian(an, 1), np.nan); st = (d.rolling(90, min_periods=45).median().shift(-90) - d.rolling(90, min_periods=45).median()).to_numpy(); S = np.where(np.isfinite(st).sum(1) >= 3, np.nanmedian(st, 1), np.nan)
        quiet.append(np.nanquantile(np.abs(A), 0.9) if np.isfinite(A).any() else np.nan)
        # periods beyond the limit (a missing day inside a period does not end it, three or more do)
        out = np.abs(np.nan_to_num(A)) >= a.limit; i = 0
        while i < nd:
            if not out[i]:
                i += 1; continue
            j = i; last = i
            while j + 1 < nd and (out[j + 1] and np.sign(A[j + 1]) == np.sign(A[i]) or (not np.isfinite(A[j + 1]) and j + 1 - last <= 3)):
                j += 1; last = j if out[j] else last
            j = last
            if j - i + 1 >= a.days:
                x = np.arange(i, j + 1); y = A[i:j + 1]; f = np.isfinite(y); sl, ic = np.polyfit(x[f], y[f], 1) if f.sum() >= 3 else (np.nan, np.nan); r2 = 1 - ((y[f] - (sl * x[f] + ic)) ** 2).sum() / max(((y[f] - y[f].mean()) ** 2).sum(), 1e-9) if f.sum() >= 3 else np.nan
                after = A[j + 1:j + 15]; after = after[np.isfinite(after)]; before = A[max(i - 14, 0):i]; before = before[np.isfinite(before)]; end = y[f][-3:].mean(); beg = y[f][:3].mean(); peak = y[f][np.argmax(np.abs(y[f]))]
                back = end - after[:3].mean() if len(after) >= 3 else np.nan; into = beg - before[-3:].mean() if len(before) >= 3 else np.nan; gap_after = int((~np.isfinite(D[k][j + 1:j + 8])).sum())
                hk, hn = H[k, i * 24:(j + 1) * 24], H[o[0], i * 24:(j + 1) * 24]; dk, dn = np.diff(hk), np.diff(hn); ff = np.isfinite(dk) & np.isfinite(dn); cin = float(np.corrcoef(dk[ff], dn[ff])[0, 1]) if ff.sum() >= 48 else np.nan
                da, db = np.diff(H[k]), np.diff(H[o[0]]); fa = np.isfinite(da) & np.isfinite(db); call = float(np.corrcoef(da[fa], db[fa])[0, 1]) if fa.sum() >= 1000 else np.nan
                ramp = np.isfinite(r2) and r2 >= 0.7 and abs(sl) * (j - i) >= 0.5 * abs(peak) and np.sign(sl) == np.sign(peak); backs = np.isfinite(back) and abs(back) >= 0.6 * abs(end) and np.sign(back) == np.sign(end); ins = np.isfinite(into) and abs(into) >= 0.6 * abs(beg)
                kind = "ramp, then back at once" if ramp and (backs or gap_after >= 3) else ("shifted for a time" if ins and backs else "other")
                rows.append({"what": "period", "site": s, "in_the_fit_of_the_marsh_model": bool(fitted[g]), "start": days[i].date(), "end": days[j].date(), "days": j - i + 1, "largest_m": round(float(peak), 2), "mean_m": round(float(np.nanmean(y)), 2), "m_per_day": round(float(sl), 4) if np.isfinite(sl) else "",
                             "straightness_r2": round(float(r2), 2) if np.isfinite(r2) else "", "jump_in_m": round(float(into), 2) if np.isfinite(into) else "", "jump_back_m": round(float(back), 2) if np.isfinite(back) else "", "days_missing_in_the_week_after": gap_after,
                             "hourly_change_follows_neighbour_r": round(cin, 2) if np.isfinite(cin) else "", "same_all_the_record_r": round(call, 2) if np.isfinite(call) else "", "neighbours": len(o), "nearest_km": round(float(km[o[0]]), 1), "kind": kind})
            i = j + 1
        # lasting steps: the largest of every stretch beyond the limit
        big = np.abs(np.nan_to_num(S)) >= a.step; i = 0
        while i < nd:
            if not big[i]:
                i += 1; continue
            j = i
            while j + 1 < nd and big[j + 1]:
                j += 1
            p = i + int(np.argmax(np.abs(S[i:j + 1]))); rows.append({"what": "step", "site": s, "in_the_fit_of_the_marsh_model": bool(fitted[g]), "start": days[min(p + 90, nd - 1)].date(), "end": "", "days": "", "largest_m": round(float(S[p]), 2), "neighbours": len(o), "nearest_km": round(float(km[o[0]]), 1), "kind": "lasting step"}); i = j + 1
    r = pd.DataFrame(rows); r.to_csv(sys.stdout, index=False); p = r[r.what == "period"] if len(r) else r
    print(f"{len(site)} marsh gauges, {len(skipped)} not screened (fewer than 3 neighbours within {a.radius:g} km): {', '.join(skipped[:20])}", file=sys.stderr)
    print(f"days {days[0].date()} to {days[-1].date()}; ordinary size of the difference (0.9 quantile of a gauge): median gauge {np.nanmedian(quiet):.3f} m, largest {np.nanmax(quiet):.3f} m", file=sys.stderr)
    if len(p):
        print(f"periods of {a.days} days or more beyond {a.limit} m: {len(p)} at {p.site.nunique()} gauges, {int(p.days.astype(int).sum()):,} gauge-days; by kind: " + ", ".join(f"{k} {v}" for k, v in p.kind.value_counts().items()), file=sys.stderr)
        print(f"lasting steps beyond {a.step} m: {int((r.what == 'step').sum())} at {r[r.what == 'step'].site.nunique()} gauges", file=sys.stderr)


if __name__ == "__main__":
    main()
