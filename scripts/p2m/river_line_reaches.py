"""The river between gauges as lines: for every USGS river gauge with a known datum in Galveston100m and Texas100m, the river
from the gauge down to the next gauge on the same water course (first step of the river level between gauges for the flood map).

Source: the USGS Network Linked Data Index (NLDI, NHDPlus flowlines), navigation "DM" (downstream along the main path) from the
river segment of each gauge. The first other gauge whose segment lies on that path ends the reach. Points are set every
--step m along the line; the two gauges are put on the line at the point nearest to them.
Responses are cached in data/nldi/ (not in git).
Input : data/p2m_three_domains_v1/river_bed_check_v1/river_gauges_with_network.csv, config/station_river_network.csv (comid)
        (--gauges FILE with a column comid: other gauges, e.g. those of a county, river_line_county_gauges.py)
Output: <out>/reaches.csv   one row per reach (upstream gauge, downstream gauge, length, where the gauges lie on the line)
        <out>/points.csv    reach, km from the upstream gauge, lat, lon
Usage : python scripts/p2m/river_line_reaches.py --out data/p2m_three_domains_v1/river_line_v1
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

API = "https://api.water.usgs.gov/nldi/linked-data"; HEAD = {"User-Agent": "python-requests"}
ap = argparse.ArgumentParser(); ap.add_argument("--gauges", default="data/p2m_three_domains_v1/river_bed_check_v1/river_gauges_with_network.csv"); ap.add_argument("--distance", type=int, default=400); ap.add_argument("--step", type=float, default=100.0)
ap.add_argument("--off-line-m", type=float, default=1500.0, help="a gauge farther than this from the line is not taken as lying on it"); ap.add_argument("--out", required=True); a = ap.parse_args(); O = Path(a.out); O.mkdir(parents=True, exist_ok=True)
for f in ("reaches.csv", "points.csv"):
    assert not (O / f).exists(), f"{O / f} exists"
G = pd.read_csv(a.gauges, dtype={"station_id": str})
if "comid" not in G.columns:                                                # a table of other gauges brings its own river segments (river_line_county_gauges.py)
    N = pd.read_csv("config/station_river_network.csv", dtype={"station_id": str}).drop_duplicates("station_id").set_index("station_id"); G["comid"] = G.station_id.map(N.comid)
G = G[G.comid.notna()].copy(); G["comid"] = G.comid.astype(np.int64)
C = Path("data/nldi"); C.mkdir(parents=True, exist_ok=True); S = requests.Session()


def flowlines(comid):
    f = C / f"dm_flowlines_{comid}_{a.distance}.json"
    if f.exists():
        return json.loads(f.read_text())
    for k in range(3):
        try:
            r = S.get(f"{API}/comid/{comid}/navigation/DM/flowlines", params={"distance": a.distance}, headers=HEAD, timeout=120)
            if r.status_code == 200:
                j = r.json(); f.write_text(json.dumps(j)); return j
            if r.status_code == 404:
                f.write_text("null"); return None
        except Exception:
            pass
        time.sleep(4)
    return None


def xy(lat, lon, lat0):
    return np.column_stack([np.asarray(lon) * 111320 * np.cos(np.deg2rad(lat0)), np.asarray(lat) * 110540])


by_comid = G.groupby("comid").station_id.apply(list).to_dict(); reaches, points = [], []
for n, g in enumerate(G.itertuples()):
    j = flowlines(g.comid)
    if not j or not j.get("features"):
        print(g.station_id, "no line"); continue
    F = {int(f["properties"]["nhdplus_comid"]): np.asarray(f["geometry"]["coordinates"], float)[:, :2] for f in j["features"] if f["geometry"]["type"] == "LineString"}
    if g.comid not in F:
        print(g.station_id, "its segment is not in the answer"); continue
    start = {tuple(np.round(c[0], 6)): k for k, c in F.items()}; order = [g.comid]
    while True:
        nxt = start.get(tuple(np.round(F[order[-1]][-1], 6)))
        if nxt is None or nxt in order:
            break
        order.append(nxt)
    # the first other gauge on the path (a gauge on the same segment counts when it lies farther down the line)
    L = np.vstack([F[k] if i == 0 else F[k][1:] for i, k in enumerate(order)]); seg = np.concatenate([np.full(len(F[k]) - (i > 0), k) for i, k in enumerate(order)]); P = xy(L[:, 1], L[:, 0], g.lat); d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    def on_line(lat, lon):
        q = xy([lat], [lon], g.lat)[0]; k = int(np.argmin(np.hypot(P[:, 0] - q[0], P[:, 1] - q[1]))); return d[k], float(np.hypot(P[k, 0] - q[0], P[k, 1] - q[1]))
    d0, off0 = on_line(g.lat, g.lon); best = None
    for k in order:
        for s in by_comid.get(k, []):
            if s == g.station_id:
                continue
            h = G[G.station_id == s].iloc[0]; d1, off1 = on_line(h.lat, h.lon)
            if d1 > d0 + 200 and off1 <= a.off_line_m and (best is None or d1 < best[1]):
                best = (s, d1, off1)
        if best is not None and best[1] <= d[np.where(seg == k)[0][-1]]:
            break
    if best is None:
        continue
    s, d1, off1 = best; kk = np.arange(d0, d1 + 1e-6, a.step); kk = np.append(kk, d1) if d1 - kk[-1] > 1 else kk; lon = np.interp(kk, d, L[:, 0]); lat = np.interp(kk, d, L[:, 1]); rid = f"{g.station_id}_{s}"
    reaches.append(dict(reach=rid, up=g.station_id, down=s, up_name=g.name, down_name=G[G.station_id == s].iloc[0]["name"], river=g.gnis_name, domain=g.domain, km=(d1 - d0) / 1000, up_off_the_line_m=off0, down_off_the_line_m=off1, points=len(kk)))
    points.append(pd.DataFrame({"reach": rid, "km": (kk - d0) / 1000, "lat": lat, "lon": lon}))
    if n % 25 == 0:
        print(n, rid, f"{(d1 - d0) / 1000:.1f} km", flush=True)
R = pd.DataFrame(reaches); R.round(3).to_csv(O / "reaches.csv", index=False); pd.concat(points).round(6).to_csv(O / "points.csv", index=False)
print(f"{len(R)} reaches between {len(set(R.up) | set(R.down))} gauges, {R.km.sum():.0f} km of river, {int(R.points.sum())} points; length of a reach: median {R.km.median():.1f} km, longest {R.km.max():.1f} km; "
      f"gauges more than 300 m off the line: {int((R.up_off_the_line_m > 300).sum())} upstream ends, {int((R.down_off_the_line_m > 300).sum())} downstream ends")
print(R.groupby("domain").agg(reaches=("reach", "count"), km=("km", "sum")).round(0).to_string())
