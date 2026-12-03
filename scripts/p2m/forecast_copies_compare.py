"""Two forecast.csv files of the same forecast time compared station by station (read only).
Used on 3 December 2026 before the scheduled flood map trial was moved to the copy of forecast.py that removes single spikes:
  python - A/forecast.csv B/forecast.csv [label]     (through stdin on the server)
Prints how many stations have another status and, for the numeric columns, the largest difference and the stations that differ."""
import sys

import numpy as np
import pandas as pd

K = ["source", "station_id"]
a = pd.read_csv(sys.argv[1], dtype={"station_id": str}).set_index(K)
b = pd.read_csv(sys.argv[2], dtype={"station_id": str}).set_index(K)
label = sys.argv[3] if len(sys.argv) > 3 else ""
assert a.index.equals(b.index) or set(a.index) == set(b.index), "not the same stations"
b = b.loc[a.index]
num = [c for c in a.columns if c in b.columns and pd.api.types.is_numeric_dtype(a[c]) and c not in ("lat", "lon")]
st = (a.status.fillna("") != b.status.fillna(""))
d = (a[num] - b[num]).abs()
one_nan = (a[num].isna() != b[num].isna()).any(axis=1)
big = d.max(axis=1).fillna(0) > 1e-4
print(f"{label}: {len(a)} stations, {int((a.status == 'ok').sum())} / {int((b.status == 'ok').sum())} ok; another status at {int(st.sum())}; "
      f"a value in one only at {int(one_nan.sum())}; numeric columns differ by more than 0.0001 at {int(big.sum())} stations, largest {np.nanmax(d.to_numpy()) if d.size else 0:.4f}")
name = "name" if "name" in a.columns else None
for k in a.index[big | st | one_nan]:
    c = d.loc[k].idxmax() if d.loc[k].notna().any() else ""
    print(f"   {k[0]} {k[1]} {a.loc[k, name] if name else ''}: status {a.loc[k, 'status']} / {b.loc[k, 'status']}; largest difference {d.loc[k].max():.3f} in {c} ({a.loc[k, c] if c else ''} / {b.loc[k, c] if c else ''})")
