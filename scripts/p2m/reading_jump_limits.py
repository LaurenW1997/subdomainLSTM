"""Flood map trial: limits for a jump of the reading at the gauges the map takes its levels from, and a test of the rule (read only).

Why: on 2 December 2026 the gauge Tickfaw River at Holden read 12.7 m instead of 5.85 m for 13 hours. The level lay inside what
the training years hold, so the check of the map program (level far from anything in the training years) let it pass.
Rule tried: a gauge is left out when its hourly level rises or falls within one hour by more than FACTOR times the largest
rise (fall) of its own hourly record of 2010 to 2023, and by more than FLOOR metres. Rise and fall have their own limit (a creek
rises much faster than it falls). Other rules are counted beside it: a fixed limit for all gauges, and other factors.
Gauges: the inputs of the marsh half (marsh model), the control points of the mapping model, the gauges of the Atchafalaya floodway.
Test: the limits come from 2010 to 2023 only; the hours of 2024 to the end of the dataset are then searched for jumps, and every
one found is printed with the levels around it, to see whether it is a real rise or a wrong reading.
Runs on the server with the script on standard input.
Output: standard output  CSV of the limits (source, station_id, name, hours, largest rise and fall in 1 h of 2010 to 2023)
        standard error   the counts per rule and the jumps found in 2024 to 2026
Usage : ssh SERVER "cd /data/ywan245/subdomainLSTM && venv/bin/python -" < reading_jump_limits.py > limits.csv 2> test.txt
"""
import sys

import numpy as np
import pandas as pd

R = "/data/ywan245/subdomainLSTM/"; D = R + "data/dataset_v6/"; FLOOR = 0.5; SPLIT = pd.Timestamp("2024-01-01"); say = lambda *x: print(*x, file=sys.stderr)
st = pd.read_csv(D + "stations.csv", dtype={"station_id": str}); t = pd.DatetimeIndex(np.load(D + "time.npy")); V = np.load(D + "values.npy", mmap_mode="r"); row = {(s, i): k for k, (s, i) in enumerate(zip(st.source, st.station_id))}
m = np.load(R + "p2m/marsh_v9/model.npz", allow_pickle=True); use = {(str(s), str(i)) for s, i in zip(m["input_source"], m["input_station"])}
use |= {(r.source, r.station_id) for r in pd.read_csv(R + "floodmap_trial/control_point_bounds.csv", dtype={"station_id": str}).itertuples()}
z = np.load(R + "p2m/floodway_v1/floodway_south_of_30N.npz", allow_pickle=True); use |= {(str(s), str(i)) for s, i in zip(z["gauge_source"], z["gauge_id"])}
keys = sorted(k for k in use if k in row); X = np.stack([np.asarray(V[row[k]], np.float64) for k in keys]); d = X[:, 1:] - X[:, :-1]; td = t[1:]; tr = td < SPLIT; te = ~tr
up = np.nanmax(np.where(tr[None, :], d, np.nan), 1); dn = -np.nanmin(np.where(tr[None, :], d, np.nan), 1); ntr = np.isfinite(d[:, tr]).sum(1); nte = np.isfinite(d[:, te]).sum(1)
say(f"gauges {len(keys)} (of {len(use)} used by the map); hours with a change over 1 h: {int(ntr.sum()):,} in 2010 to 2023, {int(nte.sum()):,} from 2024 to {td[-1]:%d %B %Y}")
rules = {f"fixed {x:.0f} m": (np.full(len(keys), x), np.full(len(keys), x)) for x in (1.0, 2.0, 3.0)}
rules.update({f"own record x {f}, at least {FLOOR} m": (np.maximum(FLOOR, f * up), np.maximum(FLOOR, f * dn)) for f in (1.0, 1.5, 2.0, 3.0)}); dt = np.where(te[None, :], d, np.nan); found = {}
for name, (a, b) in rules.items():
    fl = (dt > a[:, None]) | (dt < -b[:, None]); g, j = np.where(fl); ev = []
    for gi in np.unique(g):
        jj = j[g == gi]; ev += [(gi, s) for s in [jj[0]] + [x for x, y in zip(jj[1:], jj[:-1]) if x - y > 24]]      # jumps of a gauge within a day count as one
    found[name] = ev
    say(f"{name:34s} limit for a rise: median of the gauges {np.median(a):.2f} m (5th to 95th percentile {np.percentile(a, 5):.2f} to {np.percentile(a, 95):.2f}), for a fall {np.median(b):.2f} m; found from 2024: {int(fl.sum())} hours at {len(np.unique(g))} gauges, {len(ev)} events")
for name in [n for n in rules if n.startswith("own record x 1.5") or n.startswith("own record x 2.0")]:
    say("\n==", name); a, b = rules[name]
    for gi, s in found[name]:
        say(f"  {keys[gi][1]:16s} {st.name[row[keys[gi]]][:40]:40s} {td[s]:%Y-%m-%d %H} UTC change {d[gi, s]:+.2f} m (limits +{a[gi]:.2f} / -{b[gi]:.2f}); levels from 3 h before: " + " ".join("nan" if not np.isfinite(v) else f"{v:.2f}" for v in X[gi, max(s - 3, 0):s + 9]))
pd.DataFrame({"source": [k[0] for k in keys], "station_id": [k[1] for k in keys], "name": [st.name[row[k]] for k in keys], "hours_2010_2023": ntr, "largest_rise_1h_2010_2023_m": np.round(up, 3), "largest_fall_1h_2010_2023_m": np.round(dn, 3)}).to_csv(sys.stdout, index=False, lineterminator="\n")
