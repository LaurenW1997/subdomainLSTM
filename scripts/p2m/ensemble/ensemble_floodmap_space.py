"""Flood map of the ensemble: where in space the members differ.

Members: flood maps of floodmap_cycle.py for the same forecast times (floodmap_member.sh). Per forecast time, 6 h ahead (--lead),
on the land cells with a depth: every member minus --reference (a member name, or "mean" for the mean of the members).
  by_band.csv     per forecast time, band of longitude (west to east, --edges) and member: land with a depth, area at or deeper
                  than 0.5 m, mean depth, mean difference from the reference, area more than 0.25 m above and below the reference
  fields_400m.npz per forecast time and member: the difference from the reference, mean of each 400 m block (land with a depth),
                  and the same for the peak depth over the forecast times (leads 1 to 6)
Output in --out (new). Nothing else is written.
Usage (sv7): python ensemble_floodmap_space.py --members HRRR=DIR/member_HRRR/maps RAP=... --reference mean --out DIR
"""
from __future__ import annotations

import argparse
import warnings
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--members", nargs="+", required=True); ap.add_argument("--reference", default="mean"); ap.add_argument("--lead", type=int, default=6); ap.add_argument("--edges", type=float, nargs="+", default=[-92.5, -91.5, -90.5, -89.5]); ap.add_argument("--out", required=True)
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; mem = dict(x.split("=", 1) for x in a.members); names = list(mem); assert a.reference == "mean" or a.reference in names
    tags = sorted(set.intersection(*[{p.name for p in Path(d).iterdir() if (p / "floodmap.nc").exists()} for d in mem.values()])); print(len(names), "members,", len(tags), "forecast times", flush=True); out.mkdir(parents=True)
    d = netCDF4.Dataset(Path(mem[names[0]]) / tags[0] / "floodmap.nc"); lat, lon = np.asarray(d["lat"][:]), np.asarray(d["lon"][:]); d.close(); NY, NX = len(lat), len(lon); ny, nx = NY // 4 * 4, NX // 4 * 4
    e = [-180.0] + list(a.edges) + [180.0]; lab = lambda lo, hi: f"west of {-hi:g} W" if lo == -180 else (f"east of {-lo:g} W" if hi == 180 else f"{-lo:g} to {-hi:g} W"); bands = [(lab(lo, hi), (lon >= lo) & (lon < hi)) for lo, hi in zip(e[:-1], e[1:])]

    def coarse(x, m):
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore"); return np.nanmean(np.where(m, x, np.nan)[:ny, :nx].reshape(ny // 4, 4, nx // 4, 4), (1, 3)).astype(np.float32)

    def ref_of(D):
        return D.mean(0) if a.reference == "mean" else D[names.index(a.reference)]

    rows = []; F = {"lat": lat[:ny].reshape(-1, 4).mean(1), "lon": lon[:nx].reshape(-1, 4).mean(1), "members": np.array(names), "tags": np.array(tags), "reference": a.reference}; peak = np.zeros((len(names), NY, NX), np.float32); anyland = np.zeros((NY, NX), bool)
    for tag in tags:
        D = []; land = None
        for n in names:
            d = netCDF4.Dataset(Path(mem[n]) / tag / "floodmap.nc"); x = np.ma.filled(d["depth"][:].astype(np.float32), np.nan); d.close(); land = np.isfinite(x[a.lead]) if land is None else land & np.isfinite(x[a.lead]); D.append(np.nan_to_num(x[a.lead])); peak[names.index(n)] = np.maximum(peak[names.index(n)], np.nan_to_num(x[1:]).max(0))
        D = np.stack(D); R = ref_of(D); anyland |= land; valid = pd.Timestamp(tag) + pd.Timedelta(hours=a.lead)
        for bn, bm in bands:
            m = land & bm[None, :]
            if not m.any():
                continue
            for k, n in enumerate(names):
                df = (D[k] - R)[m]; rows.append({"forecast_time": tag, "valid_time": str(valid), "band": bn, "member": n, "land_with_a_depth_km2": float(m.sum() / 100), "at_or_deeper_than_0.5m_km2": float((D[k][m] >= 0.5).sum() / 100), "mean_depth_m": float(D[k][m].mean()), "mean_difference_from_the_reference_m": float(df.mean()),
                                                 "more_than_0.25m_above_the_reference_km2": float((df > 0.25).sum() / 100), "more_than_0.25m_below_the_reference_km2": float((df < -0.25).sum() / 100)})
        for k, n in enumerate(names):
            F[f"{tag} | {n}"] = coarse(D[k] - R, land)
        F[f"{tag} | reference depth"] = coarse(R, land); print(tag, "done", flush=True)
    R = ref_of(peak)
    for k, n in enumerate(names):
        F[f"peak | {n}"] = coarse(peak[k] - R, anyland)
        for bn, bm in bands:
            m = anyland & bm[None, :]; df = (peak[k] - R)[m]; rows.append({"forecast_time": "peak over the forecast times", "valid_time": "", "band": bn, "member": n, "land_with_a_depth_km2": float(m.sum() / 100), "at_or_deeper_than_0.5m_km2": float((peak[k][m] >= 0.5).sum() / 100), "mean_depth_m": float(peak[k][m].mean()), "mean_difference_from_the_reference_m": float(df.mean()),
                                                              "more_than_0.25m_above_the_reference_km2": float((df > 0.25).sum() / 100), "more_than_0.25m_below_the_reference_km2": float((df < -0.25).sum() / 100)})
    F["peak | reference depth"] = coarse(R, anyland); T = pd.DataFrame(rows); T.to_csv(out / "by_band.csv", index=False); np.savez_compressed(out / "fields_400m.npz", **F)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); q = T[T.forecast_time == "peak over the forecast times"]; print(q.drop(columns=["forecast_time", "valid_time"]).round(2).to_string(index=False))
    big = T[T.forecast_time != "peak over the forecast times"].assign(off=lambda x: x["more_than_0.25m_above_the_reference_km2"] + x["more_than_0.25m_below_the_reference_km2"]).groupby("forecast_time").off.sum(); print("area more than 0.25 m off the reference, all members and bands, by forecast time:"); print(big.round(0).to_string()); print("->", out)


if __name__ == "__main__":
    main()
