"""Flood map trial: what a wrong reading at one gauge did to the marsh level of the scheduled maps (read only).

Case: USGS 07376000 Tickfaw River at Holden, LA, 2 December 2026. The gauge read 12.70 to 12.75 m instead of 5.85 m for some hours
(last reading 5.85 m at 00 UTC, 12.70 m at 06 UTC, 12.74 m at 12 UTC, 5.85 m at 18 UTC). The check of the map program leaves a
gauge out when its level is far from anything in the training years; this river has been that high, so only three lead times of
the run of 06 UTC were left out (12.86 to 12.89 m) and the other lead times of the runs of 06 and 12 UTC used the reading.
Compared, at the 330 marsh gauges (marsh_sites.csv of each run, level of the marsh half):
  the run of 06 UTC, lead 4 (reading used) against lead 3 (gauge left out), one hour apart
  the run of 12 UTC, lead 4 against lead 3 (both with the reading): the ordinary step between two leads
  the run of 12 UTC, lead 6 (reading used) against the run of 18 UTC, lead 0 (reading back at 5.85 m), same valid hour
Runs on the server with the script on standard input; output on standard output.
Usage : ssh SERVER "cd /data/ywan245/subdomainLSTM && venv/bin/python -" < wrong_reading_marsh_level_check.py
"""
import pandas as pd

T = "/data/ywan245/subdomainLSTM/floodmap_trial/"; m = {c: pd.read_csv(T + f"floodmaps/{c}/marsh_sites.csv") for c in ("20261202T06", "20261202T12", "20261202T18")}


def lev(c, lead):
    d = m[c]; return d[d.lead_h == lead].set_index("site").level_m


def show(tag, a, b):
    d = (a - b).dropna(); q = d.abs()
    print(f"{tag}: marsh gauges {len(d)}; |difference| median {q.median():.3f} m, 95th percentile {q.quantile(0.95):.3f} m, largest {q.max():.3f} m; above 0.05 m {int((q > 0.05).sum())}, above 0.10 m {int((q > 0.10).sum())}")
    print("    largest:", ", ".join(f"{s} {v:+.2f}" for s, v in d.reindex(q.sort_values(ascending=False).index[:6]).items()))


show("run of 06 UTC, lead 4 (reading used) minus lead 3 (gauge left out)", lev("20261202T06", 4), lev("20261202T06", 3))
show("run of 12 UTC, lead 4 minus lead 3 (both with the reading)", lev("20261202T12", 4), lev("20261202T12", 3))
show("valid 18 UTC: run of 12 UTC lead 6 (reading used) minus run of 18 UTC lead 0 (reading back at 5.85 m)", lev("20261202T12", 6), lev("20261202T18", 0))
