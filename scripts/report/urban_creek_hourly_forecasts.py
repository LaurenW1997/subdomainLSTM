"""Forecasts from every hour of the test period at the gauges of one kind (default: the urban creeks of Houston), kept whole.

For the diagnosis of the urban creeks: the tables of the earlier evaluations keep one RMSE per gauge; here every forecast
is kept (level in m, 1 to 6 h ahead) so that single events can be looked at: how much of a rise is forecast at each lead,
when the forecast peak comes, and station figures with one continuous line per lead.

Reads a run folder and a dataset exactly as eval_storm_station.py does (mean of best.pt and member_*.pt when present).
Output: one npz
    station_id, name, lat, lon  per gauge
    time                        hours of the period (datetime64[h])
    obs  (gauge, hour)          observed level, m, NaN where missing
    fc   (gauge, hour, 6)       forecast made AT that hour for 1..6 h ahead, m, NaN where no forecast was made
Note (as in 23_hurricane_station_compare.md): at forecast hours other than 00/06/12/18 UTC the rain of the next 6 h in the
dataset mixes HRRR cycles.

Usage (sv7, CPU):
  python urban_creek_hourly_forecasts.py --repo REPO --run v15r_mean5 --dataset DATA/dataset_v6 --out OUT.npz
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
    ap.add_argument("--repo", required=True, help="repository whose scripts, config and runs are read")
    ap.add_argument("--run", required=True); ap.add_argument("--dataset", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--type", default="urban creek (Houston)"); ap.add_argument("--start", default="2024-01-01T00"); ap.add_argument("--end", default="2025-12-31T17")
    ap.add_argument("--batch", type=int, default=4096); ap.add_argument("--threads", type=int, default=24)
    a = ap.parse_args()
    out = Path(a.out); assert not out.exists(), f"{out} exists; nothing is overwritten"
    repo = Path(a.repo)
    sys.path.insert(0, str(repo / "scripts" / "train")); sys.path.insert(0, str(repo / "scripts" / "report"))
    from data import HORIZON, to_torch  # noqa: E402
    from station_compare import load  # noqa: E402

    device = torch.device("cpu"); torch.set_num_threads(a.threads)
    sm, model = load(repo / "runs" / a.run, Path(a.dataset), device)
    st = sm.stations.reset_index(drop=True)
    g = pd.read_csv(repo / "config" / "station_groups.csv", dtype={"station_id": str})
    typ = st[["source", "station_id"]].astype(str).merge(g[["source", "station_id", "type"]], on=["source", "station_id"], how="left").type.fillna("other").to_numpy()
    sel = np.where(typ == a.type)[0]
    i0, i1 = np.searchsorted(sm.time.values, np.datetime64(a.start)), np.searchsorted(sm.time.values, np.datetime64(a.end)) + 1
    T = i1 - i0
    std, mean = st.std_m.to_numpy(np.float32), st.mean_m.to_numpy(np.float32)
    obs = np.full((len(sel), T + HORIZON), np.nan, np.float32); fc = np.full((len(sel), T, HORIZON), np.nan, np.float32)
    n = 0
    with torch.no_grad():
        for k, s in enumerate(sel):
            t = np.arange(i0, i1); t = t[sm.mask[s, t]]                 # forecast hours with an observation in hand
            for i in range(0, len(t), a.batch):
                t0 = t[i:i + a.batch]; sv = np.full(len(t0), s)
                feats, fut, sx, y, ym = sm.window(sv, t0)
                f, fu, sxx, _, _ = to_torch((feats, fut, sx, y, ym), device)
                p = model(f, sxx, fu).cpu().numpy() * std[s] + mean[s]
                fc[k, t0 - i0] = p
                yy = np.where(ym, y * std[s] + mean[s], np.nan)
                for h in range(HORIZON):
                    obs[k, t0 - i0 + h + 1] = np.where(np.isfinite(yy[:, h]), yy[:, h], obs[k, t0 - i0 + h + 1])
                n += len(t0)
            print(k + 1, "of", len(sel), st.station_id[s], st.name[s], len(t), "forecast hours", flush=True)
    time = sm.time.values[i0:i1 + HORIZON].astype("datetime64[h]")
    np.savez_compressed(out, station_id=st.station_id[sel].astype(str).to_numpy(), source=st.source[sel].astype(str).to_numpy(), name=st.name[sel].astype(str).to_numpy(),
                        lat=st.lat[sel].to_numpy(float), lon=st.lon[sel].to_numpy(float), std_m=std[sel], time=time, obs=obs, fc=fc,
                        run=a.run, dataset=str(a.dataset), kind=a.type)
    print(a.run, len(sel), "gauges;", n, "forecasts ->", out, flush=True)


if __name__ == "__main__":
    main()
