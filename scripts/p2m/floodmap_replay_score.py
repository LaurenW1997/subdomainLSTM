"""Flood map trial: the maps of replayed forecast times against the depth observed on the marsh (CRMS).

The marsh gauges are not real-time, so the depth of a map made now cannot be scored now. For forecast times in the years the
dataset covers, the program is replayed (floodmap_cycle.py --replay) and its maps are set against the observed depth:
observed level of the marsh gauge (dataset, NAVD88) minus its surveyed marsh surface, not below zero. At every gauge the map
depth is the median of the cells within --radius cells of it. Three depths are scored: the map (marsh level fitted on
observations near the gauges, mapping model elsewhere), the mapping model alone, and the fitted level of the gauge itself on
its surveyed marsh surface (the best the marsh half can do at a gauge).
Input : --maps DIR with <forecast time>/floodmap.nc and marsh_sites.csv, --dataset DIR, --marsh-model model.npz (sites, marsh surface)
Output: --out CSV (one line per forecast time, lead and kind of depth)
Usage : python floodmap_replay_score.py --maps DIR --dataset DIR --marsh-model FILE --out FILE
"""
from __future__ import annotations

import argparse
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

KINDS = {"depth": "map: marsh level fitted on observations near the gauges, mapping model elsewhere", "depth_mapping_model": "mapping model alone", "site": "fitted level of the gauge itself on its surveyed marsh surface"}


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("maps", "dataset", "marsh-model", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--radius", type=int, default=3); ap.add_argument("--leads", type=int, nargs="+", default=[0, 1, 3, 6]); ap.add_argument("--wet", type=float, default=0.05, help="a depth above this counts as water on the marsh (m)"); a = ap.parse_args()
    assert not Path(a.out).exists(), f"{a.out} exists"; ds = Path(a.dataset); m = np.load(a.marsh_model); site = list(m["site"]); surf = m["marsh_surface"]; slat, slon = m["lat"], m["lon"]
    st = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s, i) in enumerate(zip(st.source, st.station_id)) if s == "CRMS"}; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); rs = np.array([row[i] for i in site]); rows = []; near = None
    for d in sorted(p for p in Path(a.maps).iterdir() if (p / "floodmap.nc").exists()):
        nc = netCDF4.Dataset(d / "floodmap.nc"); lat, lon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); cycle = pd.Timestamp(nc.forecast_time_utc); ms = pd.read_csv(d / "marsh_sites.csv")
        if near is None:                                                  # the cells around every gauge
            R = a.radius; oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); k = np.hypot(oj, oi) <= R + 0.5; oj, oi = oj[k], oi[k]
            near = [(np.clip(int(np.abs(lat - y).argmin()) + oj, 0, len(lat) - 1), np.clip(int(np.abs(lon - x).argmin()) + oi, 0, len(lon) - 1)) for y, x in zip(slat, slon)]
        for L in a.leads:
            ti = tm.get_indexer([cycle + pd.Timedelta(hours=L)])[0]
            if ti < 0:
                continue
            obs = np.maximum(np.asarray(vals[rs, ti], np.float64) - surf, 0); g = ms[ms.lead_h == L].set_index("site").depth_on_the_marsh_m; P = {"site": np.array([g.get(s, np.nan) for s in site])}
            for v in ("depth", "depth_mapping_model"):
                f = np.ma.filled(nc[v][L], np.nan)
                with np.errstate(all="ignore"):
                    P[v] = np.array([np.nanmedian(f[j, i]) if np.isfinite(f[j, i]).any() else np.nan for j, i in near])
            q = np.isfinite(obs) & np.isfinite(P["depth"]) & np.isfinite(P["depth_mapping_model"]) & np.isfinite(P["site"])
            for v, name in KINDS.items():
                e = (P[v] - obs)[q]; rows.append({"forecast_time_utc": cycle, "lead_h": L, "depth_from": name, "marsh_gauges": int(q.sum()), "observed_median_depth_m": float(np.median(obs[q])), "observed_share_with_water": float((obs[q] > a.wet).mean()),
                                                 "map_median_depth_m": float(np.median(P[v][q])), "map_share_with_water": float((P[v][q] > a.wet).mean()), "mean_error_m": float(e.mean()), "rmse_m": float(np.sqrt((e ** 2).mean())),
                                                 "correlation": float(np.corrcoef(P[v][q], obs[q])[0, 1]) if q.sum() > 2 and np.std(P[v][q]) > 0 and np.std(obs[q]) > 0 else np.nan})
        nc.close()
    t = pd.DataFrame(rows); t.to_csv(a.out, index=False); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400); pd.set_option("display.max_colwidth", 46)
    print(t[t.lead_h == 6].round(2).to_string(index=False)); print("->", a.out)


if __name__ == "__main__":
    main()
