"""Two floodmap.nc files of the flood map trial compared variable by variable (read only).
  python - A/floodmap.nc B/floodmap.nc [label]     (through stdin on the server)
Prints, for every variable the two files share, the number of cells where only one has a value and the largest difference.
Used on 3 December 2026 to check the scheduled script with the jump check of the readings against the maps made by hand."""
import sys

import numpy as np
import xarray as xr

a = xr.open_dataset(sys.argv[1]); b = xr.open_dataset(sys.argv[2]); label = sys.argv[3] if len(sys.argv) > 3 else ""
same = True
for v in a.data_vars:
    if v not in b.data_vars or a[v].shape != b[v].shape:
        print(f"{label}: {v} is in one file only or has another shape"); same = False; continue
    x, y = a[v].values, b[v].values
    if x.dtype.kind not in "fiu":
        continue
    x = x.astype("float64"); y = y.astype("float64"); one = np.isnan(x) != np.isnan(y); d = np.abs(x - y); m = float(np.nanmax(d)) if np.isfinite(d).any() else 0.0
    if one.any() or m > 0:
        same = False
    print(f"{label}: {v:28s} a value in one file only at {int(one.sum()):,} cells, largest difference {m:.4f}")
print(f"{label}: {'the two maps are the same' if same else 'the two maps differ'}")
