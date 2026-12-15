"""Uncertainty of the 6 h water-level forecast to the rainfall forecast: the rain of the next 6 h multiplied by factors.

The model and all other inputs stay as they are (past water level, past rain, wind, discharge); only the forecast rain of the
6 target hours (the product the model was trained with, e.g. HRRR) is multiplied by each of --factors. Hurricane periods and
stations as eval_storm_station.py (Beryl: Texas and Galveston domains; Francine: Louisiana domain; stations with real-time
data), a forecast from every hour.
Output in --out (new):
  forecasts.npz    factors, storm, station (row of stations.csv), origin (time of the forecast), observed [n, 6] and
                   forecast [factor, n, 6] (m), rain_6h_mm [n] (the rain fed with factor 1)
  stations.csv     the stations (source, station_id, lat, lon, domains, type)
  per_station.csv  per storm and station: RMSE at 1, 3, 6 h for every factor, mean and largest difference of the 6 h forecast
                   from factor 1, peak of the 6 h forecast for every factor
Usage (sv7, CPU): python rain_perturbation.py --run RUNS/v15r_mean5 --dataset DATA/dataset_v6 --out DIR
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "train"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data import HORIZON, to_torch  # noqa: E402
from eval_stale_origin import STORMS  # noqa: E402
from station_compare import load  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--run", required=True); ap.add_argument("--dataset", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--factors", type=float, nargs="+", default=[0.8, 0.9, 1.0, 1.1, 1.2]); ap.add_argument("--batch", type=int, default=4096); ap.add_argument("--threads", type=int, default=16)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; assert 1.0 in a.factors; out.mkdir(parents=True)
    device = torch.device("cpu"); torch.set_num_threads(a.threads); sm, model = load(Path(a.run), Path(a.dataset), device); assert sm.use_future_rain, "the model takes no future rain"
    st = sm.stations.reset_index(drop=True); g = pd.read_csv(REPO / "config" / "station_groups.csv", dtype={"station_id": str})
    st["type"] = st[["source", "station_id"]].astype(str).merge(g[["source", "station_id", "type"]], on=["source", "station_id"], how="left").type.fillna("other").to_numpy()
    oper = np.where((st.source != "CRMS").to_numpy())[0]; dom = st.domains.astype(str).to_numpy(); S, T0, W = [], [], []
    for name, d0, d1, doms in STORMS:
        i0, i1 = np.searchsorted(sm.time.values, np.datetime64(d0)), np.searchsorted(sm.time.values, np.datetime64(d1))
        for s in oper:
            if any(x in dom[s] for x in doms):
                t = np.arange(i0, i1); t = t[sm.mask[s, t]]; S.append(np.full(len(t), s)); T0.append(t); W.append(np.full(len(t), name))
    S, T0, W = np.concatenate(S), np.concatenate(T0), np.concatenate(W); std, mean = st.std_m.to_numpy(np.float32), st.mean_m.to_numpy(np.float32)
    base = sm.fut_mm.copy(); F = len(a.factors); fc = np.zeros((F, len(S), HORIZON), np.float32); obs = np.full((len(S), HORIZON), np.nan, np.float32)
    idx_out = T0[:, None] + np.arange(1, HORIZON + 1)[None, :]; rain6 = base[S[:, None], idx_out].sum(1)
    with torch.no_grad():
        for k, fac in enumerate(a.factors):
            sm.fut_mm = base * np.float32(fac)
            for i in range(0, len(S), a.batch):
                feats, fut, s, y, ym = sm.window(S[i:i + a.batch], T0[i:i + a.batch]); f, fu, sx, _, _ = to_torch((feats, fut, s, y, ym), device)
                fc[k, i:i + a.batch] = model(f, sx, fu).cpu().numpy() * std[s][:, None] + mean[s][:, None]
                if k == 0:
                    obs[i:i + a.batch] = np.where(ym, y * std[s][:, None] + mean[s][:, None], np.nan)
            print(f"factor {fac}: {len(S)} forecasts done", flush=True)
    sm.fut_mm = base; one = a.factors.index(1.0)
    np.savez_compressed(out / "forecasts.npz", factors=np.array(a.factors), storm=W, station=S, origin=sm.time.values[T0].astype("datetime64[h]").astype(str), observed=obs, forecast=fc, rain_6h_mm=rain6)
    st[["source", "station_id", "lat", "lon", "domains", "type", "std_m"]].to_csv(out / "stations.csv", index=True, index_label="row"); rows = []
    for name in np.unique(W):
        for s in np.unique(S[W == name]):
            m = (S == s) & (W == name); ok = np.isfinite(obs[m, 5]); r = {"storm": name, "source": st.source[s], "station_id": str(st.station_id[s]), "lat": st.lat[s], "lon": st.lon[s], "type": st.type[s], "n": int(ok.sum())}
            if r["n"] < 48:
                continue
            r["observed_range_m"] = float(np.nanmax(obs[m, 5]) - np.nanmin(obs[m, 5])); r["rain_6h_mm_mean"] = float(rain6[m].mean()); r["rain_6h_mm_max"] = float(rain6[m].max())
            for k, fac in enumerate(a.factors):
                for h in (1, 3, 6):
                    e = fc[k, m, h - 1] - obs[m, h - 1]; r[f"rmse_{h}h_cm | x{fac}"] = 100 * float(np.sqrt(np.nanmean(e ** 2)))
                d = fc[k, m, 5] - fc[one, m, 5]; r[f"difference_6h_mean_abs_cm | x{fac}"] = 100 * float(np.abs(d).mean()); r[f"difference_6h_largest_cm | x{fac}"] = 100 * float(d[np.abs(d).argmax()]); r[f"peak_6h_m | x{fac}"] = float(fc[k, m, 5].max())
            r["spread_6h_largest_cm"] = 100 * float((fc[:, m, 5].max(0) - fc[:, m, 5].min(0)).max()); r["spread_6h_mean_cm"] = 100 * float((fc[:, m, 5].max(0) - fc[:, m, 5].min(0)).mean()); rows.append(r)
    P = pd.DataFrame(rows); P.to_csv(out / "per_station.csv", index=False); pd.set_option("display.width", 220)
    for name in P.storm.unique():
        q = P[P.storm == name]; print(f"{name}: {len(q)} stations; pooled over stations (median): " + ", ".join(f"x{fac} 6 h RMSE {q[f'rmse_6h_cm | x{fac}'].median():.2f} cm" for fac in a.factors))
        print(f"  spread of the 6 h forecast between the factors: median over stations of the mean {q.spread_6h_mean_cm.median():.2f} cm, of the largest {q.spread_6h_largest_cm.median():.1f} cm; stations with a largest spread above 10 cm: {(q.spread_6h_largest_cm > 10).sum()}, above 50 cm: {(q.spread_6h_largest_cm > 50).sum()}")
        print(q.groupby("type")[["spread_6h_mean_cm", "spread_6h_largest_cm"]].median().round(2).to_string())
    print("->", out)


if __name__ == "__main__":
    main()
