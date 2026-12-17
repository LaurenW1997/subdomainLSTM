"""Gauges of a county network put on the river network, so that river_line_reaches.py can run on them (river level between
gauges, Galveston100m): the river segment of NHDPlus at the position of every gauge.

Source: the USGS Network Linked Data Index (NLDI), "comid/position": the segment of the catchment the gauge stands in. A gauge on
a ditch that NHDPlus does not carry gets the segment of the stream next to it; river_line_reaches.py writes how far each gauge
lies from its line, and the reaches are screened on that. Answers are cached in data/nldi/ (not in git).
Input : --table CSV of the network (column, site_id, location "<id> <stream> @ <place>", lat, lon; the stage columns of --stage)
Output: --out CSV: station_id (H<site>), name, lat, lon, to_navd88_add_m (0: taken as NAVD88, checked later against the terrain
        line), domain, gnis_name (the stream named in the location), comid
Usage : python scripts/p2m/river_line_county_gauges.py --table FILE --stage FILE --out data/p2m_three_domains_v1/river_line_harris_county_v1/gauges_with_network.csv
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import pandas as pd
import requests

API = "https://api.water.usgs.gov/nldi/linked-data"; HEAD = {"User-Agent": "python-requests"}
ap = argparse.ArgumentParser(); ap.add_argument("--table", required=True); ap.add_argument("--stage", required=True); ap.add_argument("--prefix", default="H"); ap.add_argument("--domain", default="Galveston100m"); ap.add_argument("--out", required=True); a = ap.parse_args()
O = Path(a.out); assert not O.exists(), f"{O} exists"; O.parent.mkdir(parents=True, exist_ok=True); C = Path("data/nldi"); C.mkdir(parents=True, exist_ok=True); S = requests.Session()
g = pd.read_csv(a.table); cols = set(pd.read_csv(a.stage, nrows=0).columns); g = g[g.column.astype(str).isin(cols) & g.lat.notna()].drop_duplicates("site_id").reset_index(drop=True)


def comid(lat, lon):
    f = C / f"position_{lat:.5f}_{lon:.5f}.json"
    if f.exists():
        j = json.loads(f.read_text())
    else:
        j = None
        for _ in range(3):
            try:
                r = S.get(f"{API}/comid/position", params={"coords": f"POINT({lon:.6f} {lat:.6f})"}, headers=HEAD, timeout=90)
                if r.status_code == 200:
                    j = r.json(); f.write_text(json.dumps(j)); break
                if r.status_code == 404:
                    f.write_text("null"); break
            except Exception:
                pass
            time.sleep(3)
    try:
        return int(j["features"][0]["properties"]["comid"])
    except Exception:
        return None


rows = []
for k, r in enumerate(g.itertuples()):
    loc = re.sub(r"^\S+\s+", "", str(r.location)); rows.append(dict(station_id=f"{a.prefix}{r.site_id}", name=loc, lat=r.lat, lon=r.lon, to_navd88_add_m=0.0, domain=a.domain, gnis_name=loc.split(" @ ")[0].strip(), comid=comid(float(r.lat), float(r.lon))))
    if k % 40 == 0:
        print(k, rows[-1], flush=True)
T = pd.DataFrame(rows); print(f"{len(T)} gauges, {int(T.comid.notna().sum())} with a river segment, {T.comid.nunique()} segments; streams named: {T.gnis_name.nunique()}")
T = T[T.comid.notna()].copy(); T["comid"] = T.comid.astype("int64"); T.to_csv(O, index=False); print("->", O)
