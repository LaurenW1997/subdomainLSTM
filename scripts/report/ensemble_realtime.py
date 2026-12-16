"""Members of the 6 h ensemble in real time: the forecasts of forecast.py --future-products put together and scored against the readings.

Input : --forecasts DIR with <time>/forecast.csv (the forecast of the chain: HRRR as the forecast program fetches it) and
        <time>/forecast_<product>.csv (the same model and past inputs, wind and rain of the six target hours from the product);
        --levels PKL readings of every station that cover the valid hours; --common DIR of common.py (to_hourly)
Output in --out (new), same files as ensemble_products.py so that ensemble_products_figs.py draws them:
  forecasts.npz    members (the forecast of the chain, the products, their mean), storm (--name), station, origin, observed [n, 6], forecast [member, n, 6] (m)
  stations.csv, per_station.csv (RMSE at 1, 3, 6 h per member, spread of the 6 h forecast between the products), summary.csv (mean and
  median over the stations of the RMSE per member, per domain and for all stations)
Usage (sv7): python ensemble_realtime.py --forecasts OUT/forecasts --products HRRR RAP GFS --levels PKL --run RUNS/v15r_mean5 --common REPO/scripts/data --name December2026 --out OUT/station_scores
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--forecasts", required=True); ap.add_argument("--products", nargs="+", required=True); ap.add_argument("--levels", required=True); ap.add_argument("--run", required=True)
    ap.add_argument("--common", required=True); ap.add_argument("--name", required=True); ap.add_argument("--out", required=True); ap.add_argument("--min-forecasts", type=int, default=48)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; sys.path.insert(0, a.common)
    from common import to_hourly  # noqa: E402
    st = pd.read_csv(Path(a.run) / "stations.csv", dtype={"station_id": str}).reset_index(drop=True); g = pd.read_csv(REPO / "config" / "station_groups.csv", dtype={"station_id": str})
    st["type"] = st.merge(g[["source", "station_id", "type"]], on=["source", "station_id"], how="left")["type"].to_numpy(); row = {(s, i): k for k, (s, i) in enumerate(zip(st.source, st.station_id))}
    obs_h = {k: to_hourly(s) for k, s in pd.read_pickle(a.levels).items() if k in row}
    members = ["forecast of the chain"] + a.products + [f"mean of {', '.join(a.products)}"]; M = len(members); files = ["forecast.csv"] + [f"forecast_{p}.csv" for p in a.products]
    tags = sorted(p.name for p in Path(a.forecasts).iterdir() if all((p / f).exists() for f in files)); print(len(tags), "forecast times", tags[0], "to", tags[-1], flush=True)
    S, T0, OB, FC = [], [], [], []; cols = [f"fcst_{h}h_m" for h in range(1, 7)]
    for tag in tags:
        d = [pd.read_csv(Path(a.forecasts) / tag / f, dtype={"station_id": str}) for f in files]; t0 = pd.Timestamp(d[0].cycle_utc.iloc[0]); valid = [t0 + pd.Timedelta(hours=h) for h in range(1, 7)]
        ok = (d[0].status == "ok").to_numpy(); keys = list(zip(d[0].source, d[0].station_id))
        for x in d[1:]:
            assert list(zip(x.source, x.station_id)) == keys
        f = np.full((M, int(ok.sum()), 6), np.nan, np.float32)
        for k, x in enumerate(d):
            f[k] = x.loc[ok, cols].to_numpy(np.float32)
        f[-1] = f[1:-1].mean(0)      # the mean needs every product (NaN otherwise)
        o = np.stack([obs_h[k].reindex(valid).to_numpy(np.float32) if k in obs_h else np.full(6, np.nan, np.float32) for k, q in zip(keys, ok) if q])
        S.append(np.array([row[k] for k, q in zip(keys, ok) if q])); T0.append(np.full(int(ok.sum()), str(t0)[:13])); OB.append(o); FC.append(f)
    S, T0, obs, fc = np.concatenate(S), np.concatenate(T0), np.concatenate(OB), np.concatenate(FC, 1); W = np.full(len(S), a.name); out.mkdir(parents=True)
    np.savez_compressed(out / "forecasts.npz", members=np.array(members), storm=W, station=S, origin=T0, observed=obs, forecast=fc)
    st[["source", "station_id", "lat", "lon", "domains", "type", "std_m"]].to_csv(out / "stations.csv", index=True, index_label="row")
    rows = []; K = slice(1, M - 1); rm = lambda e: 100 * float(np.sqrt(np.nanmean(e ** 2)))      # noqa: E731
    for s in np.unique(S):
        m = (S == s) & np.isfinite(fc).all((0, 2)); ok = np.isfinite(obs[m]).all(1)
        if ok.sum() < a.min_forecasts:
            continue
        f, o = fc[:, m][:, ok], obs[m][ok]
        r = {"storm": a.name, "source": st.source[s], "station_id": str(st.station_id[s]), "name": st["name"][s], "domains": st.domains[s], "lat": st.lat[s], "lon": st.lon[s], "type": st.type[s], "n": int(ok.sum()), "observed_range_m": float(o[:, 5].max() - o[:, 5].min())}
        for k, mname in enumerate(members):
            for h in (1, 3, 6):
                r[f"rmse_{h}h_cm | {mname}"] = rm(f[k, :, h - 1] - o[:, h - 1])
        sp = f[K, :, 5].max(0) - f[K, :, 5].min(0); r["spread_6h_mean_cm"] = 100 * float(sp.mean()); r["spread_6h_largest_cm"] = 100 * float(sp.max())
        r["observed_inside_the_range_of_the_products_6h_share"] = float(((o[:, 5] >= f[K, :, 5].min(0)) & (o[:, 5] <= f[K, :, 5].max(0))).mean()); rows.append(r)
    Pt = pd.DataFrame(rows); Pt.to_csv(out / "per_station.csv", index=False); summ = []
    for dom in ["all stations", "Louisiana100m", "Galveston100m", "Texas100m"]:
        q = Pt if dom == "all stations" else Pt[Pt.domains.str.contains(dom)]
        for mname in members:
            summ.append({"storm": a.name, "stations_of": dom, "stations": len(q), "member": mname, **{f"rmse_{h}h_cm_{w}_of_the_stations": getattr(q[f"rmse_{h}h_cm | {mname}"], w)() for h in (1, 3, 6) for w in ("mean", "median")}})
        summ[-1].update({"spread_6h_mean_cm_mean_of_the_stations": q.spread_6h_mean_cm.mean(), "spread_6h_mean_cm_median_of_the_stations": q.spread_6h_mean_cm.median(), "spread_6h_largest_cm_mean_of_the_stations": q.spread_6h_largest_cm.mean(),
                         "spread_6h_largest_cm_median_of_the_stations": q.spread_6h_largest_cm.median(), "stations_with_largest_spread_above_10cm": int((q.spread_6h_largest_cm > 10).sum()), "stations_with_largest_spread_above_50cm": int((q.spread_6h_largest_cm > 50).sum())})
    Sm = pd.DataFrame(summ); Sm.round(2).to_csv(out / "summary.csv", index=False); pd.set_option("display.width", 320); print(Sm.round(2).to_string(index=False))
    print(Pt.groupby("type")[["spread_6h_mean_cm", "spread_6h_largest_cm"]].agg(["mean", "median", "size"]).round(2).to_string()); print("->", out)


if __name__ == "__main__":
    main()
