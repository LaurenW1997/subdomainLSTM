"""Flood map trial: a copy of forecast.csv in which the gauges of a list count as not used, a step before the map.

The user decided on 8 December 2026 to take USGS 07376000 Tickfaw River at Holden out for good (on 2 December 2026 it read 12.7 m
instead of 5.85 m for 13 hours, and that one gauge made a third of the squared error of all 6-h forecasts of the trial). A gauge
of --gauges gets the status "not used" in the copy; the map program counts every status other than ok as a missing gauge and
takes its value from the other gauges, as for a gauge without a forecast. Nothing else of the forecast is changed and the
forecast.csv given is not touched: the water-level model still makes a forecast at the gauge.
Input : --forecast forecast.csv (of forecast.py, or the copy of reading_jump_check.py), --gauges CSV (source, station_id, and
        any other columns: name, since, why)
Output: --out the copy of forecast.csv (written under another name and renamed when complete, so a copy that exists is whole;
        never written over an existing file); standard output one line per gauge taken out
Usage : python forecast_without_gauges.py --forecast DIR/forecast.csv --gauges gauges_not_used.csv --out NEW/forecast.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--forecast", required=True); ap.add_argument("--gauges", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    f = pd.read_csv(a.forecast, dtype={"station_id": str}); g = pd.read_csv(a.gauges, dtype={"station_id": str}); out = set(zip(g.source, g.station_id)); hit = [k in out for k in zip(f.source, f.station_id)]
    for r in f[hit].itertuples():
        print(f"  {r.source} {r.station_id} {r.name}: status '{r.status}' -> 'not used'")
    print(f"{sum(hit)} of the {len(out)} gauges of {Path(a.gauges).name} are in the forecast and count as not used"); f.loc[hit, "status"] = "not used"
    assert not Path(a.out).exists(), f"{a.out} exists"; Path(a.out).parent.mkdir(parents=True, exist_ok=True); part = Path(str(a.out) + ".part"); f.to_csv(part, index=False); part.rename(a.out)


if __name__ == "__main__":
    main()
