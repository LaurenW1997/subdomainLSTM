"""The river level between gauges, worked out from the real-time forecast, next to the flood map of the demo of the three
domains (Galveston100m and Texas100m; offline, the product is unchanged).

For every river gauge that has a gauge upstream and one downstream on the same main stem (the hidden gauges of
river_between_gauges_test.py) and every forecast time of the page data:
  river line from the neighbours   the LSTM forecast (1 to 6 h) of the two neighbours, each less its own ordinary level
                                   (median of 2023-2026), carried along the river by distance, on top of an ordinary level
                                   of the hidden gauge taken from the fine terrain (USGS 3DEP, lowest point within 150 m;
                                   shift form of river_low_water_line_test.py). Nothing of the hidden gauge itself is used.
  the same on a perfect line       the same rise on top of the gauge's own ordinary level (what a perfect water line gives)
  flood map                        the level of the map (tied to the gauges) in the 400 m water block of the gauge, 1 to 6 h
  LSTM at the gauge                the forecast of the hidden gauge itself (possible only where a gauge stands)
against the level observed afterwards at the hidden gauge (NAVD88); where that is not in yet, against the level observed at
the forecast time.
Inputs : --data (page data of the demo, json.gz), data/p2m_three_domains_v1/river_bed_check_v1/ (tables of the tests),
         --tie (tables of the gauges the water level of the map is tied to)
Outputs: <out>.csv, <out>.png
Usage  : python scripts/p2m/river_between_gauges_realtime.py --data data/p2m_three_domains_v1/<page data>.json.gz --out deliverables/35_floodmap/river_level_between_gauges_realtime_20261216
"""
import argparse
import base64
import gzip
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--dir", default="data/p2m_three_domains_v1/river_bed_check_v1"); ap.add_argument("--tie", nargs="*", default=["deliverables/35_floodmap/galveston_water_level_tied_to_the_gauges_tie_gauges.csv", "deliverables/35_floodmap/texas_water_level_tied_to_the_gauges_tie_gauges.csv"]); ap.add_argument("--out", required=True); a = ap.parse_args(); D = Path(a.dir)
for sfx in (".csv", ".png"):
    assert not Path(a.out + sfx).exists(), f"{a.out + sfx} exists"
P = json.load(gzip.open(a.data)); T = pd.read_csv(D / "gauge_between_two_gauges.csv", dtype={"up": str, "mid": str, "down": str}); G = pd.read_csv(D / "river_gauges_with_network.csv", dtype={"station_id": str}).set_index("station_id")
E = pd.read_csv(D / "fine_terrain_at_the_gauges_3dep.csv", dtype={"station_id": str}).set_index("station_id"); Z = np.load(D / "long_records_river_gauges.npz"); tt = pd.to_datetime(Z["time"]); test = np.asarray(tt >= pd.Timestamp("2023-01-01"))
rec = {str(s): Z["values"][k].astype(float) + float(G.to_navd88_add_m.get(str(s), np.nan)) for k, s in enumerate(Z["station_id"])}; fine = lambda s: float(E.dem_lowest_within_150m_m.get(s, np.nan))
pos = {g["id"]: n for n, g in enumerate(P["gauges"]) if g["source"] == "USGS"}; add = lambda s: 0.0 if P["gauges"][pos[s]]["datum"] == "NAVD88" else float(G.to_navd88_add_m[s])
SB = np.unpackbits(np.frombuffer(base64.b64decode(P["water_blocks"]), np.uint8)); rank = np.cumsum(SB) - 1
arr = lambda v, s: np.array([np.nan if x is None else x for x in v], float) + add(s) if v is not None else None
TIE = set()
for f in a.tie:
    q = pd.read_csv(f, dtype=str); TIE |= set(q.station_id[q.tie_point == "True"])
