"""The river level between gauges put into the data of the page of the three domains (third step; Galveston100m and Texas100m).

Every 400 m block of the page that a river line of river_line_profile.py runs through gets the level of the river for the
last observation and 1 to 6 h ahead:
    ordinary level of the point + (1 - w) * (gauge upstream - its ordinary level) + w * (gauge downstream - its ordinary level)
with the levels of the two gauges taken from the forecast of the page data (last observation, LSTM 1 to 6 h; NAVD88), the
mean over the points of the line in the block. Such a block is shown as water with that level, whatever the mapping model
gave there (a water level of the grid, a depth on land, or nothing). Only blocks shown for Galveston100m or Texas100m are
changed; a reach is used only when both its gauges have a forecast at every forecast time of the data.
The block of a river gauge itself (with a known datum and a forecast, also a gauge on no reach) shows the level of the gauge;
a gauge that lies far from the terrain line (river_line_profile.py: datum in doubt, or at a dam) is not treated so where a
river line runs through its block.
Added to the data: "river" = the blocks, their ordinary level, their reach and place on it (for the text of the page).
Also printed and written: the level of the map in the block of every river gauge against the level observed afterwards,
before and after the change.
Input : --data JSON.gz of floodmap_three_domains_data.py, --dir with river_line.csv and reaches_with_levels.csv
Output: --out JSON.gz (new), <out without .json.gz>_river_gauges_check.csv
Usage : python scripts/p2m/river_line_into_page_data.py --data IN.json.gz --dir data/p2m_three_domains_v1/river_line_v1 --out OUT.json.gz
"""
import argparse
import base64
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--dir", required=True); ap.add_argument("--gauges", default="data/p2m_three_domains_v1/river_bed_check_v1/river_gauges_with_network.csv")
ap.add_argument("--not-tied", default="deliverables/35_floodmap/river_line_between_gauges_gauges_against_the_terrain_line.csv", help="table of river_line_profile.py: gauges far from the terrain line keep the line in their block")
ap.add_argument("--ordinary", default=None, help="ordinary level of the gauges in the datum of the gauge (default: the file in --dir)"); ap.add_argument("--domains", nargs="+", default=["Galveston100m", "Texas100m"]); ap.add_argument("--out", required=True); a = ap.parse_args(); out = Path(a.out); chk = Path(str(out).replace(".json.gz", "") + "_river_gauges_check.csv"); assert not out.exists() and not chk.exists(), "output exists"
P = json.loads(gzip.decompress(Path(a.data).read_bytes())); assert "river" not in P, "the data already hold river levels"; g = P["grid"]; NB = g["rows"] * g["cols"]; D = Path(a.dir)
L = pd.read_csv(D / "river_line.csv"); R = pd.read_csv(D / "reaches_with_levels.csv", dtype={"up": str, "down": str}).set_index("reach"); G = pd.read_csv(a.gauges, dtype={"station_id": str}).set_index("station_id")
dec = lambda s, t: np.frombuffer(base64.b64decode(s), t); b64 = lambda x, t: base64.b64encode(np.ascontiguousarray(x, dtype=t).tobytes()).decode(); bits = lambda m: base64.b64encode(np.packbits(m).tobytes()).decode(); unbits = lambda s: np.unpackbits(dec(s, np.uint8))[:NB].astype(bool)
owner = dec(P["owner"], np.uint8); WB = unbits(P["water"]); SB = unbits(P["water_blocks"]); LB = unbits(P["land_with_a_map"]); pos = {x["id"]: n for n, x in enumerate(P["gauges"]) if x["source"] == "USGS"}; add = lambda s: 0.0 if P["gauges"][pos[s]]["datum"] == "NAVD88" else float(G.to_navd88_add_m[s])
keep = [P["domains"].index(d) + 1 for d in a.domains]; times = sorted(P["cases"])


def gauge_levels(c, s):
    """Level of a gauge at the forecast time and 1 to 6 h ahead (NAVD88), None when it has no forecast."""
    if s not in pos or not c["gauges"][pos[s]]:
        return None
    q = c["gauges"][pos[s]]; v = [q["before"][-1]] + list(q["fc"]); return None if any(x is None for x in v) else np.array(v, float) + add(s)


