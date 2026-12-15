"""Flood map, Galveston100m: the input series of the mapping model for a packed run.

  model      water level of the run itself at the cells of the control points (what the mapping model was fitted on)
  observed   observed level (NAVD88) + offset of the control point; the offset is the mean of model minus observed within five
             days of the landfall of the training run (best_bias_m of controls_used.csv), so it is known before the storm tested.
             Hours without an observation are filled by linear interpolation in time (their number is printed and written).
             For a control point with bed_level_m (control_cells_added.py) the input is not allowed below that level.
Input : --controls DIR (controls.npz, controls_used.csv), --run
Output: --out NPZ (new): model, observed [hours of the run, control points], times, observed_missing_hours [control points]
Usage : python inputs_packed.py --controls DIR --run Nicholas --out FILE
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--controls", required=True); ap.add_argument("--run", required=True); ap.add_argument("--out", required=True); a = ap.parse_args(); assert not Path(a.out).exists()
c = np.load(Path(a.controls) / "controls.npz"); U = pd.read_csv(Path(a.controls) / "controls_used.csv", dtype={"station_id": str}); assert list(U.station_id) == list(c["station_id"])
m = c[f"model_{a.run}"].astype(np.float64); o = c[f"observed_{a.run}"].astype(np.float64) + U.best_bias_m.to_numpy()[None, :]; miss = (~np.isfinite(o)).sum(0); t = np.arange(len(o)); x = o.copy()
for k in range(o.shape[1]):
    ok = np.isfinite(o[:, k]); assert ok.sum() >= 24, f"{U.station_id[k]} has no observations in {a.run}"; x[:, k] = np.interp(t, t[ok], o[ok, k])
if "bed_level_m" in U:                                                  # a control point on a cell that falls dry: the level of the cell cannot be below its bed
    bed = U.bed_level_m.to_numpy(float); x = np.where(np.isfinite(bed)[None, :], np.maximum(x, np.nan_to_num(bed, nan=-1e9)[None, :]), x)
np.savez_compressed(a.out, model=m, observed=x, times=c[f"times_{a.run}"], observed_missing_hours=miss, station_id=c["station_id"])
d = x - m; U["missing_hours"] = miss; U["observed_plus_offset_minus_model_mean_m"] = d.mean(0); U["rmse_m"] = np.sqrt((d ** 2).mean(0)); pd.set_option("display.width", 200)
print(f"{a.run}: {len(m)} hours, {m.shape[1]} control points; observed + offset against the model of the run, all hours:"); print(U[["station_id", "name", "missing_hours", "observed_plus_offset_minus_model_mean_m", "rmse_m"]].round(3).to_string()); print("->", a.out)
