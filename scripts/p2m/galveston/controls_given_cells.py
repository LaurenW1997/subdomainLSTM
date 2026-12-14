"""Flood map, Galveston100m: control-point series for a given list of cells (e.g. the eight control points of Bao et al. 2025).

The series are cut from the windows around the gauges that pack_shared_run.py stored (info_<run>.npz), so no run is read again;
a cell must lie within the radius of those windows. The offset of a control point (best_bias_m) is the mean of model minus
observed within --days days of the landfall of --run, as in control_cells_packed.py.
Input : --runs DIR, --obs NPZ (observations_of_the_runs.py), --cells CSV (source, station_id, name, lat, lon, to_navd88_add_m, best_j, best_i)
Output: --out DIR (new): controls.npz, controls_used.csv in the layout of control_cells_packed.py, and prediction area: with
        --area-txt FILE (text: i j ... one-based, one header line) area.npz (area [y, x])
Usage : python controls_given_cells.py --runs DIR --obs FILE --cells FILE --out DIR
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--obs", required=True); ap.add_argument("--cells", required=True); ap.add_argument("--out", required=True); ap.add_argument("--area-txt")
ap.add_argument("--run", default="Harvey"); ap.add_argument("--landfall", default="2017-08-26 03:00"); ap.add_argument("--other-runs", nargs="*", default=["Nicholas"]); ap.add_argument("--days", type=float, default=5)
a = ap.parse_args(); out = Path(a.out); assert not out.exists(); out.mkdir(parents=True); R = Path(a.runs); U = pd.read_csv(a.cells, dtype={"station_id": str}).sort_values("station_id").reset_index(drop=True)
z = np.load(a.obs); okey = {(s, i): k for k, (s, i) in enumerate(zip(z["source"], z["station_id"]))}; o = {"station_id": U.station_id.to_numpy(str), "source": U.source.to_numpy(str), "best_j": U.best_j.to_numpy(int), "best_i": U.best_i.to_numpy(int)}
for r in [a.run] + a.other_runs:
    f = np.load(R / f"info_{r}.npz"); rad = int(f["radius"]); sid = {(s, i): k for k, (s, i) in enumerate(zip(f["source"], f["station_id"]))}; W = f["window"]; H = f["window_h"]; x = np.empty((W.shape[0], len(U)), np.float32)
    for n, q in enumerate(U.itertuples()):
        k = sid[(q.source, q.station_id)]; dj, di = q.best_j - int(f["j_eta"][k]), q.best_i - int(f["i_xi"][k]); assert abs(dj) <= rad and abs(di) <= rad, f"{q.station_id}: cell outside the stored window"
        x[:, n] = W[:, k, rad + dj, rad + di] - H[k, rad + dj, rad + di]
    o[f"model_{r}"] = x; o[f"times_{r}"] = f["times"]; o[f"observed_{r}"] = np.stack([z[f"obs_{r}"][okey[(s, i)]] for s, i in zip(U.source, U.station_id)], 1) + U.to_navd88_add_m.fillna(0).to_numpy(np.float32)[None, :]
t = pd.DatetimeIndex(pd.to_datetime(o[f"times_{a.run}"])); w = np.abs((t - pd.Timestamp(a.landfall)) / pd.Timedelta(hours=1)) <= a.days * 24; d = o[f"model_{a.run}"][w] - o[f"observed_{a.run}"][w]
U["best_bias_m"] = np.nanmean(d, 0); U["obs_hours"] = np.isfinite(d).sum(0); U["used"] = True; U.to_csv(out / "controls_used.csv", index=False); np.savez_compressed(out / "controls.npz", **o)
if a.area_txt:
    g = np.load(R / "grid.npz"); area = np.zeros(g["h"].shape, bool); ij = np.genfromtxt(a.area_txt, skip_header=1)[:, :2].astype(int); area[ij[:, 1] - 1, ij[:, 0] - 1] = True; np.savez_compressed(out / "area.npz", area=area)
    print(f"prediction area: {int(area.sum())} cells ({area.sum() / 100:.0f} km2), of them ocean-model cells {int((area & (g['mask_rho'] == 1)).sum())}; i {ij[:, 0].min()}-{ij[:, 0].max()}, j {ij[:, 1].min()}-{ij[:, 1].max()}")
pd.set_option("display.width", 200); print(U[["station_id", "name", "best_j", "best_i", "obs_hours", "best_bias_m"]].round(2).to_string()); print("->", out)
