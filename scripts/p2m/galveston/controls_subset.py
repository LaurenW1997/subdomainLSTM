"""Flood map, Galveston100m: a set of control points made from an existing one by keeping the listed gauges.

Input : --controls DIR (controls.npz, controls_used.csv), --stations FILE (one station id per line)
Output: --out DIR (new): controls.npz, controls_used.csv with only those gauges, in the order of the existing set
Usage : python controls_subset.py --controls DIR --stations FILE --out DIR
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--controls", required=True); ap.add_argument("--stations", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
out = Path(a.out); assert not out.exists(), f"{out} exists"; c = np.load(Path(a.controls) / "controls.npz"); U = pd.read_csv(Path(a.controls) / "controls_used.csv", dtype={"station_id": str})
want = {s.strip() for s in Path(a.stations).read_text().split() if s.strip()}; ids = [str(s) for s in c["station_id"]]; assert list(U.station_id) == ids and want <= set(ids), sorted(want - set(ids))
keep = np.array([s in want for s in ids]); n = len(ids); out.mkdir(parents=True)
np.savez_compressed(out / "controls.npz", **{k: (c[k][keep] if c[k].shape == (n,) else c[k][:, keep] if c[k].ndim == 2 and c[k].shape[1] == n else c[k]) for k in c.files})
U[keep].to_csv(out / "controls_used.csv", index=False); print(f"{keep.sum()} of {n} control points kept ->", out)
