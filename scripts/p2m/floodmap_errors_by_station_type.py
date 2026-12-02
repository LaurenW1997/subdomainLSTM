"""Flood map of the trial: error at the gauges by kind of day and by type of station (read only).

The types are those of the LSTM work (config/station_groups.csv, column type: marsh, river / canal, urban creek (Houston),
tide gauge, estuary / tidal channel, lake). The flood map covers the Louisiana coast only, so no urban creek is in it.
What is compared, at every replayed forecast time, --lead hours ahead, level of the page minus level observed afterwards:
  marsh gauges          the fitted marsh level at the gauge (observed values inside a period marked as not reliable left out)
  gauges in the water   the level of the 400 m water block the gauge stands in (mapping model, tied to the gauges with the
                        fixed difference of a gauge from the other replayed times); control points of the mapping model are
                        counted apart as well, since the forecast at these gauges is what drives the mapping model
A gauge marked other_water in the data (its block holds water of the Atchafalaya floodway while the gauge stands outside the
floodway, across a levee or a flood gate) is not compared.
--apart SITE ... adds a row of the type without these gauges (a gauge where the mapping model is far off sets the RMSE of its type).
Kinds of day: the label of the replayed time (floodmap_trial_more_replay_times.csv), the three times of Francine, and the
times picked by date across the seasons; --merge gives three kinds (ordinary, high water without a hurricane, Francine).
Input : --data JSON of floodmap_click_data.py with the replayed times, --types CSV, --labels CSV, --unreliable CSV
Output: CSV on standard output (kind of day, type of station, gauges, values, RMSE, mean, largest), per gauge on standard error
Usage : python floodmap_errors_by_station_type.py --data FILE.json --types config/station_groups.csv --labels FILE.csv > FILE.csv
"""
from __future__ import annotations

import argparse
import base64
import json
import sys

import numpy as np
import pandas as pd

