"""Members of the 6 h ensemble from several atmospheric forecast products.

One model (the mean of the five seeds), one set of past inputs; a member differs only in where the wind and the rain of the six
target hours come from: HRRR, RAP, NAM or GFS (data/forecast_products.py). Next to them the forecast with the inputs of the test so
far (target-hour wind from the reanalysis, rain from HRRR) and the mean of the product members. Hurricane periods and stations as
eval_storm_station.py, a forecast from every hour.
Output in --out (new):
  forecasts.npz    members, storm, station, origin, observed [n, 6], forecast [member, n, 6] (m)
  per_station.csv  per storm and station: RMSE at 1, 3, 6 h per member, mean and largest spread of the 6 h forecast between the products
  inputs.csv       per storm and product: the rain and wind that were fed, against the observed rain and the reanalysis wind
  summary.csv      per storm and member: RMSE over all forecasts at 1, 3, 6 h and the median over the stations at 6 h
Usage (sv7, CPU): python ensemble_products.py --run RUNS/v15r_mean5 --dataset DATA/dataset_v6 --products-dir DIR --out DIR2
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
from data import HORIZON, WIND_SCALE, to_torch  # noqa: E402
from eval_stale_origin import STORMS  # noqa: E402
from station_compare import load  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
REF = "reanalysis wind, HRRR rain"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--run", required=True); ap.add_argument("--dataset", required=True); ap.add_argument("--products-dir", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--products", nargs="+", default=["HRRR", "RAP", "NAM", "GFS"]); ap.add_argument("--batch", type=int, default=4096); ap.add_argument("--threads", type=int, default=32)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); PD = Path(a.products_dir)
    device = torch.device("cpu"); torch.set_num_threads(a.threads); sm, model = load(Path(a.run), Path(a.dataset), device)
    assert sm.use_future_wind and sm.use_future_rain and sm.future_rain_form == "total" and sm.n_future == 2 * HORIZON + 1, "layout of the target-hour inputs is not wind (6 + 6) then one rain total"
    st = sm.stations.reset_index(drop=True); rs = pd.read_csv(Path(a.run) / "stations.csv", dtype={"station_id": str}); assert (rs.station_id.to_numpy() == st.station_id.astype(str).to_numpy()).all()
    g = pd.read_csv(REPO / "config" / "station_groups.csv", dtype={"station_id": str})
    st["type"] = st[["source", "station_id"]].astype(str).merge(g[["source", "station_id", "type"]], on=["source", "station_id"], how="left").type.fillna("other").to_numpy()
    oper = np.where((st.source != "CRMS").to_numpy())[0]; dom = st.domains.astype(str).to_numpy(); std, mean = st.std_m.to_numpy(np.float32), st.mean_m.to_numpy(np.float32)
    members = [REF] + a.products + [f"mean of {', '.join(a.products)}"]; M = len(members); Sx, Tx, Wx, OBS, FC, rows_in = [], [], [], [], [], []
    for name, d0, d1, doms in STORMS:
        i0, i1 = np.searchsorted(sm.time.values, np.datetime64(d0)), np.searchsorted(sm.time.values, np.datetime64(d1)); S, T0 = [], []
        for s in oper:
            if any(x in dom[s] for x in doms):
                t = np.arange(i0, i1); t = t[sm.mask[s, t]]; S.append(np.full(len(t), s)); T0.append(t)
        S, T0 = np.concatenate(S), np.concatenate(T0); prod = {}
        for p in a.products:
            z = np.load(PD / f"{p}_{name}.npz"); assert pd.Timestamp(str(z["origin"][0])) == pd.Timestamp(d0) and len(z["origin"]) == i1 - i0; prod[p] = z
        fc = np.full((M, len(S), HORIZON), np.nan, np.float32); obs = np.full((len(S), HORIZON), np.nan, np.float32); fed = {p: [] for p in a.products}; base = []
        with torch.no_grad():
            for i in range(0, len(S), a.batch):
                s, t0 = S[i:i + a.batch], T0[i:i + a.batch]; feats, fut, s, y, ym = sm.window(s, t0); sc, off = std[s][:, None], mean[s][:, None]
                f, fu, sx, _, _ = to_torch((feats, fut, s, y, ym), device); fc[0, i:i + a.batch] = model(f, sx, fu).cpu().numpy() * sc + off; obs[i:i + a.batch] = np.where(ym, y * sc + off, np.nan)
                idx_out = t0[:, None] + np.arange(1, HORIZON + 1)[None, :]
                base.append(np.column_stack([np.expm1(sm.rain[s[:, None], idx_out]).sum(1), np.expm1(fut[:, -1]), np.hypot(fut[:, :HORIZON], fut[:, HORIZON:2 * HORIZON]).mean(1) * WIND_SCALE]))
                for k, p in enumerate(a.products):
                    z = prod[p]; j = t0 - i0; u, v, r = z["u"][j, s], z["v"][j, s], z["rain_6h_mm"][j, s]; ok = np.isfinite(u).all(1) & np.isfinite(v).all(1) & np.isfinite(r)
                    f2 = fut.copy(); on = (~sm.wind_off[s])[:, None]
                    f2[:, :HORIZON] = np.nan_to_num(u) / WIND_SCALE * on; f2[:, HORIZON:2 * HORIZON] = np.nan_to_num(v) / WIND_SCALE * on; f2[:, -1] = np.log1p(np.nan_to_num(np.clip(r, 0, None)))
                    q = model(f, sx, torch.from_numpy(f2.astype(np.float32)).to(device)).cpu().numpy() * sc + off; q[~ok] = np.nan; fc[1 + k, i:i + a.batch] = q
                    du = np.hypot(np.nan_to_num(u) / WIND_SCALE * on - fut[:, :HORIZON], np.nan_to_num(v) / WIND_SCALE * on - fut[:, HORIZON:2 * HORIZON]).mean(1) * WIND_SCALE
                    fed[p].append(np.column_stack([np.where(ok, r, np.nan), np.where(ok, np.hypot(u, v).mean(1), np.nan), np.where(ok & on[:, 0], du, np.nan)]))
        fc[-1] = fc[1:-1].mean(0); base = np.concatenate(base)      # the mean needs every product (NaN otherwise)
        for p in a.products:
            x = np.concatenate(fed[p]); wet = (base[:, 0] > 10) | (x[:, 0] > 10)
            rows_in.append({"storm": name, "product": p, "forecasts": len(S), "forecasts_without_this_product": int(np.isnan(x[:, 0]).sum()), "rain_6h_mm_mean": np.nanmean(x[:, 0]), "rain_6h_mm_mean_observed": base[:, 0].mean(),
                            "rain_6h_mm_mean_hrrr_of_the_test": base[:, 1].mean(), "rain_6h_rmse_against_observed_mm": float(np.sqrt(np.nanmean((x[:, 0] - base[:, 0]) ** 2))),
                            "rain_6h_rmse_against_observed_mm_where_more_than_10_mm": float(np.sqrt(np.nanmean((x[wet, 0] - base[wet, 0]) ** 2))), "wind_speed_mean_m_s": np.nanmean(x[:, 1]),
                            "wind_speed_mean_reanalysis_m_s": base[:, 2].mean(), "wind_vector_difference_from_reanalysis_mean_m_s": np.nanmean(x[:, 2])})
        Sx.append(S); Tx.append(T0); Wx.append(np.full(len(S), name)); OBS.append(obs); FC.append(fc); print(name, len(S), "forecasts done", flush=True)
    S, T0, W, obs, fc = np.concatenate(Sx), np.concatenate(Tx), np.concatenate(Wx), np.concatenate(OBS), np.concatenate(FC, 1)
    np.savez_compressed(out / "forecasts.npz", members=np.array(members), storm=W, station=S, origin=sm.time.values[T0].astype("datetime64[h]").astype(str), observed=obs, forecast=fc)
    st[["source", "station_id", "lat", "lon", "domains", "type", "std_m"]].to_csv(out / "stations.csv", index=True, index_label="row"); pd.DataFrame(rows_in).round(3).to_csv(out / "inputs.csv", index=False)
    rows, summ = [], []; K = slice(1, M - 1)
    for name in pd.unique(W):
        w = W == name; all_ok = np.isfinite(fc[:, w]).all((0, 2))      # the same forecasts for every member
        for k, mname in enumerate(members):
            e = (fc[k, w] - obs[w])[all_ok]; summ.append({"storm": name, "member": mname, "forecasts": int(all_ok.sum()), **{f"rmse_{h}h_cm": 100 * float(np.sqrt(np.nanmean(e[:, h - 1] ** 2))) for h in (1, 3, 6)}})
        for s in np.unique(S[w]):
            m = w & (S == s) & np.isfinite(fc).all((0, 2)); ok = np.isfinite(obs[m, 5])
            if ok.sum() < 48:
                continue
            r = {"storm": name, "source": st.source[s], "station_id": str(st.station_id[s]), "lat": st.lat[s], "lon": st.lon[s], "type": st.type[s], "n": int(ok.sum()), "observed_range_m": float(np.nanmax(obs[m, 5]) - np.nanmin(obs[m, 5]))}
            for k, mname in enumerate(members):
                for h in (1, 3, 6):
                    r[f"rmse_{h}h_cm | {mname}"] = 100 * float(np.sqrt(np.nanmean((fc[k, m, h - 1] - obs[m, h - 1]) ** 2)))
            sp = fc[K, m, 5].max(0) - fc[K, m, 5].min(0); r["spread_6h_mean_cm"] = 100 * float(sp.mean()); r["spread_6h_largest_cm"] = 100 * float(sp.max())
            r["observed_inside_the_range_of_the_products_6h_share"] = float(((obs[m, 5] >= fc[K, m, 5].min(0)) & (obs[m, 5] <= fc[K, m, 5].max(0)))[ok].mean()); rows.append(r)
    Pt = pd.DataFrame(rows); Pt.to_csv(out / "per_station.csv", index=False); Sm = pd.DataFrame(summ)
    for name in Sm.storm.unique():
        q = Pt[Pt.storm == name]; Sm.loc[Sm.storm == name, "rmse_6h_cm_median_over_stations"] = [q[f"rmse_6h_cm | {m}"].median() for m in members]
    Sm.round(2).to_csv(out / "summary.csv", index=False); pd.set_option("display.width", 250); print(Sm.round(2).to_string(index=False)); print(pd.DataFrame(rows_in).round(2).T.to_string())
    for name in Pt.storm.unique():
        q = Pt[Pt.storm == name]
        print(f"{name}: {len(q)} stations; spread of the 6 h forecast between the products: median over stations of the mean {q.spread_6h_mean_cm.median():.2f} cm, of the largest {q.spread_6h_largest_cm.median():.1f} cm; largest above 10 cm at {(q.spread_6h_largest_cm > 10).sum()}, above 50 cm at {(q.spread_6h_largest_cm > 50).sum()} stations")
        print(q.groupby("type")[["spread_6h_mean_cm", "spread_6h_largest_cm"]].median().round(2).to_string())
    print("->", out)


if __name__ == "__main__":
    main()