rows = []
for t, C in sorted(P["cases"].items()):
    ref = np.frombuffer(base64.b64decode(C["water"]["ref_cm"]), "<i2"); dl = np.frombuffer(base64.b64decode(C["water"]["delta_2cm"]), np.int8).reshape(len(ref), -1); nl = dl.shape[1]
    for _, r in T.iterrows():
        if r.km_up < 0.5 or r.km_down < 0.5 or any(s not in rec or s not in pos for s in (r.up, r.mid, r.down)):
            continue
        ok = np.isfinite(rec[r.up]) & np.isfinite(rec[r.mid]) & np.isfinite(rec[r.down]) & test
        if ok.sum() < 2000:
            continue
        w = r.km_up / (r.km_up + r.km_down); bU, bM, bD = (float(np.median(rec[s][ok])) for s in (r.up, r.mid, r.down)); base = fine(r.mid) + (1 - w) * (bU - fine(r.up)) + w * (bD - fine(r.down))
        gU, gM, gD = (C["gauges"][pos[s]] for s in (r.up, r.mid, r.down)); fU, fM, fD = arr(gU["fc"], r.up), arr(gM["fc"], r.mid), arr(gD["fc"], r.down)
        if fU is None or fM is None or fD is None or not (np.isfinite(fU).all() and np.isfinite(fD).all()):
            continue
        aft = arr(gM.get("after"), r.mid); scored = "observed afterwards" if aft is not None and np.isfinite(aft).sum() >= 4 else "observed at the forecast time"; obs = aft if scored == "observed afterwards" else np.full(6, arr(gM["before"], r.mid)[-1])
        if not np.isfinite(obs).any():
            continue
        rise = (1 - w) * (fU - bU) + w * (fD - bD); b = P["gauges"][pos[r.mid]].get("block"); mp = np.full(6, np.nan)
        if b is not None and SB[b] and ref[rank[b]] != -32768:
            q = dl[rank[b], nl - 6:].astype(float); mp = np.where(q == -128, np.nan, (ref[rank[b]] + 2 * q) / 100)
        rm = lambda x: float(np.sqrt(np.nanmean((x - obs) ** 2))) if np.isfinite(x - obs).any() else np.nan; dm = lambda x: float(np.nanmean(x - obs)) if np.isfinite(x - obs).any() else np.nan
        rows.append(dict(forecast_time=t, scored_against=scored, river=r.river, station_id=r.mid, name=r.mid_name, domain=r.domain, km_to_the_upstream_gauge=r.km_up, km_to_the_downstream_gauge=r.km_down, lake_between_km2=np.nanmax([r.lake_up_km2, r.lake_down_km2, 0.0]),
                         control_point=bool(P["gauges"][pos[r.mid]].get("control")), tie_point=r.mid in TIE, observed_m=float(np.nanmean(obs)), rise_carried_from_the_neighbours_m=float(np.mean(rise)), rmse_river_line_m=rm(base + rise), diff_river_line_m=dm(base + rise),
                         rmse_river_line_perfect_m=rm(bM + rise), diff_river_line_perfect_m=dm(bM + rise), rmse_flood_map_m=rm(mp), diff_flood_map_m=dm(mp), rmse_lstm_at_the_gauge_m=rm(fM)))