FRANCINE = ("20240911T12", "20240911T18", "20240912T00")
ORDER = ["ordinary (median of the days)", "picked by date across the seasons", "high water (85th percentile of the days)", "highest water", "Francine"]
MERGE = {ORDER[0]: "ordinary days", ORDER[1]: "ordinary days", ORDER[2]: "high water without a hurricane", ORDER[3]: "high water without a hurricane", "Francine": "Francine"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True); ap.add_argument("--types", required=True); ap.add_argument("--labels", required=True); ap.add_argument("--unreliable"); ap.add_argument("--lead", type=int, default=6); ap.add_argument("--merge", action="store_true"); ap.add_argument("--apart", nargs="*", default=[], help="gauges in the water to leave out in an extra row of their type"); a = ap.parse_args()
    d = json.load(open(a.data)); sg = pd.read_csv(a.types, dtype=str); ty = dict(zip(sg.station_id, sg.type)); lab = pd.read_csv(a.labels); L = {pd.Timestamp(t).strftime("%Y%m%dT%H"): s for t, s in zip(lab.forecast_time_utc, lab.group)}
    un = pd.read_csv(a.unreliable, parse_dates=["start_utc", "end_utc"]) if a.unreliable else None
    oc = np.unpackbits(np.frombuffer(base64.b64decode(d["water_blocks"]["ocean_model"]), np.uint8)); pos = {int(b): i for i, b in enumerate(np.frombuffer(base64.b64decode(d["water_blocks"]["block"]), "<u4"))}; rows = []
    for t, c in d["cases"].items():
        kind = "Francine" if t in FRANCINE else L.get(t, ORDER[1]); kind = MERGE[kind] if a.merge else kind; ho = c["observed_hours"].index(a.lead); il = c["leads_h"].index(a.lead); valid = pd.Timestamp(c["issue_utc"]).tz_localize(None) + pd.Timedelta(hours=a.lead)
        bad = set(un[(un.start_utc <= valid) & (un.end_utc + pd.Timedelta(days=1) > valid)].site) if un is not None else set()
        for n, g in enumerate(d["gauges"]):
            o, v = c["observed"][n][ho], c["level"][n][il]
            if o is not None and v is not None and g["id"] not in bad:
                rows.append({"time": t, "kind": kind, "type": ty.get(g["id"], "marsh"), "where": "marsh", "site": g["id"], "name": g["id"], "control": False, "error": v - o, "observed": o})
        base = np.frombuffer(base64.b64decode(c["water"]["base_cm"]), "<i2"); dl = np.frombuffer(base64.b64decode(c["water"]["delta_2cm"]), "i1").reshape(len(base), -1)
        for n, g in enumerate(d["water_gauges"]):
            p = pos[g["block"]]; o = c["water"]["observed"][n][ho]
            if o is not None and base[p] != -32768 and not g.get("other_water"):
                v = base[p] / 100 + (dl[p, a.lead - 1] * 0.02 if a.lead else 0.0)
                rows.append({"time": t, "kind": kind, "type": ty.get(g["id"], "other"), "where": "water of the ocean model" if oc[p] else "water of the land model", "site": g["id"], "name": g["name"], "control": bool(g["control"]), "error": v - o, "observed": o})
    for g in d["water_gauges"]:
        if g.get("other_water"):
            print(f"not compared: {g['id']} {g['name']} (its block of the page holds water of the Atchafalaya floodway, the gauge stands outside the floodway)", file=sys.stderr)
    e = pd.DataFrame(rows); kinds = [k for k in (list(dict.fromkeys(MERGE.values())) if a.merge else ORDER) if (e.kind == k).any()]; types = [x for x in ("marsh", "tide gauge", "estuary / tidal channel", "lake", "river / canal", "urban creek (Houston)", "other") if (e.type == x).any()]; out = []
    for k in kinds:
        ap_t = sorted(set(e[e.site.isin(a.apart)].type)); rows_x = [y for x in types for y in ([x, x + " without " + ", ".join(sorted(set(e[e.site.isin(a.apart) & (e.type == x)].name)))] if x in ap_t else [x])]
        for x in rows_x + ["gauges in the water, all types"] + (["gauges in the water, all types, without the same"] if a.apart else []):
            s = e[(e.kind == k) & ((e.type == x.split(" without ")[0]) if x.split(" without ")[0] in types else (e["where"] != "marsh")) & ~(e.site.isin(a.apart) & ("without" in x))]
            if len(s):
                nc = s[~s.control] if x != "marsh" else s.iloc[:0]; w = s.loc[s.error.abs().idxmax()]
                out.append({"kind_of_day": k, "forecast_times": s.time.nunique(), "type_of_station": x, "gauges": s.site.nunique(), "values": len(s), "rmse_m": round(float(np.sqrt((s.error ** 2).mean())), 3), "mean_error_m": round(float(s.error.mean()), 3), "median_rmse_of_a_gauge_m": round(float(s.groupby("site").error.apply(lambda v: np.sqrt((v ** 2).mean())).median()), 3),
                            "largest_error_m": round(float(w.error), 2), "largest_at": f"{w['name']} {w.time}", "gauges_not_control_points": nc.site.nunique() if len(nc) else "", "rmse_not_control_points_m": round(float(np.sqrt((nc.error ** 2).mean())), 3) if len(nc) else ""})
    pd.DataFrame(out).to_csv(sys.stdout, index=False, lineterminator="\n")
    w = e[e["where"] != "marsh"]; pg = w.groupby(["type", "site", "name", "where", "control"]).error.agg(n="size", rmse=lambda v: np.sqrt((v ** 2).mean()), mean="mean", low="min", high="max").reset_index().sort_values(["type", "rmse"], ascending=[True, False])
    print(f"lead {a.lead} h, {e.time.nunique()} forecast times, error = level of the page minus observed; gauges in the water, every time together:", file=sys.stderr); print(pg.round(2).to_string(index=False), file=sys.stderr)


if __name__ == "__main__":
    main()
