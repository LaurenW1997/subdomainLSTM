"""Flood map with a time series behind every point: the data of the page (read only, JSON on standard output).

The map stays the most likely depth. Behind a point of the marsh half: the fitted level of leads 0 to 6 h and around it
  the range of all gauges   level plus the 0.1 and the 0.9 quantile of observed minus fitted level in the nine storms left out
                            of the fit, by class of the fitted level above the normal level of the gauge (one table for all
                            gauges; lead 0 with the coefficients used with the readings, leads 1 to 6 with those used with
                            the forecasts; the upper side is the margin of marsh_upper_estimate.py)
  the envelope of the gauge level plus the largest excess and the largest shortfall the gauge has had in those storms, in
                            this class or a lower one (marsh_envelope_by_gauge.py)
These are kept per gauge. A 400 m block of the marsh half is stood for by its cell with the lowest ground in use (not a trench
cell of the terrain): the page gives the block the levels of that cell's nearest gauges with its weights, as the product does,
and its ground, so the depth of the block is the largest of the block as on the map. Outside the marsh half the depth of the
mapping model is kept per block and lead (largest of the block, steps of 0.02 m); it has no range (no observations there).
For a replayed forecast time the level observed at the gauges in the 12 h before and the 6 h after is added (not known in real
time). A check is written with every forecast time: the depth the page will show for the marsh blocks 6 h ahead against the
largest depth of the block in the stored map.
Input : --levels NPZ of marsh_left_out_storms.py --save-levels, --cells cells.npz in use, --replays DIR with <forecast time>/floodmap.nc and marsh_sites.csv, --dataset DIR, --times forecast times
Output: JSON on standard output (arrays as base64 of little-endian numbers)
Usage : python floodmap_click_data.py --levels FILE --cells FILE --replays DIR --dataset DIR --times 20240911T18 20240620T12 20240828T05 > FILE.json
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

EDG = np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.3]); NC = len(EDG) + 1; STEP = 0.02
b64 = lambda x, t: base64.b64encode(np.ascontiguousarray(x, dtype=t).tobytes()).decode()


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("levels", "cells", "replays", "dataset"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--times", nargs="+", required=True); ap.add_argument("--before", type=int, default=12); a = ap.parse_args()
    z = np.load(a.levels); storms = [str(s) for s in z["storms"]]; site = [str(s) for s in z["site"]]; ok = z["fitted"]; surf = z["marsh_surface"].astype(np.float64); norm = z["normal_level"].astype(np.float64); NG = len(site); ag = np.arange(NG)
    left = [j for j, k in enumerate(storms) if "Francine" not in k]

    def tables(v):
        c, r = [], []
        for j in left:
            L = z[f"level_{v}_{j}"].astype(np.float64); o = z[f"observed_{j}"].astype(np.float64); f = np.isfinite(L) & np.isfinite(o) & ok[None, :]; c.append(np.where(f, np.digitize(np.nan_to_num(L - norm[None, :]), EDG), -1)); r.append(np.where(f, o - L, np.nan))
        c, r = np.concatenate(c), np.concatenate(r); T = {k: np.full((NC, NG), np.nan) for k in ("lo", "hi", "elo", "ehi")}
        for k in range(NC):
            x = np.where(c == k, r, np.nan); has = np.isfinite(x).any(0)
            with np.errstate(all="ignore"):
                T["ehi"][k] = np.where(has, np.nanmax(x, 0), np.nan); T["elo"][k] = np.where(has, np.nanmin(x, 0), np.nan)
                if np.isfinite(x).sum() >= 200:
                    T["lo"][k], T["hi"][k] = np.nanquantile(x, 0.1), np.nanquantile(x, 0.9)
        for key, sgn in (("lo", -1), ("hi", 1), ("elo", -1), ("ehi", 1)):                # not on the wrong side of zero, widening as the level rises; a class without hours takes the class below
            F = np.maximum(sgn * T[key], 0)
            for k in range(1, NC):
                F[k] = np.where(np.isfinite(F[k]), np.fmax(F[k], F[k - 1]), F[k - 1])
            for k in range(NC - 2, -1, -1):
                F[k] = np.where(np.isfinite(F[k]), F[k], F[k + 1])
            T[key] = sgn * F
        return T

    TB = {"observed": tables("observed"), "forecast": tables("forecast")}
    ds = Path(a.dataset); sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s_, i) in enumerate(zip(sd.source, sd.station_id)) if s_ == "CRMS"}; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); rs = np.array([row[i] for i in site])

    # the blocks: which are marsh half (with the cell that stands for them), mapping model, leveed
    cz = np.load(a.cells); pos = {s_: k for k, s_ in enumerate(site)}; col = np.array([pos[str(s_)] for s_ in cz["site"]]); cj, ci, gr = cz["jj"], cz["ii"], cz["ground"].astype(np.float64)
    nc = netCDF4.Dataset(Path(a.replays) / a.times[0] / "floodmap.nc"); src = np.array(nc["source"][:]); trench = np.array(nc["terrain_trench"][:]) > 0; glat, glon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); nc.close()
    NY, NX = src.shape; ny, nx = NY // 4 * 4, NX // 4 * 4; HB, WB = ny // 4, nx // 4; good = (cj < ny) & (ci < nx) & (src[cj, ci] == 1) & ~trench[cj, ci]; gi = np.flatnonzero(good); blk = (cj[gi] // 4).astype(np.int64) * WB + ci[gi] // 4
    o = np.lexsort((gr[gi], blk)); first = np.r_[True, blk[o][1:] != blk[o][:-1]]; rep = gi[o][first]; mblk = blk[o][first]; nb = col[cz["neighbour"][rep]]; wt = cz["weight"][rep].astype(np.float64); w8 = np.clip(np.rint(wt / wt.sum(1, keepdims=True) * 255), 0, 255).astype(np.uint8)
    blocks = lambda m: m[:ny, :nx].reshape(HB, 4, WB, 4)
    ism = np.zeros(HB * WB, bool); ism[mblk] = True; any2 = blocks(src == 2).any((1, 3)).ravel() & ~ism; any3 = blocks(src == 3).any((1, 3)).ravel() & ~ism & ~any2
    out = {"grid": {"rows": HB, "cols": WB, "lat0": float(glat[:ny].reshape(-1, 4).mean(1)[0]), "dlat": float(glat[4] - glat[0]), "lon0": float(glon[:nx].reshape(-1, 4).mean(1)[0]), "dlon": float(glon[4] - glon[0])}, "depth_step_m": STEP, "classes_m": [float(x) for x in EDG],
           "gauges": [{"id": site[s], "lat": round(float(z["lat"][s]), 5), "lon": round(float(z["lon"][s]), 5), "surface": None if not np.isfinite(surf[s]) else round(float(surf[s]), 3)} for s in range(NG)],
           "marsh_blocks": {"n": int(len(mblk)), "block": b64(mblk, "<u4"), "gauge": b64(nb, "<u2"), "weight": b64(w8, "u1"), "ground_mm": b64(np.clip(np.rint(gr[rep] * 1000), -32000, 32000), "<i2")},
           "mapping_blocks": b64(np.flatnonzero(any2), "<u4"), "leveed_blocks": b64(np.flatnonzero(any3), "<u4"), "cases": {}}
    rnd = lambda x: [None if not np.isfinite(v) else round(float(v), 3) for v in x]; m2 = np.flatnonzero(any2); lines = [f"{len(mblk):,} blocks of the marsh half, {len(m2):,} of the mapping model, {int(any3.sum()):,} leveed"]
    for t in a.times:
        d = Path(a.replays) / t; ms = pd.read_csv(d / "marsh_sites.csv"); issue = pd.Timestamp(ms[ms.lead_h == 0].valid_utc.iloc[0]); leads = sorted(int(x) for x in ms.lead_h.unique()); L = np.full((len(leads), NG), np.nan)
        for i, ld in enumerate(leads):
            g = ms[ms.lead_h == ld].set_index("site").level_m; L[i] = [g.get(s_, np.nan) for s_ in site]
        B = {key: np.stack([L[i] + TB["observed" if ld == 0 else "forecast"][key][np.digitize(np.nan_to_num(L[i] - norm), EDG), ag] for i, ld in enumerate(leads)]) for key in ("lo", "hi", "elo", "ehi")}
        hours = list(range(-a.before, max(leads) + 1)); ti = tm.get_indexer([issue + pd.Timedelta(hours=h) for h in hours]); obs = np.where((ti >= 0)[None, :], np.asarray(vals[rs][:, np.clip(ti, 0, None)], np.float64), np.nan)
        nc = netCDF4.Dataset(d / "floodmap.nc"); assert [int(x) for x in nc["lead"][:]] == leads; dm = np.zeros((len(leads), len(m2)))
        for i in range(len(leads)):
            D = np.ma.filled(nc["depth"][i], np.nan).astype(np.float32)
            with np.errstate(all="ignore"):
                dm[i] = np.nan_to_num(np.nanmax(blocks(np.where(src == 2, D, np.nan)), (1, 3)).ravel()[m2])
            if leads[i] == 6:                                                # check: the depth the page shows for the marsh blocks against the largest of the block in the stored map
                with np.errstate(all="ignore"):
                    want = np.nanmax(blocks(np.where((src == 1) & ~trench, D, np.nan)), (1, 3)).ravel()[mblk]
                page = {}
                for name, w in (("weights as in the product", wt), ("weights in 255 steps", w8.astype(np.float64))):
                    ww = w * np.isfinite(L[i])[nb]; page[name] = np.maximum((ww * np.nan_to_num(L[i])[nb]).sum(1) / np.where(ww.sum(1) > 0, ww.sum(1), np.nan) - np.rint(gr[rep] * 1000) / 1000, 0)
                e = np.abs(page["weights in 255 steps"] - want); f = np.isfinite(e); e0 = np.abs(page["weights as in the product"] - want)[f]
                lines.append(f"{t}: marsh blocks 6 h ahead, page against the largest depth of the block in the stored map: {int(f.sum()):,} compared, within 0.02 m {100 * (e[f] <= 0.02).mean():.1f}% (exact weights {100 * (e0 <= 0.02).mean():.1f}%), within 0.05 m {100 * (e[f] <= 0.05).mean():.1f}%, "
                             f"largest difference {e[f].max():.2f} m; above 0.3 m: page {int((page['weights in 255 steps'][f] > 0.3).sum()) * 0.16:,.0f} km2, map {int((want[f] > 0.3).sum()) * 0.16:,.0f} km2")
        nc.close(); wet = dm.max(0) >= STEP
        out["cases"][t] = {"issue_utc": issue.strftime("%Y-%m-%d %H:%M"), "leads_h": leads, "observed_hours": hours, "level": [rnd(L[:, s]) for s in range(NG)], "lo": [rnd(B["lo"][:, s]) for s in range(NG)], "hi": [rnd(B["hi"][:, s]) for s in range(NG)],
                           "elo": [rnd(B["elo"][:, s]) for s in range(NG)], "ehi": [rnd(B["ehi"][:, s]) for s in range(NG)], "observed": [rnd(obs[s]) for s in range(NG)],
                           "mapping_wet": {"n": int(wet.sum()), "block": b64(m2[wet], "<u4"), "depth": b64(np.clip(np.rint(dm[:, wet].T / STEP), 0, 255), "u1")}}
    out["check"] = lines; json.dump(out, sys.stdout, separators=(",", ":")); print(chr(10).join(lines), file=sys.stderr)


if __name__ == "__main__":
    main()