R = pd.DataFrame(rows); R.round(3).to_csv(a.out + ".csv", index=False); K = [("rmse_flood_map_m", "flood map (tied to the gauges)"), ("rmse_river_line_m", "river line from the neighbours, fine terrain"), ("rmse_river_line_perfect_m", "the same on a perfect line"), ("rmse_lstm_at_the_gauge_m", "LSTM at the gauge")]
for t, q in R.groupby("forecast_time"):
    both = q.dropna(subset=["rmse_flood_map_m", "rmse_river_line_m"]); print(f"forecast of {t} ({q.scored_against.iloc[0]}): {len(q)} hidden gauges, {len(both)} of them with a level in the map; RMSE per gauge over the 6 h, mean / median")
    for sel, lab in ((q, "all"), (both, "with a level in the map"), (both[~both.control_point & ~both.tie_point], "with a level in the map, not a control or tie point"), (q[q.lake_between_km2 < 1], "no lake between the gauges")):
        print(f"  {lab:52s} ({len(sel):2d})  " + "   ".join(f"{n.split(',')[0].split(' (')[0]} {sel[c].mean():.2f} / {sel[c].median():.2f} m ({int(sel[c].notna().sum())})" for c, n in K))
    print(f"  river line closer to the observed than the map at {int((both.rmse_river_line_m < both.rmse_flood_map_m).sum())} of {len(both)}; the rise carried from the neighbours: {q.rise_carried_from_the_neighbours_m.min():+.2f} to {q.rise_carried_from_the_neighbours_m.max():+.2f} m, median {q.rise_carried_from_the_neighbours_m.median():+.2f} m")

INK = "#111111"; COL = {"diff_flood_map_m": "#9a9a9a", "diff_river_line_m": "#d6450c", "diff_river_line_perfect_m": "#2a6fb0"}; LAB = {"diff_flood_map_m": "flood map, water level tied to the gauges", "diff_river_line_m": "river line from the two neighbours, ordinary level from the fine terrain", "diff_river_line_perfect_m": "the same on the gauge's own ordinary level (a perfect line)"}
times = sorted(R.forecast_time.unique()); order = R[R.forecast_time == times[-1]].sort_values(["river", "km_to_the_upstream_gauge"]).station_id.tolist(); y = {s: len(order) - 1 - k for k, s in enumerate(order)}
fig, ax = plt.subplots(1, len(times), figsize=(6.3 * len(times) + 0.6, 9.2), sharey=True, squeeze=False); ax = ax[0]
for x, t in zip(ax, times):
    q = R[(R.forecast_time == t) & R.station_id.isin(order)]; yy = q.station_id.map(y)
    for c in COL:
        x.scatter(np.clip(q[c], -11.6, 11.6), yy, s=22, color=COL[c], edgecolor="white", lw=0.4, zorder=3, label=LAB[c])
    x.axvline(0, color=INK, lw=0.8); x.set_xscale("symlog", linthresh=1, linscale=1.6); x.set_xlim(-12, 12); x.set_xticks([-10, -3, -1, -0.5, 0, 0.5, 1, 3, 10]); x.set_xticklabels(["-10", "-3", "-1", "-0.5", "0", "0.5", "1", "3", "10"]); x.grid(axis="x", color="#e3e3df", lw=0.5); x.set_axisbelow(True)
    x.set_xlabel("Level worked out minus observed, mean of 1 to 6 h ahead (m)", fontsize=9.5); x.set_title(f"forecast of {pd.Timestamp(P['cases'][t]['issue_utc']).strftime('%d %B %Y %H')} UTC, against the level {q.scored_against.iloc[0]}", fontsize=10, loc="left"); x.tick_params(labelsize=8.8)
    for s in ("top", "right"):
        x.spines[s].set_visible(False)
nm = R.drop_duplicates("station_id").set_index("station_id"); ax[0].set_yticks([y[s] for s in order]); ax[0].set_yticklabels([f"{nm.name[s].split(',')[0][:38]}{' *' if nm.lake_between_km2[s] >= 1 else ''}" for s in order], fontsize=7); ax[0].set_ylim(-1, len(order))
ax[0].legend(loc="lower left", bbox_to_anchor=(-0.02, 1.035), fontsize=9, frameon=False); fig.suptitle("Galveston100m and Texas100m: river gauges with a gauge upstream and one downstream, real-time forecast (NAVD88; * a lake between the gauges; no grey dot: no water level in the map there)", fontsize=11, y=0.992)
fig.subplots_adjust(left=0.22, right=0.985, top=0.875, bottom=0.06, wspace=0.06); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")