GL = {t: {s: gauge_levels(P["cases"][t], s) for s in set(R.up) | set(R.down)} for t in times}; ok = [r for r in R.index if all(GL[t][R.up[r]] is not None and GL[t][R.down[r]] is not None for t in times)]
print(f"reaches with a line {len(R)}, with a forecast at both gauges at every forecast time {len(ok)} ({R.km[ok].sum():.0f} km)"); L = L[L.reach.isin(ok)].copy()
L["b"] = (np.floor((L.lat - g["lat_south_edge"]) / g["dlat"]).astype(np.int64) * g["cols"] + np.floor((L.lon - g["lon_west_edge"]) / g["dlon"]).astype(np.int64)); L = L[(L.b >= 0) & (L.b < NB)]; L = L[np.isin(owner[L.b.to_numpy()], keep)].copy()
ub, inv = np.unique(L.b.to_numpy(), return_inverse=True); cnt = np.bincount(inv); mean = lambda v: np.bincount(inv, weights=v) / cnt; ordb = mean(L.ordinary_m.to_numpy())
rid = {r: k for k, r in enumerate(ok)}; L["ri"] = L.reach.map(rid); first = L.assign(i=inv).groupby("i").agg(ri=("ri", lambda x: x.mode().iloc[0])).ri.to_numpy(); kmb = np.array(L.assign(i=inv, k=np.where(L.ri.to_numpy() == first[inv], L.km, np.nan)).groupby("i").k.mean())
was_level, was_land = SB[ub], LB[ub] & ~WB[ub]; print(f"blocks with a river line {len(ub)} (about {len(ub) * 0.407 :.0f} km of blocks): {int(was_level.sum())} held a water level of the mapping model, {int((was_land & ~was_level).sum())} a depth on land, {int((~was_level & ~was_land).sum())} nothing")
# the block of a river gauge shows the gauge itself
NT = pd.read_csv(a.not_tied, dtype={"station_id": str}); far = set(NT.station_id[~NT.used_to_tie_the_line]); OG = pd.read_csv(a.ordinary or D / "ordinary_level_of_the_gauges_gauge_datum.csv", dtype={"station_id": str}).set_index("station_id").ordinary_gauge_datum_m
for s in G.index:
    if s in pos and s not in GL[times[0]]:
        for t in times:
            GL[t][s] = gauge_levels(P["cases"][t], s)
