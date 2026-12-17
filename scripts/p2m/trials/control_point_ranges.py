"""Lowest and highest level at every control point in each run of a sums folder (the inputs the mapping model is trained on).

Reads sums/sums_<run>.npz (X [hours, control points], relative to the reference level) and, where there is one,
hours/hours_<run>.npy (the hours used). Prints a csv: run, control point, hours, lowest, highest. Writes nothing.
Usage : python control_point_ranges.py --folder runs_and_series --runs NAME ...
"""
import argparse
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("--folder", required=True); ap.add_argument("--runs", nargs="+", required=True); a = ap.parse_args(); F = Path(a.folder)
print("run,control_point,hours,lowest_m,highest_m")
for r in a.runs:
    X = np.load(F / "sums" / f"sums_{r}.npz")["X"]; h = F / "hours" / f"hours_{r}.npy"
    if h.exists():
        k = np.load(h); X = X[k] if k.dtype == bool or k.max() < len(X) else X
    for j in range(X.shape[1]):
        print(f"{r},{j},{len(X)},{np.nanmin(X[:, j]):.3f},{np.nanmax(X[:, j]):.3f}")
