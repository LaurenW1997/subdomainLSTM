"""Flood map trial: jump check of the readings, a step between the water-level forecast and the map (tried offline on
2 December 2026, in the scheduled product from the forecast of 3 December 2026 18 UTC: floodmap_auto.sh).

A gauge is marked when, in the --hours hours up to the forecast time, its hourly level rose or fell within one hour by more than
--factor times the largest rise (fall) of its own record of 2010 to 2023 (reading_jump_limits.py), and by more than --floor m.
The whole look-back of the water-level model (72 h) is searched: the forecast at a gauge is made from these hours, so a wrong
stretch inside them spoils the forecast even after the reading has come back. A marked gauge gets the status
"jump of the reading" in a copy of forecast.csv; the map program counts every status other than ok as a missing gauge and
takes its value from the other gauges. Nothing else of the forecast is changed, and forecast.csv itself is not touched.
The hourly values are made as in forecast.py: the mean over the centred hour. --despike on removes single spikes first
(despike_readings of scripts/data/common.py), as forecast.py does since the forecast of 3 December 2026 18 UTC: the check has to
see the hours the forecast was made from (levels.pkl holds the readings as they came). The default is off, for the forecasts
made before that time.
A jump across missing hours is not searched (the change over one hour needs both hours).
Input : --levels levels.pkl of forecast.py (the readings as they came), --limits CSV of reading_jump_limits.py, --forecast forecast.csv
Output: --out the copy of forecast.csv (only with --out; written under another name and renamed when complete, so a copy
        that exists is whole); standard output one line per marked gauge
Usage : python reading_jump_check.py --levels DIR/levels.pkl --limits limits.csv --forecast DIR/forecast.csv --out NEW/forecast.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--levels", required=True); ap.add_argument("--limits", required=True); ap.add_argument("--forecast", required=True); ap.add_argument("--out")
    ap.add_argument("--factor", type=float, default=2.0); ap.add_argument("--floor", type=float, default=0.5); ap.add_argument("--hours", type=int, default=72); ap.add_argument("--despike", choices=["on", "off"], default="off"); ap.add_argument("--common", default="/data/ywan245/subdomainLSTM/repo_despike_20261118/scripts/data", help="folder of common.py, for --despike on")
    a = ap.parse_args(); clean = lambda s: s
    if a.despike == "on":
        sys.path.insert(0, a.common); from common import despike_readings  # noqa: E402
        clean = lambda s: despike_readings(s)[0]
    f = pd.read_csv(a.forecast, dtype={"station_id": str}); cycle = pd.Timestamp(f.cycle_utc.iloc[0]); series = pd.read_pickle(a.levels); lim = pd.read_csv(a.limits, dtype={"station_id": str})
    index = pd.date_range(cycle - pd.Timedelta(hours=a.hours), cycle, freq="1h"); marked = {}; seen = 0
    for r in lim.itertuples():
        s = series.get((r.source, r.station_id))
        if s is None or len(s) < 2:
            continue
        s = clean(s[~s.index.duplicated(keep="first")].sort_index().dropna()); s.index = s.index + pd.Timedelta(minutes=30); h = s.resample("1h").mean().reindex(index); d = h.diff().to_numpy(); up, dn = max(a.floor, a.factor * r.largest_rise_1h_2010_2023_m), max(a.floor, a.factor * r.largest_fall_1h_2010_2023_m); seen += 1
        bad = np.where((d > up) | (d < -dn))[0]
        if len(bad):
            k = bad[np.argmax(np.abs(d[bad]))]; marked[(r.source, r.station_id)] = f"{r.name}: {d[k]:+.2f} m in the hour to {index[k]:%Y-%m-%d %H} UTC ({h.iloc[k - 1]:.2f} to {h.iloc[k]:.2f} m; limits +{up:.2f} / -{dn:.2f} m), {len(bad)} such hours, first {index[bad[0]]:%d %H} UTC, last {index[bad[-1]]:%d %H} UTC"
    print(f"{cycle:%Y-%m-%d %H} UTC: {seen} of {len(lim)} gauges with readings searched, {len(marked)} marked")
    for k, v in marked.items():
        print(f"  {k[1]} {v}")
    if a.out:
        hit = [k in marked for k in zip(f.source, f.station_id)]; f.loc[hit, "status"] = "jump of the reading"; Path(a.out).parent.mkdir(parents=True, exist_ok=True); assert not Path(a.out).exists(), f"{a.out} exists"; part = Path(str(a.out) + ".part"); f.to_csv(part, index=False); part.rename(a.out)


if __name__ == "__main__":
    main()
