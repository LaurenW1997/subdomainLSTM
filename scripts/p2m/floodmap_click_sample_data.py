"""Sample of a flood map with a time series behind every marsh gauge: the data of the time series (read only, JSON on standard output).

The map stays the most likely depth. Behind a gauge: the fitted level of leads 0 to 6 h, and around it
  the range of all gauges   level plus the 0.1 and the 0.9 quantile of observed minus fitted level in the nine storms left out
                            of the fit, by class of the fitted level above the normal level of the gauge (one table for all
                            gauges; lead 0 with the coefficients used with the readings, leads 1 to 6 with those used with
                            the forecasts; the upper side is the margin of marsh_upper_estimate.py)
  the envelope of the gauge level plus the largest excess and the largest shortfall this gauge has had in those storms, in
                            this class or a lower one (marsh_envelope_by_gauge.py)
For a replayed forecast time the observed level of the 12 h before and the 6 h after is added (not known in real time: the
marsh gauges have no real-time feed).
Input : --levels NPZ of marsh_left_out_storms.py --save-levels, --replays DIR with <forecast time>/marsh_sites.csv, --dataset DIR, --times forecast times
Output: JSON on standard output
Usage : python floodmap_click_sample_data.py --levels FILE --replays DIR --dataset DIR --times 20240911T18 20240828T05 > FILE.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

EDG = np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.3]); NC = len(EDG) + 1


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("levels", "replays", "dataset"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--times", nargs="+", required=True); ap.add_argument("--before", type=int, default=12); a = ap.parse_args()
    z = np.load(a.levels); storms = [str(s) for s in z["storms"]]; site = [str(s) for s in z["site"]]; ok = z["fitted"]; surf = z["marsh_surface"].astype(np.float64); norm = z["normal_level"].astype(np.float64); NG = len(site); ag = np.arange(NG)
    left = [j for j, k in enumerate(storms) if "Francine" not in k]

    def tables(v):
        c, r = [], []
        for j in left:
            L = z[f"level_{v}_{j}"].astype(np.float64); o = z[f"observed_{j}"].astype(np.float64); f = np.isfinite(L) & np.isfinite(o) & ok[None, :]; c.append(np.where(f, np.digitize(np.nan_to_num(L - norm[None, :]), EDG), -1)); r.append(np.where(f, o - L, np.nan))
        c, r = np.concatenate(c), np.concatenate(r); T = {k: np.full((NC, NG), np.nan) for k in ("lo", "hi", "elo", "ehi")}
        for k in range(NC):
            x = np.where(c == k, r, np.nan); has = np.isfinite(x).any(0)
            with np.errstate(all="ignore"):
                T["ehi"][k] = np.where(has, np.nanmax(x, 0), np.nan); T["elo"][k] = np.where(has, np.nanmin(x, 0), np.nan)
                if np.isfinite(x).sum() >= 200:
                    T["lo"][k], T["hi"][k] = np.nanquantile(x, 0.1), np.nanquantile(x, 0.9)
        for key, sgn in (("lo", -1), ("hi", 1), ("elo", -1), ("ehi", 1)):                # not on the wrong side of zero, widening as the level rises; a class without hours takes the class below
            F = np.maximum(sgn * T[key], 0)
            for k in range(1, NC):
                F[k] = np.where(np.isfinite(F[k]), np.fmax(F[k], F[k - 1]), F[k - 1])
            for k in range(NC - 2, -1, -1):
                F[k] = np.where(np.isfinite(F[k]), F[k], F[k + 1])
            T[key] = sgn * F
        return T

    TB = {"observed": tables("observed"), "forecast": tables("forecast")}
    ds = Path(a.dataset); sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s_, i) in enumerate(zip(sd.source, sd.station_id)) if s_ == "CRMS"}; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); rs = np.array([row[i] for i in site])
    rnd = lambda x: [None if not np.isfinite(v) else round(float(v), 3) for v in x]; out = {"classes_m": [float(x) for x in EDG], "cases": {}}
    for t in a.times:
        ms = pd.read_csv(Path(a.replays) / t / "marsh_sites.csv"); issue = pd.Timestamp(ms[ms.lead_h == 0].valid_utc.iloc[0]); leads = sorted(ms.lead_h.unique()); L = np.full((len(leads), NG), np.nan)
        for i, ld in enumerate(leads):
            g = ms[ms.lead_h == ld].set_index("site").level_m; L[i] = [g.get(s_, np.nan) for s_ in site]
        B = {}
        for key in ("lo", "hi", "elo", "ehi"):
            B[key] = np.stack([L[i] + TB["observed" if ld == 0 else "forecast"][key][np.digitize(np.nan_to_num(L[i] - norm), EDG), ag] for i, ld in enumerate(leads)])
        hours = list(range(-a.before, int(max(leads)) + 1)); ti = tm.get_indexer([issue + pd.Timedelta(hours=h) for h in hours]); obs = np.where((ti >= 0)[None, :], np.asarray(vals[rs][:, np.clip(ti, 0, None)], np.float64), np.nan)
        out["cases"][t] = {"issue_utc": issue.strftime("%Y-%m-%d %H:%M"), "leads_h": [int(x) for x in leads], "observed_hours": hours,
                           "sites": [{"id": site[s], "lat": round(float(z["lat"][s]), 5), "lon": round(float(z["lon"][s]), 5), "surface": round(float(surf[s]), 3), "normal": round(float(norm[s]), 3), "level": rnd(L[:, s]), "lo": rnd(B["lo"][:, s]), "hi": rnd(B["hi"][:, s]),
                                      "elo": rnd(B["elo"][:, s]), "ehi": rnd(B["ehi"][:, s]), "observed": rnd(obs[s])} for s in range(NG) if ok[s] and np.isfinite(L[:, s]).all() and np.isfinite(surf[s])]}
    json.dump(out, sys.stdout, separators=(",", ":"))


if __name__ == "__main__":
    main()
