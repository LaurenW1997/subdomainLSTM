"""Atchafalaya floodway trial: fetch what floodway_trial.py needs from the user's folder on the server (read only).

Runs on the server with the script on standard input; an NPZ comes back on standard output, nothing is written there.
  box      the grid (depth of the bed h, ocean / land model), the cells with a mapping model, the leveed areas and three
           replayed maps (depth 6 h ahead, source) over the Atchafalaya basin, 29.45-30.40 N, 91.90-91.00 W
  gauges   the hourly records since 2016 of the gauges in and around the floodway, the stored hourly forecasts of 2024 and
           2025 where there are any (forecast_inputs.py), and the present map at the cells of the gauges at the replayed times
  present  what the map of the product gives at the cell of Chicot Pass for every hour of 2024 and 2025: the mapping model
           with the stored forecasts at its control points (level in NAVD88, +0.35 m as in the product, no filling of missing
           control points: an hour counts when the 8 control points of the cell all have a forecast), plus the fixed amount
           of the water block (water_tie_v2)
  maps DIR TIME ...  the same box cut out of the stored maps DIR/<TIME>/floodmap.nc: depth and water level 6 h ahead, source
Usage : ssh SERVER "cd /data/ywan245/subdomainLSTM && venv/bin/python - box" < floodway_trial_fetch.py > floodway_box.npz
"""
import io
import sys
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

R = Path("/data/ywan245/subdomainLSTM"); P = R / "p2m"; sys.path.insert(0, str(R / "floodmap_trial/code"))
from mapping_fit import grid  # noqa: E402

MODEL = P / "more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz"; MAPS = R / "floodmap_trial/replay_verified_22_times_ground_passing/maps"
G = {"Lake Pelba": "302020091435700", "Butte La Rose": "07381515", "Bayou Darby": "300507091355600", "Arm of Grand Lake": "300312091320000", "Buffalo Cove": "07381567", "Chicot Pass": "073815450", "Wax Lake Outlet": "07381590",
     "Morgan City": "07381600", "Murphy Lake": "073815963", "Middle Fork Bayou Long": "295447091191500", "Little Bayou Long": "295011091184300", "Baton Rouge": "07374000", "Bayou Sorrel": "07381450", "Belle River": "07381454"}
E = lambda *a: print(*a, file=sys.stderr)  # noqa: E731


def box() -> dict:
    h, roms, lat, lon = grid(P / "more_v1/runs"); j0, j1 = np.searchsorted(lat, [29.45, 30.40]); i0, i1 = np.searchsorted(lon, [-91.90, -91.00]); sl = (slice(j0, j1), slice(i0, i1))
    m = np.load(MODEL); has = np.zeros(h.shape, np.int8); has[m["jj"], m["ii"]] = m["model"]; lv = np.load(P / "levee_v1/leveed_area_mask.npz"); land = np.load(P / "fit_v3/eval_Exp1_fully_coupled.npz")["dmax_no_storm"] <= 0.1
    out = {"lat": lat[j0:j1], "lon": lon[i0:i1], "h": h[sl], "roms": roms[sl], "model": has[sl], "leveed": lv["mask"][sl], "land": land[sl], "j0": j0, "i0": i0}
    for t in ("20250607T05", "20240828T05", "20240911T18"):
        d = netCDF4.Dataset(MAPS / t / "floodmap.nc"); out[f"depth_{t}"] = np.ma.filled(d["depth"][6][sl], np.nan); out[f"source_{t}"] = np.asarray(d["source"][:][sl]); d.close()
    return out


def maps(folder, times) -> dict:
    h, roms, lat, lon = grid(P / "more_v1/runs"); j0, j1 = np.searchsorted(lat, [29.45, 30.40]); i0, i1 = np.searchsorted(lon, [-91.90, -91.00]); sl = (slice(j0, j1), slice(i0, i1))
    out = {"lat": lat[j0:j1], "lon": lon[i0:i1], "h": h[sl], "leveed": np.load(P / "levee_v1/leveed_area_mask.npz")["mask"][sl], "land": (np.load(P / "fit_v3/eval_Exp1_fully_coupled.npz")["dmax_no_storm"] <= 0.1)[sl], "j0": j0, "i0": i0}
    for t in times:
        d = netCDF4.Dataset(Path(folder) / t / "floodmap.nc"); out[f"depth_{t}"] = np.ma.filled(d["depth"][6][sl], np.nan); out[f"source_{t}"] = np.asarray(d["source"][:][sl])
        if "water_level" in d.variables:
            out[f"water_{t}"] = np.ma.filled(d["water_level"][6][sl], np.nan)
        d.close()
    return out


