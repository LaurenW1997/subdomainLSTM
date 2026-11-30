"""Flood map: control-point series with more control points, to test whether a gap between the control points is what keeps the
mapping model from carrying over to another storm.

The series of p2m_paper.py (sums_<run>.npz: water surface elevation at the cells of the control points minus a reference level)
are extended by cells given here, for every run named; nothing old is touched. One folder per --variant, all sharing the same
series files (links) and differing only in which control points are flagged as used in controls_used.csv:
    --variant NAME=ID,ID,...   the station ids used in addition to those used so far (ids of --extra or of unused old rows)
Input : --ida DIR, --old-sums DIR (sums_<run>.npz, xref.npy, controls_used.csv), --runs RUN ...,
        --extra "station_id|name|lat|lon|j|i" ... (cell of the numerical model that stands for the gauge)
Output: --out DIR: series/sums_<run>.npz, series/xref.npy, <variant>/controls_used.csv, <variant>/xref.npy, <variant>/sums_<run>.npz (links)
Usage : python p2m_extra_control_points.py --ida DIR --old-sums DIR --runs RUN ... --extra "07381349|Caillou Lake|29.249|-90.921|563|3071" --variant base= coast=07381349 --out DIR
"""
from __future__ import annotations

import argparse
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapping_fit import BLOCK, Reader, control_series, grid  # noqa: E402


def one(job):
    ida, old, run, cj, ci, xref_new, f = job
    if Path(f).exists():
        return f"{run}: exists"
    h, roms, _, _ = grid(Path(ida)); rd = Reader(Path(ida), run, h, roms); X = np.concatenate([control_series(rd.block(k0, min(k0 + BLOCK, rd.T)), cj, ci, h, roms) for k0 in range(0, rd.T, BLOCK)]) - xref_new[None, :]
    Xo = np.load(Path(old) / f"sums_{run}.npz")["X"]; assert Xo.shape[0] == X.shape[0] and np.isfinite(X).all(), f"{run}: hours differ or a value is missing"; np.savez(f, X=np.hstack([Xo, X]), n=rd.T)
    return f"{run}: {rd.T} hours, level at the added cells {X.min():+.2f} .. {X.max():+.2f} m relative to the reference; standard deviation per cell {np.round(X.std(0), 2)}"


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("ida", "old-sums", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--runs", nargs="+", required=True); ap.add_argument("--extra", nargs="+", required=True); ap.add_argument("--variant", nargs="+", required=True); ap.add_argument("--workers", type=int, default=13); a = ap.parse_args()
    ida, old, out = Path(a.ida), Path(a.old_sums), Path(a.out); ser = out / "series"; ser.mkdir(parents=True, exist_ok=True); c = pd.read_csv(old / "controls_used.csv", dtype={"station_id": str}); xref = np.load(old / "xref.npy")
    E = [x.split("|") for x in a.extra]; cj, ci = np.array([int(e[4]) for e in E]), np.array([int(e[5]) for e in E]); h, roms, lat, lon = grid(ida)
    for e, j, i in zip(E, cj, ci):
        print(f"added cell {e[1]}: gauge {float(e[2]):.4f}N {float(e[3]):.4f}E, cell {lat[j]:.4f}N {lon[i]:.4f}E, {'ocean model' if roms[j, i] else 'land model'}, h {h[j, i]:.2f} m")
    if not (ser / "xref.npy").exists():                                      # the same reference as for the old cells: the first day of the run without a storm
        rd = Reader(ida, "Exp6_absolute_base", h, roms); np.save(ser / "xref.npy", np.concatenate([xref, control_series(rd.block(0, BLOCK), cj, ci, h, roms).mean(0)]))
    xr = np.load(ser / "xref.npy"); assert len(xr) == len(c) + len(E)
    with Pool(a.workers) as pool:
        for msg in pool.imap_unordered(one, [(str(ida), str(old), r, cj, ci, xr[len(c):], str(ser / f"sums_{r}.npz")) for r in a.runs]):
            print(msg, flush=True)
    add = pd.DataFrame({"source": "added", "station_id": [e[0] for e in E], "name": [e[1] for e in E], "lat": [float(e[2]) for e in E], "lon": [float(e[3]) for e in E], "best_j": cj, "best_i": ci, "used": False}); full = pd.concat([c, add], ignore_index=True)
    for v in a.variant:
        name, _, ids = v.partition("="); ids = [x for x in ids.split(",") if x]; d = out / name; d.mkdir(exist_ok=True); t = full.copy(); assert all(x in set(t.station_id) for x in ids), f"{name}: unknown station id in {ids}"
        t["used"] = t.used.astype(bool) | t.station_id.isin(ids); assert not (d / "controls_used.csv").exists(), f"{d} exists"; t.to_csv(d / "controls_used.csv", index=False); np.save(d / "xref.npy", xr)
        for r in a.runs:
            os.symlink((ser / f"sums_{r}.npz").resolve(), d / f"sums_{r}.npz")
        print(f"{name}: {int(t.used.sum())} control points used; added to those used so far: {list(t.name[t.station_id.isin(ids)])}")


if __name__ == "__main__":
    main()