ubs = set(ub.tolist()); gs = [s for s in G.index if s in pos and (s not in far or P["gauges"][pos[s]].get("block") not in ubs) and s in OG.index and np.isfinite(OG[s] + G.to_navd88_add_m[s]) and all(GL[t].get(s) is not None for t in times) and P["gauges"][pos[s]].get("block") is not None and owner[P["gauges"][pos[s]]["block"]] in keep]
gb = np.array([P["gauges"][pos[s]]["block"] for s in gs], np.int64); gb, gi = np.unique(gb, return_index=True); gs = [gs[i] for i in gi]; n_line = len(ub); at = {b: k for k, b in enumerate(ub)}; extra = [k for k, b in enumerate(gb) if b not in at]; ex = {k: j for j, k in enumerate(extra)}
AB = np.concatenate([ub, gb[extra]]); slot = np.array([at[b] if b in at else n_line + ex[k] for k, b in enumerate(gb)], int); ord_all = np.concatenate([ordb, np.zeros(len(extra))]); ord_all[slot] = [OG[s] + G.to_navd88_add_m[s] for s in gs]
reach_all = np.concatenate([first, np.zeros(len(extra), int)]); reach_all[slot] = len(ok) + np.arange(len(gs)); km_all = np.concatenate([np.nan_to_num(kmb), np.zeros(len(extra))]); km_all[slot] = 0
n_far = len([s for s in far if s in pos and P["gauges"][pos[s]].get("block") in ubs])
print(f"blocks of river gauges that show the gauge itself {len(gs)} ({len(gs) - len(extra)} of them on a river line, {len(extra)} not; {n_far} gauges far from the terrain line are left to the line)")
SB2 = SB.copy(); SB2[AB] = True; WB2 = WB.copy(); WB2[AB] = True; old_rank = np.cumsum(SB) - 1; new_rank = np.cumsum(SB2) - 1; wu, wd = 1 - L.w.to_numpy(), L.w.to_numpy(); bu, bd = R.ordinary_up_m[L.reach].to_numpy(), R.ordinary_down_m[L.reach].to_numpy(); up, dn = R.up[L.reach].to_numpy(), R.down[L.reach].to_numpy()
rows = []
for t in times:
    c = P["cases"][t]; ref = dec(c["water"]["ref_cm"], "<i2"); dl = dec(c["water"]["delta_2cm"], np.int8).reshape(len(ref), 7); ref2 = np.full(int(SB2.sum()), -32768, np.int16); dl2 = np.full((len(ref2), 7), -128, np.int8); ob = np.flatnonzero(SB); ref2[new_rank[ob]] = ref; dl2[new_rank[ob]] = dl
    old = np.where(dl == -128, np.nan, (ref[:, None].astype(float) + 2.0 * dl) / 100); old[ref == -32768] = np.nan
    U = np.array([GL[t][s] for s in up]); Dn = np.array([GL[t][s] for s in dn]); lev = L.ordinary_m.to_numpy()[:, None] + wu[:, None] * (U - bu[:, None]) + wd[:, None] * (Dn - bd[:, None]); v = np.column_stack([mean(lev[:, i]) for i in range(7)])
    va = np.vstack([v, np.zeros((len(extra), 7))]); va[slot] = np.array([GL[t][s] for s in gs]); r = np.round(100 * va.mean(1)); d = np.clip(np.round((100 * va - r[:, None]) / 2), -127, 127); ref2[new_rank[AB]] = r.astype(np.int16); dl2[new_rank[AB]] = d.astype(np.int8); c["water"] = {"ref_cm": b64(ref2, "<i2"), "delta_2cm": b64(dl2, np.int8)}
    back = (r[:, None] + 2 * d) / 100; before = np.full(len(ub), np.nan); before[was_level] = old[old_rank[ub[was_level]], 6]; ch = v[:, 6] - before
    print(f"{t}: river level 6 h ahead {np.nanmin(v[:, 6]):.2f} to {np.nanmax(v[:, 6]):.2f} m NAVD88, above the ordinary level {np.min(v[:, 6] - ordb):+.2f} to {np.max(v[:, 6] - ordb):+.2f} m (median {np.median(v[:, 6] - ordb):+.2f} m); as packed off by at most {np.abs(back - va).max():.3f} m; "
          f"where the mapping model held a level ({int(np.isfinite(ch).sum())} blocks) the change is median {np.nanmedian(ch):+.2f} m, 5th to 95th percentile {np.nanpercentile(ch, 5):+.2f} to {np.nanpercentile(ch, 95):+.2f} m")
    new = np.where(dl2 == -128, np.nan, (ref2[:, None].astype(float) + 2.0 * dl2) / 100); new[ref2 == -32768] = np.nan
    for s, n in pos.items():
        x = P["gauges"][n]; q = c["gauges"][n]
        if s not in G.index or not q or not q.get("after") or x.get("block") is None or owner[x["block"]] not in keep:
            continue
        b = x["block"]; o = np.array([np.nan if z is None else z for z in q["after"]], float) + add(s); m0 = old[old_rank[b], 1:] if SB[b] and (WB[b] or not LB[b]) else np.full(6, np.nan); m1 = new[new_rank[b], 1:] if SB2[b] and (WB2[b] or not LB[b]) else np.full(6, np.nan)
        rm = lambda y: float(np.sqrt(np.nanmean((y - o) ** 2))) if np.isfinite(y - o).any() else np.nan
        rows.append(dict(forecast_time=t, station_id=s, name=x["name"], domain=P["domains"][owner[b] - 1], end_of_a_reach=s in set(R.up[ok]) | set(R.down[ok]), block_on_a_river_line=bool(np.isin(b, ub)), block_shows_the_gauge=bool(np.isin(b, gb)), observed_m=float(np.nanmean(o)), rmse_map_before_m=rm(m0), rmse_map_with_the_river_level_m=rm(m1)))
P["water"] = bits(WB2); P["water_blocks"] = bits(SB2)
P["river"] = {"block": b64(AB, "<u4"), "ordinary_cm": b64(np.round(100 * ord_all), "<i2"), "reach": b64(reach_all, "<u2"), "km_x10": b64(np.round(10 * km_all), "<u2"), "reaches": [{"up": pos[R.up[r]], "down": pos[R.down[r]], "km": round(float(R.km[r]), 1)} for r in ok] + [{"up": pos[s], "down": pos[s], "km": 0, "gauge": True} for s in gs]}
out.write_bytes(gzip.compress(json.dumps(P, separators=(",", ":")).encode(), 9)); print("->", out, f"{out.stat().st_size / 1e6:.2f} MB")
C = pd.DataFrame(rows)
if len(C):
    C.round(3).to_csv(chk, index=False)
    for t, q in C.groupby("forecast_time"):
        for lab, sel in (("all river gauges of the two domains with a datum", q), ("gauges whose block shows the gauge itself", q[q.block_shows_the_gauge]), ("the other gauges", q[~q.block_shows_the_gauge])):
            print(f"{t}, {lab} ({len(sel)}): level of the map in the block of the gauge against the observed afterwards, RMSE per gauge mean / median: before {sel.rmse_map_before_m.mean():.2f} / {sel.rmse_map_before_m.median():.2f} m ({int(sel.rmse_map_before_m.notna().sum())} with a level), "
                  f"with the river level {sel.rmse_map_with_the_river_level_m.mean():.2f} / {sel.rmse_map_with_the_river_level_m.median():.2f} m ({int(sel.rmse_map_with_the_river_level_m.notna().sum())})")