def gauges() -> dict:
    ds = R / "data/dataset_v6"; sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); i0 = int(np.searchsorted(tm, pd.Timestamp("2016-01-01")))
    row = {i: (int(r), la, lo) for s, i, r, la, lo in zip(sd.source, sd.station_id, sd.row, sd.lat, sd.lon) if s == "USGS"}
    out = {"names": np.array(list(G)), "ids": np.array(list(G.values())), "lat": np.array([row[i][1] for i in G.values()]), "lon": np.array([row[i][2] for i in G.values()]), "time": np.array(tm[i0:].strftime("%Y-%m-%d %H:%M")),
           "observed": np.stack([np.asarray(vals[row[i][0], i0:], np.float32) for i in G.values()], 1)}; fc = {}
    for f in ("fc_v3/test_years_other_gauges_hourly.npz", "fc_v4/test_years_marsh_fit_gauges_hourly.npz", "fc_v3/test_years_control_points_hourly.npz"):
        z = np.load(P / f, allow_pickle=True); st = [str(x) for x in z["station_id"]]; out["t0"] = z["t0"]
        for n, i in G.items():
            if i in st and n not in fc:
                fc[n] = (z["forecast"][:, :, st.index(i)], z["observed_at_valid"][:, :, st.index(i)])
    E("forecasts stored for", list(fc), "| not stored:", [n for n in G if n not in fc]); out["fc_names"] = np.array(list(fc)); out["forecast"] = np.stack([fc[n][0] for n in fc], 2); out["fc_observed_at_valid"] = np.stack([fc[n][1] for n in fc], 2)
    h, roms, lat, lon = grid(P / "more_v1/runs"); jj = np.array([int(np.argmin(np.abs(lat - a))) for a in out["lat"]]); ii = np.array([int(np.argmin(np.abs(lon - o))) for o in out["lon"]]); out["ground_cell"] = -h[jj, ii]
    times = sorted(p.name for p in MAPS.iterdir() if (p / "floodmap.nc").exists()); D = []
    for t in times:
        d = netCDF4.Dataset(MAPS / t / "floodmap.nc"); D.append(np.stack([np.ma.filled(d["depth"][L, jj.min():jj.max() + 1, ii.min():ii.max() + 1], np.nan)[jj - jj.min(), ii - ii.min()] for L in range(7)]))
        src = np.asarray(d["source"][jj.min():jj.max() + 1, ii.min():ii.max() + 1])[jj - jj.min(), ii - ii.min()]; d.close()
    out["map_times"] = np.array(times); out["map_depth"] = np.stack(D); out["map_source"] = src
    return out


def present() -> dict:
    from p2m_paper import predict
    m = np.load(MODEL); model = {k: m[k] for k in m.files}; h, roms, lat, lon = grid(P / "more_v1/runs"); idx = np.full(h.shape, -1, np.int64); idx[model["jj"], model["ii"]] = np.arange(len(model["jj"]))
    cj, ci = 1276, 2566; k = int(idx[cj, ci]); assert model["model"][k] == 1; sums = P / "more_v1/sums"; c = pd.read_csv(sums / "controls_used.csv", dtype={"station_id": str}); used = c.used.to_numpy(bool); assert (used == model["used"]).all()
    xref = np.load(sums / "xref.npy"); keys = [(r.source, r.station_id) for r in c.itertuples()]; tab = pd.read_csv(R / "repo/config/operational_stations_grid_datum.csv", dtype=str, keep_default_na=False); tab = tab[tab.domain == "Louisiana100m_full"]
    add = {(r.source, r.station_id): float(r.to_navd88_add_m) for r in tab.itertuples() if r.to_navd88_add_m != ""}; of = pd.read_csv(P / "obs_v3/stations.csv", dtype={"station_id": str}); off_of = {(r.source, r.station_id): float(r.offset_m) for r in of.itertuples()}
    off = np.array([off_of.get(q, np.nan) for q in keys]); z = np.load(P / "fc_v3/test_years_control_points_hourly.npz"); col = {(s, i): n for n, (s, i) in enumerate(zip(z["source"], z["station_id"]))}; cc = np.array([col.get(q, -1) for q in keys])
    F = z["forecast"]; T = F.shape[0]; mine = np.where(used)[0][model["cols"][k]]; E("the 8 control points of the cell:", [c.name[s][:30] for s in mine]); wz = np.load(P / "water_tie_v2/added_to_the_water_blocks.npz"); added = float(wz["added_m"][list(wz["block"]).index(439904)])
    out = np.full((T, 6), np.nan, np.float32)
    for L in range(6):
        lev = np.full((T, len(keys)), np.nan); ok = cc >= 0; lev[:, ok] = F[:, L, cc[ok]]; x = lev + np.array([add.get(q, 0.0) for q in keys])[None, :] + off[None, :] - xref[None, :] + 0.35
        good = np.isfinite(x[:, mine]).all(1); d = predict(model, np.where(np.isfinite(x), x, 0.0)[:, used], np.array([k]))[:, 0]; out[:, L] = np.where(good, d - h[cj, ci] + added, np.nan)
    E("hours with all 8 inputs per lead", np.isfinite(out).sum(0).tolist(), "of", T, "; added by the tie", added)
    return {"t0": z["t0"], "level": out, "added": added}


if __name__ == "__main__":
    b = io.BytesIO(); np.savez_compressed(b, **(maps(sys.argv[2], sys.argv[3:]) if sys.argv[1] == "maps" else {"box": box, "gauges": gauges, "present": present}[sys.argv[1]]())); sys.stdout.buffer.write(b.getvalue())
