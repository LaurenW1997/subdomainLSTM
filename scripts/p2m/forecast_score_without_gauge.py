"""Score of one forecast time of the flood map trial, as scored and again without one gauge (read only; CSV to stdout).
Made on 3 December 2026 for the forecast of 2 December 00 UTC: its six hours hold the wrong reading of USGS 07376000 Tickfaw River
at Holden (12.7 m instead of 5.85 m), so the observation is wrong there, not the forecast.
  python - --dir verify_scored_again_20261203/20261202T00 --controls p2m/more_v1/sums/controls_used.csv --marsh-model p2m/marsh_v9/model.npz --leave-out USGS:07376000
The groups and the numbers are those of floodmap_score_summary.py."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
for k in ("dir", "controls", "marsh-model", "leave-out"):
    ap.add_argument(f"--{k}", required=True)
a = ap.parse_args(); d = Path(a.dir)
v = pd.read_csv(d / "verification.csv", dtype={"station_id": str}); j = json.loads((d / "verification.json").read_text())
c = pd.read_csv(a.controls, dtype={"station_id": str}); c = c[c.used]; m = np.load(a.marsh_model); key = list(zip(v.source, v.station_id))
out = tuple(a.leave_out.split(":")); keep = np.array([k != out for k in key]); assert (~keep).sum() == 1, "the gauge to leave out is not in the table once"
groups = {"all stations with a forecast": np.ones(len(v), bool),
          "control points of the mapping model": np.array([k in set(zip(c.source, c.station_id)) for k in key]),
          "gauges of the marsh half": np.array([k in set(zip(m["input_source"], m["input_station"])) for k in key])}
rows = []
for which, w0 in (("as scored", np.ones(len(v), bool)), (f"without {a.leave_out.replace(':', ' ')}", keep)):
    for h in sorted(int(x) for x in j["leads"]):
        for g, w in groups.items():
            e = v.loc[w & w0, f"err_{h}h_cm"].dropna()
            if len(e):
                rows.append({"forecast_time_utc": j["cycle_utc"], "scored_utc": j["scored_utc"], "gauges": which, "lead_h": h, "stations": g, "n": len(e),
                             "rmse_cm": round(float(np.sqrt((e ** 2).mean())), 2), "mean_error_cm": round(float(e.mean()), 2),
                             "median_abs_error_cm": round(float(e.abs().median()), 2), "largest_abs_error_cm": round(float(e.abs().max()), 1)})
pd.DataFrame(rows).to_csv(sys.stdout, index=False)
