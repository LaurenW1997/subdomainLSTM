"""Flood map, members of the ensemble: the forecasts of the water-level model at a list of stations when the wind and rain of the
six target hours come from one atmospheric forecast product (HRRR, RAP, NAM or GFS; scripts/data/forecast_products.py).

Same file as forecast_inputs.py writes (so floodmap_cycle.py --replay reads it), for the hours of one storm of
forecast_products.py. The model and all past inputs are those of forecast_inputs.py; only the wind and the rain total of the
target hours are replaced.
Input : --repo DIR, --run DIR, --dataset DIR, --stations CSV (source, station_id), --product-file DIR/<product>_<storm>.npz
Output: --out NPZ: t0, observed_at_valid [T, 6, S], forecast [T, 6, S], valid, observed [T + 6, S], source, station_id, covered
Usage (sv7, CPU): python forecast_inputs_products.py --repo ../repo --run ../runs/v15r_mean5 --dataset ../data/dataset_v6 --stations FILE --product-file DIR/NAM_Francine.npz --out FILE
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True); ap.add_argument("--run", required=True); ap.add_argument("--dataset", required=True); ap.add_argument("--stations", required=True)
    ap.add_argument("--product-file", required=True); ap.add_argument("--out", required=True); ap.add_argument("--threads", type=int, default=16)
    a = ap.parse_args(); assert not Path(a.out).exists(), f"{a.out} exists"
    for d in ("train", "report"):
        sys.path.insert(0, str(Path(a.repo).resolve() / "scripts" / d))
    from data import HORIZON, WIND_SCALE, to_torch  # noqa: E402
    from station_compare import load  # noqa: E402

    torch.set_num_threads(a.threads); device = torch.device("cpu"); sm, model = load(Path(a.run), Path(a.dataset), device)
    assert sm.use_future_wind and sm.use_future_rain and sm.future_rain_form == "total" and sm.n_future == 2 * HORIZON + 1, "layout of the target-hour inputs is not wind (6 + 6) then one rain total"
    st = sm.stations.reset_index(drop=True); row = {(s, str(i)): k for k, (s, i) in enumerate(zip(st.source, st.station_id))}
    rs = pd.read_csv(Path(a.run) / "stations.csv", dtype={"station_id": str}); assert (rs.station_id.to_numpy() == st.station_id.astype(str).to_numpy()).all()
    z = np.load(a.product_file); org = pd.DatetimeIndex(z["origin"]); i0 = int(np.searchsorted(sm.time.values, np.datetime64(org[0]))); i1 = i0 + len(org); assert sm.time[i0] == org[0] and sm.time[i1 - 1] == org[-1]
    want = pd.read_csv(a.stations, dtype={"station_id": str})[["source", "station_id"]].drop_duplicates().reset_index(drop=True); t0 = np.arange(i0, i1); T, S = len(t0), len(want)
    F = np.full((T, HORIZON, S), np.nan, np.float32); O = np.full((T + HORIZON, S), np.nan, np.float32); cov = np.zeros(S, bool)
    ds = pd.read_csv(Path(a.dataset) / "stations.csv", dtype={"station_id": str}); vals = np.load(Path(a.dataset) / "values.npy", mmap_mode="r"); drow = {(s, str(i)): k for k, (s, i) in enumerate(zip(ds.source, ds.station_id))}
    with torch.no_grad():
        for k, r in enumerate(want.itertuples()):
            key = (r.source, r.station_id)
            if key in drow:
                O[:, k] = np.asarray(vals[drow[key], i0:i1 + HORIZON], np.float32)
            if key not in row:
                continue
            s = row[key]; cov[k] = True; ss = np.full(T, s); ok = sm.mask[s, t0].copy()
            u, v, rn = z["u"][:, s], z["v"][:, s], z["rain_6h_mm"][:, s]; ok &= np.isfinite(u).all(1) & np.isfinite(v).all(1) & np.isfinite(rn)
            if not ok.any():
                continue
            feats, fut, sx, y, ym = sm.window(ss[ok], t0[ok]); on = 0.0 if sm.wind_off[s] else 1.0
            fut[:, :HORIZON] = u[ok] / WIND_SCALE * on; fut[:, HORIZON:2 * HORIZON] = v[ok] / WIND_SCALE * on; fut[:, -1] = np.log1p(np.clip(rn[ok], 0, None))
            f, fu, sxx, _, _ = to_torch((feats, fut.astype(np.float32), sx, y, ym), device); F[ok, :, k] = model(f, sxx, fu).cpu().numpy() * float(st.std_m[s]) + float(st.mean_m[s])
    n_ok = np.isfinite(F[:, 0]).sum(0); print(f"{Path(a.product_file).name}: {S} stations asked, {int(cov.sum())} covered; {T} issue times {org[0]} .. {org[-1]}; issue times with a forecast per covered station: median {int(np.median(n_ok[cov]))}, fewest {int(n_ok[cov].min())}")
    for h in (1, 3, 6):
        e = F[:, h - 1] - O[np.arange(T) + h]; print(f"  lead {h} h: RMSE of the forecasts at the covered stations {100 * float(np.sqrt(np.nanmean(e[:, cov] ** 2))):.1f} cm")
    np.savez_compressed(a.out, t0=np.array(org.strftime("%Y-%m-%d %H:%M"), dtype=str), observed_at_valid=np.stack([O[np.arange(T) + h] for h in range(1, HORIZON + 1)], 1), valid=np.array(sm.time[i0:i1 + HORIZON].strftime("%Y-%m-%d %H:%M"), dtype=str),
                        forecast=F, observed=O, source=want.source.to_numpy(str), station_id=want.station_id.to_numpy(str), covered=cov)
    print("->", a.out)


if __name__ == "__main__":
    main()
