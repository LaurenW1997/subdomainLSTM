"""Flood map: the level the mapping model gives in the Mississippi River, against the river gauges (read only, text on standard output).

The mapping model after Bao et al. (2025) has a model for the cells of the river too (always under water: Model-1); the trial
product leaves them out because it shows the depth on land only. Here, for the replayed forecast times, the depth of the river
cells within 600 m of a gauge is turned into a level (depth minus the depth of the bed, minus the 0.35 m added to the inputs,
minus the offset of the gauge, observed minus numerical model, of observed_inputs.py) and set against the level observed at the
gauge, leads 0 to 6 h. Carrollton is not a control point of the mapping model; Baton Rouge and Belle Chasse are. For comparison:
the offset taken between the two control points along the river instead of the gauge's own, and no mapping model at all (a
straight line along the river between the levels at the two control points, by river mile).
Paths are those of the user's own folder on the server; nothing is written.
Usage : python mapping_model_river_check.py   (from /data/ywan245/subdomainLSTM, venv)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

R = Path("/data/ywan245/subdomainLSTM"); P = R / "p2m"; ADD = 0.35
sys.path.insert(0, str(R / "floodmap_trial/code"))
from mapping_fit import grid  # noqa: E402
from p2m_paper import predict  # noqa: E402

m = np.load(P / "more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz"); model = {k: m[k] for k in m.files}
jj, ii, mt = model["jj"], model["ii"], model["model"]; h, roms, lat, lon = grid(P / "more_v1/runs"); NY, NX = h.shape
land = np.load(P / "fit_v3/eval_Exp1_fully_coupled.npz")["dmax_no_storm"] <= 0.1
idx = np.full((NY, NX), -1, np.int64); idx[jj, ii] = np.arange(len(jj))
c = pd.read_csv(P / "more_v1/sums/controls_used.csv", dtype={"station_id": str}); keys = [(r.source, str(r.station_id).lstrip("0")) for r in c.itertuples()]; assert (c.used.to_numpy(bool) == model["used"]).all()
of = pd.read_csv(P / "obs_v3/stations.csv", dtype={"station_id": str}); print("offset table columns:", list(of.columns)[:12], "rows", len(of))
off = {(r.source, r.station_id): float(r.offset_m) for r in of.itertuples()}
G = {"Baton Rouge": ("USGS", "07374000", 1892, 2811, 228.4), "Carrollton": ("NOAA_COOPS", "8761955", 1321, 3828, 102.8), "Belle Chasse": ("USGS", "07374525", 1236, 3979, 75.9)}
for n, g in G.items():
    print(n, "offset observed minus model:", off.get((g[0], g[1])))
ds = R / "data/dataset_v6"; sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); print("dataset", vals.shape, tm[0], tm[-1])
row = {(s, i): k for k, (s, i) in enumerate(zip(sd.source, sd.station_id))}
# cells of the river around each gauge that have a Model-1 (always under water)
sel = {}
for n, (s, i, j0, i0, rm) in G.items():
    J, I = np.mgrid[j0 - 6:j0 + 7, i0 - 6:i0 + 7]; q = idx[J, I].ravel(); q = q[q >= 0]; q = q[(mt[q] == 1) & ~land[jj[q], ii[q]]]; sel[n] = q; print(n, "river cells with Model-1 within 600 m:", len(q), "in the dataset:", (s, i) in row)
maps = R / "floodmap_trial/replay_verified_22_times_ground_passing/maps"; times = sorted(p.name for p in maps.iterdir() if (p / "inputs.csv").exists()); print(len(times), "forecast times")
rows = []
for t in times:
    x = pd.read_csv(maps / t / "inputs.csv", dtype={"station_id": str}); x["key"] = list(zip(x.source, x.station_id.str.lstrip("0"))); issue = pd.Timestamp(x[x.lead_h == 0].valid_utc.iloc[0])
    X = np.stack([x[x.lead_h == L].set_index("key").input_of_the_mapping_model_m.reindex(keys).to_numpy() for L in range(7)]); assert np.isfinite(X[:, model["used"]]).all(), t
    lv = {n: x[(x.station_id.str.lstrip("0") == g[1].lstrip("0"))].set_index("lead_h").level_navd88_m for n, g in G.items()}
    for n, (s, i, j0, i0, rm) in G.items():
        q = sel[n]
        if len(q) == 0:
            continue
        d = predict(model, X[:, model["used"]], q); L_model = np.median(d - h[jj[q], ii[q]][None, :], 1)                # level of the river, frame of the mapping model
        ti = tm.get_indexer([issue + pd.Timedelta(hours=L) for L in range(7)]); ob = np.where(ti >= 0, np.asarray(vals[row[(s, i)]][np.clip(ti, 0, None)], np.float64), np.nan) if (s, i) in row else np.full(7, np.nan)
        for L in range(7):
            rows.append({"time": t, "lead": L, "gauge": n, "model_frame": L_model[L], "observed": ob[L], "input_BR": X[L, keys.index(("USGS", "7374000"))], "input_BC": X[L, keys.index(("USGS", "7374525"))],
                         "navd_BR": lv["Baton Rouge"].get(L, np.nan), "navd_BC": lv["Belle Chasse"].get(L, np.nan)})
r = pd.DataFrame(rows); pd.set_option("display.width", 250)
oBR, oBC = off[("USGS", "07374000")], off[("USGS", "07374525")]; print("offsets BR, BC:", oBR, oBC)
for n, g in G.items():
    a = r[r.gauge == n].copy(); w = (g[4] - 75.9) / (228.4 - 75.9); o = off.get((g[0], g[1]), np.nan)
    a["map_own_offset"] = a.model_frame - ADD - o                                       # mapping model, own offset of the gauge
    a["map_offset_between"] = a.model_frame - ADD - (w * oBR + (1 - w) * oBC)            # mapping model, offset taken between the two control points along the river
    a["straight_line"] = w * a.navd_BR + (1 - w) * a.navd_BC                             # no mapping model: straight line along the river between the levels at the two control points
    f = np.isfinite(a.observed)
    print(f"\n{n}: {int(f.sum())} values, observed {a.observed[f].min():.2f} to {a.observed[f].max():.2f} m, mean {a.observed[f].mean():.2f}")
    for k in ("map_own_offset", "map_offset_between", "straight_line"):
        e = (a[k] - a.observed)[f]; e6 = (a[k] - a.observed)[f & (a.lead == 6)]
        print(f"  {k:20s} bias {e.mean():+.2f}  RMSE {np.sqrt((e ** 2).mean()):.2f}  RMSE after removing the mean difference {e.std():.2f}  largest {e.abs().max():.2f} | lead 6: bias {e6.mean():+.2f} RMSE {np.sqrt((e6 ** 2).mean()):.2f}")
    for name, pick in (("river low, Baton Rouge below 3 m", a.navd_BR < 3), ("river middle, 3 to 6 m", (a.navd_BR >= 3) & (a.navd_BR < 6)), ("river high, Baton Rouge above 6 m", a.navd_BR >= 6)):
        for k in ("map_own_offset", "map_offset_between", "straight_line"):
            e = (a[k] - a.observed)[f & pick]
            if len(e):
                print(f"    {name:34s} {k:20s} n {len(e):3d} bias {e.mean():+.2f} RMSE {np.sqrt((e ** 2).mean()):.2f}")
    if n == "Carrollton":
        print(a[a.lead.isin([6])][["time", "lead", "observed", "map_own_offset", "map_offset_between", "straight_line", "navd_BR", "navd_BC"]].round(2).to_string(index=False))
