"""Flood map trial: the error of the water-level forecast that fed one flood map, once the hours have been observed.

verify_cycle.py (scripts/operational) has compared the forecast of one cycle with the observations; this script adds the lines
of that cycle to one table for all cycles: per lead, for all stations with a forecast, for the control points of the mapping
model and for the gauges of the marsh half. The depth of the flood map itself cannot be scored in real time (the marsh gauges
are not real-time); this is the error of its inputs.
Input : --dir DIR with verification.csv and verification.json of verify_cycle.py, --controls controls_used.csv, --marsh-model model.npz
Output: --table CSV, lines appended (one per lead and group of stations)
Usage : python floodmap_score_summary.py --dir verify/20261130T12 --controls FILE --marsh-model FILE --table verify/summary_all_cycles.csv
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("dir", "controls", "marsh-model", "table"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); d = Path(a.dir); v = pd.read_csv(d / "verification.csv", dtype={"station_id": str}); j = json.loads((d / "verification.json").read_text())
    c = pd.read_csv(a.controls, dtype={"station_id": str}); c = c[c.used]; m = np.load(a.marsh_model); key = list(zip(v.source, v.station_id))
    groups = {"all stations with a forecast": np.ones(len(v), bool), "control points of the mapping model": np.array([k in set(zip(c.source, c.station_id)) for k in key]), "gauges of the marsh half": np.array([k in set(zip(m["input_source"], m["input_station"])) for k in key])}
    rows = []
    for h in sorted(int(x) for x in j["leads"]):                         # the leads verify_cycle.py counts as observed
        for g, w in groups.items():
            e = v.loc[w, f"err_{h}h_cm"].dropna()
            if len(e):
                rows.append({"forecast_time_utc": j["cycle_utc"], "scored_utc": j["scored_utc"], "lead_h": h, "stations": g, "n": len(e), "rmse_cm": round(float(np.sqrt((e ** 2).mean())), 2), "mean_error_cm": round(float(e.mean()), 2),
                             "median_abs_error_cm": round(float(e.abs().median()), 2), "largest_abs_error_cm": round(float(e.abs().max()), 1)})
    t = pd.DataFrame(rows); p = Path(a.table); t.to_csv(p, mode="a", header=not p.exists(), index=False); print(t.to_string(index=False) if len(t) else "no lead observed yet")


if __name__ == "__main__":
    main()
