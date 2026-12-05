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
time). A forecast time after the end of the dataset (a scheduled run of the trial product: its folder under floodmaps/ has the same
files as a replay) is marked real_time and carries no observed level, unless --readings is given: then the gauges standing in the
water get the level observed around such a time from the readings a later scheduled run saved (levels.pkl of forecast.py: the
newest one made at or after the forecast time and not more than 60 h after it; hourly mean over the centred hour as in forecast.py,
readings as they came; the last hour of that file holds its first half only). The marsh gauges have no readings in real time, so
the marsh half of a scheduled run cannot be compared with observations. A check is written with every forecast time: the depth the page will show for the marsh blocks 6 h ahead against the
largest depth of the block in the stored map.
With --model the water is added (river, lakes, bays, sea: the product shows the depth on land only): the mapping model has a
model for the cells that are under water without a storm too; their depth minus the depth of the bed is the water level (the
frame of the mapping model with the 0.35 m added to the inputs, close to NAVD88 on the coast). A 400 m block with four or more
such cells outside the leveed areas takes their mean level (cm at the forecast time, steps of 2 cm for the change after it).
The gauges of the forecast that stand in such a block are listed with the level observed (NAVD88), and the page level is set
against it as a check.
With --tie the water level is tied to the gauges: the fixed difference of a gauge (median of observed minus level of the mapping
model over the other replayed forecast times, those within 3 days of the time shown left out) is carried over the water to every
block (the three gauges nearest through the water, weight 1 / (distance + 1 km)^2; straight distance where no gauge is joined
by water) and added. With --tie-scale the difference of a gauge fades with the distance towards the median of all gauges. --tie-crms takes the marsh gauges standing in a water block as well. The check gives the level against the
observed before and after, also with the difference of a gauge taken from the other gauges only (what a block between gauges gets).
Where the replayed maps hold the Atchafalaya floodway from its gauges (floodmap_cycle.py --floodway: source 6 on land, 7 on the
water) the page takes these cells from the stored map: the depth of a land block is the largest of its cells of source 6, the level
of a water block the mean of its cells of source 7, in the place of the mapping model and of the tie; no range there.
With --corrections the observed level of a marsh gauge in the nine storms is corrected before the ranges are taken: inside a period
marked as not reliable the offset of the sensor (marsh_gauge_offset_correction.py, from the gauges around) is taken off; an hour of
such a period without an offset is not used.
Without --leveed the water cells inside the leveed areas count too (the product has drawn the leveed areas since the forecast of
2026-12-05 00 UTC). --box sets the window of the water blocks (the whole grid: -94.11 -88.39 28.74 31.15), --blocks-of keeps only
the water blocks of a tie of the product (whole grid: the sea is cut at the 200 m isobath there).
Input : --levels NPZ of marsh_left_out_storms.py --save-levels, --cells cells.npz in use, --replays DIR with <forecast time>/floodmap.nc and marsh_sites.csv, --dataset DIR, --times forecast times
        for the water: --model model.npz of p2m_paper.py, --sums DIR (controls_used.csv), --ida DIR (grid), --land eval_<run>.npz, --leveed NPZ, --table station table, --code DIR with mapping_fit.py and p2m_paper.py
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
    for k in ("model", "sums", "ida", "land", "leveed", "table", "code", "corrections", "readings"):
        ap.add_argument(f"--{k}")
    ap.add_argument("--tie", action="store_true"); ap.add_argument("--tie-scale", type=float, default=0.0, help="km: with a value above 0 the difference of a gauge fades with the distance through the water towards the median of all gauges (the gauge counts half at this distance); 0 = the three nearest gauges at any distance"); ap.add_argument("--try-scales", type=float, nargs="*", default=[], help="further values of --tie-scale for the check only"); ap.add_argument("--min-cells", type=int, default=4, help="water cells a block needs to be a water block"); ap.add_argument("--save-tie", help="NPZ (must not exist): the amount added to every water block, from all the replayed forecast times; for the product"); ap.add_argument("--steady", type=float, default=0.3); ap.add_argument("--tie-crms", action="store_true"); ap.add_argument("--box", type=float, nargs=4, default=[-94.0, -88.6, 28.9, 30.65], help="lon0 lon1 lat0 lat1: water blocks outside are left out"); ap.add_argument("--blocks-of", help="NPZ of a water tie of the product (block, rows, cols): only its water blocks are kept (the tie of the whole-grid product holds no block of the ocean model deeper than 200 m)"); ap.add_argument("--chunk", type=int, default=200000)
    ap.add_argument("--times", nargs="+", required=True); ap.add_argument("--before", type=int, default=12); a = ap.parse_args()
    z = np.load(a.levels); storms = [str(s) for s in z["storms"]]; site = [str(s) for s in z["site"]]; ok = z["fitted"]; surf = z["marsh_surface"].astype(np.float64); norm = z["normal_level"].astype(np.float64); NG = len(site); ag = np.arange(NG)
    left = [j for j, k in enumerate(storms) if "Francine" not in k]; COR = {}; clines = []
    if a.corrections:                                                         # hours of a period marked as not reliable: the offset of the sensor to take off the observed level (empty: the hour is not used)
        cr = pd.read_csv(a.corrections, parse_dates=["time_utc"]); COR = {s_: g_.set_index("time_utc").offset_m for s_, g_ in cr.groupby("site")}

    def observed(j):                                                           # observed level of storm j, corrected where the sensor was off
        o = z[f"observed_{j}"].astype(np.float64)
        if COR:
            hrs = pd.DatetimeIndex(z[f"hours_{j}"]); o = o.copy()
            for s_, c_ in COR.items():
                m = hrs.isin(c_.index)
                if m.any():
                    g_ = site.index(s_); had = int(np.isfinite(o[m, g_]).sum()); off = c_.reindex(hrs[m]).to_numpy(float); o[m, g_] = o[m, g_] - off; clines.append((storms[j], s_, had, int(np.isfinite(o[m, g_]).sum()), float(np.nanmin(off)) if np.isfinite(off).any() else np.nan, float(np.nanmax(off)) if np.isfinite(off).any() else np.nan))
        return o

    def tables(v):
        c, r = [], []
        for j in left:
            L = z[f"level_{v}_{j}"].astype(np.float64); o = observed(j); f = np.isfinite(L) & np.isfinite(o) & ok[None, :]; c.append(np.where(f, np.digitize(np.nan_to_num(L - norm[None, :]), EDG), -1)); r.append(np.where(f, o - L, np.nan))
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

    TB = {"observed": tables("observed"), "forecast": tables("forecast")}; lines_c = []
    if COR:                                                                   # what the correction does to the envelope of the gauges concerned (the tables without it, for the record)
        keep, COR = COR, {}; T0 = {"observed": tables("observed"), "forecast": tables("forecast")}; COR = keep
        for st_, s_, had, used, lo_, hi_ in dict.fromkeys(clines):
            lines_c.append(f"observed level corrected, {st_}, {s_}: {had} hours with a record, {used} used after the correction, offset taken off {lo_:+.2f} to {hi_:+.2f} m")
        for s_ in sorted({c[1] for c in clines}):
            g_ = site.index(s_); lines_c.append(f"envelope of {s_} by class of level (forecast inputs), without -> with the correction: top " + ", ".join(f"{x:+.2f}" for x in T0["forecast"]["ehi"][:, g_]) + " -> " + ", ".join(f"{x:+.2f}" for x in TB["forecast"]["ehi"][:, g_]) + "; bottom " + ", ".join(f"{x:+.2f}" for x in T0["forecast"]["elo"][:, g_]) + " -> " + ", ".join(f"{x:+.2f}" for x in TB["forecast"]["elo"][:, g_]))
        ch = sorted({site[g_] for v_ in TB for key in ("elo", "ehi") for g_ in np.flatnonzero((np.abs(np.nan_to_num(TB[v_][key]) - np.nan_to_num(T0[v_][key])) > 1e-9).any(0))}); lines_c.append(f"gauges whose envelope changes: {', '.join(ch) or 'none'}; range of all gauges (forecast inputs), largest change of a class {max(float(np.nanmax(np.abs(TB['forecast'][key] - T0['forecast'][key]))) for key in ('lo', 'hi')):.3f} m")
    ds = Path(a.dataset); sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s_, i) in enumerate(zip(sd.source, sd.station_id)) if s_ == "CRMS"}; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); rs = np.array([row[i] for i in site])

    # the blocks: which are marsh half (with the cell that stands for them), mapping model, leveed
    cz = np.load(a.cells); pos = {s_: k for k, s_ in enumerate(site)}; col = np.array([pos[str(s_)] for s_ in cz["site"]]); cj, ci, gr = cz["jj"], cz["ii"], cz["ground"].astype(np.float64)
    nc = netCDF4.Dataset(Path(a.replays) / a.times[0] / "floodmap.nc"); src = np.array(nc["source"][:]); trench = np.array(nc["terrain_trench"][:]) > 0; glat, glon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); nc.close()
    NY, NX = src.shape; ny, nx = NY // 4 * 4, NX // 4 * 4; HB, WB = ny // 4, nx // 4; good = (cj < ny) & (ci < nx) & (src[cj, ci] == 1) & ~trench[cj, ci]; gi = np.flatnonzero(good); blk = (cj[gi] // 4).astype(np.int64) * WB + ci[gi] // 4
    o = np.lexsort((gr[gi], blk)); first = np.r_[True, blk[o][1:] != blk[o][:-1]]; rep = gi[o][first]; mblk = blk[o][first]; nb = col[cz["neighbour"][rep]]; wt = cz["weight"][rep].astype(np.float64); w8 = np.clip(np.rint(wt / wt.sum(1, keepdims=True) * 255), 0, 255).astype(np.uint8)
    blocks = lambda m: m[:ny, :nx].reshape(HB, 4, WB, 4)
    ism = np.zeros(HB * WB, bool); ism[mblk] = True; fw6, fw7 = src == 6, src == 7; fwb = blocks(fw6).any((1, 3)).ravel() & ~ism; f6 = np.flatnonzero(fwb)                                    # the Atchafalaya floodway from its gauges: land blocks (source 6), water cells (source 7)
    any2 = blocks(src == 2).any((1, 3)).ravel() & ~ism & ~fwb; any3 = blocks(src == 3).any((1, 3)).ravel() & ~ism & ~any2 & ~fwb
    out = {"grid": {"rows": HB, "cols": WB, "lat0": float(glat[:ny].reshape(-1, 4).mean(1)[0]), "dlat": float(glat[4] - glat[0]), "lon0": float(glon[:nx].reshape(-1, 4).mean(1)[0]), "dlon": float(glon[4] - glon[0])}, "depth_step_m": STEP, "classes_m": [float(x) for x in EDG],
           "gauges": [{"id": site[s], "lat": round(float(z["lat"][s]), 5), "lon": round(float(z["lon"][s]), 5), "surface": None if not np.isfinite(surf[s]) else round(float(surf[s]), 3)} for s in range(NG)],
           "marsh_blocks": {"n": int(len(mblk)), "block": b64(mblk, "<u4"), "gauge": b64(nb, "<u2"), "weight": b64(w8, "u1"), "ground_mm": b64(np.clip(np.rint(gr[rep] * 1000), -32000, 32000), "<i2")},
           "mapping_blocks": b64(np.flatnonzero(any2), "<u4"), "floodway_blocks": b64(f6, "<u4"), "leveed_blocks": b64(np.flatnonzero(any3), "<u4"), "cases": {}}
    W = TIE = None
    if a.model:                                                                # the water: cells of the mapping model that are under water without a storm
        sys.path.insert(0, a.code); from mapping_fit import grid; from p2m_paper import predict
        mz = np.load(a.model); model = {k: mz[k] for k in mz.files}; mj, mi = model["jj"], model["ii"]; hb = grid(Path(a.ida))[0]; wetm = float(model["wet"])
        land = np.load(a.land)["dmax_no_storm"] <= 0.1; lev = np.load(a.leveed)["mask"].astype(bool) if a.leveed else np.zeros(land.shape, bool); inb = (mj < ny) & (mi < nx) & (glon[np.clip(mi, 0, NX - 1)] >= a.box[0]) & (glon[np.clip(mi, 0, NX - 1)] <= a.box[1]) & (glat[np.clip(mj, 0, NY - 1)] >= a.box[2]) & (glat[np.clip(mj, 0, NY - 1)] <= a.box[3])
        wsel = np.flatnonzero((model["model"] > 0) & inb & ~land[np.clip(mj, 0, NY - 1), np.clip(mi, 0, NX - 1)] & ~lev[np.clip(mj, 0, NY - 1), np.clip(mi, 0, NX - 1)]); wblk_of = (mj[wsel] // 4).astype(np.int64) * WB + mi[wsel] // 4
        cnt = np.bincount(wblk_of, minlength=HB * WB); wb = np.flatnonzero(cnt >= a.min_cells)
        if a.blocks_of:                                                        # the water blocks of the product only
            tz = np.load(a.blocks_of); assert int(tz["rows"]) == HB and int(tz["cols"]) == WB, "the tie is not on the blocks of the maps"; wb = wb[np.isin(wb, tz["block"])]
        wpos = np.full(HB * WB, -1, np.int64); wpos[wb] = np.arange(len(wb)); keep = wpos[wblk_of] >= 0; wsel, wblk_of = wsel[keep], wpos[wblk_of[keep]]
        cc = pd.read_csv(Path(a.sums) / "controls_used.csv", dtype={"station_id": str}); ckeys = [(r.source, str(r.station_id).lstrip("0")) for r in cc.itertuples()]; assert (cc.used.to_numpy(bool) == model["used"]).all()
        tab = pd.read_csv(a.table, dtype=str, keep_default_na=False); tab = tab[(tab.domain == "Louisiana100m_full") & (tab.to_navd88_add_m != "") & (tab.source != "CRMS")]; arow = {(s_, i_): k for k, (s_, i_) in enumerate(zip(sd.source, sd.station_id))}; wg = []
        for r_ in tab.itertuples():                                            # gauges of the forecast with a known datum that stand in a water block
            j_, i_ = int(np.argmin(np.abs(glat - float(r_.lat)))), int(np.argmin(np.abs(glon - float(r_.lon))))
            if not (j_ < ny and i_ < nx and (r_.source, r_.station_id) in arow):
                continue
            near = sorted((abs(dr) + abs(dq), (j_ // 4 + dr) * WB + i_ // 4 + dq) for dr in range(-2, 3) for dq in range(-2, 3) if 0 <= j_ // 4 + dr < HB and 0 <= i_ // 4 + dq < WB and wpos[(j_ // 4 + dr) * WB + i_ // 4 + dq] >= 0)
            if near and (near[0][0] == 0 or r_.cell_is_water == "True"):          # in a water block, or a gauge in the water of the grid whose own block has too few water cells: the nearest water block within two blocks
                wg.append({"id": r_.station_id, "name": r_.name, "lat": round(float(r_.lat), 5), "lon": round(float(r_.lon), 5), "block": int(near[0][1]), "cell": (j_, i_), "key": (r_.source, r_.station_id), "row": arow[(r_.source, r_.station_id)], "add": float(r_.to_navd88_add_m), "control": (r_.source, r_.station_id.lstrip("0")) in [k for k, u in zip(ckeys, model["used"]) if u]})
        W = {"sel": wsel, "blk": wblk_of, "n": len(wb), "gauges": wg, "bed": hb[mj[wsel], mi[wsel]].astype(np.float64)}
        if a.tie:
            tie = [{"block": g["block"], "row": g["row"], "add": g["add"], "crms": False, "id": g["id"]} for g in wg]
            if a.tie_crms:
                for s_ in range(NG):
                    j_, i_ = int(np.argmin(np.abs(glat - float(z["lat"][s_])))), int(np.argmin(np.abs(glon - float(z["lon"][s_]))))
                    if j_ < ny and i_ < nx and wpos[(j_ // 4) * WB + i_ // 4] >= 0:
                        tie.append({"block": (j_ // 4) * WB + i_ // 4, "row": int(rs[s_]), "add": 0.0, "crms": True, "id": site[s_]})
            tb = np.array([wpos[g["block"]] for g in tie]); crms = np.array([g["crms"] for g in tie]); VO = np.asarray(vals[np.array([g["row"] for g in tie])], np.float32) + np.array([g["add"] for g in tie], np.float32)[:, None]
            mt_ = np.isin(wblk_of, np.unique(tb)); csel, cblk, cbed = wsel[mt_], wblk_of[mt_], W["bed"][mt_]; all_t = sorted(p.name for p in Path(a.replays).iterdir() if (p / "inputs.csv").exists()); DIFF = np.full((len(all_t), 7, len(tie)), np.nan); ISS = []
            for k, t_ in enumerate(all_t):                                     # observed minus level of the mapping model at the gauges, every replayed forecast time
                x = pd.read_csv(Path(a.replays) / t_ / "inputs.csv", dtype={"station_id": str}); x["key"] = list(zip(x.source, x.station_id.str.lstrip("0"))); ISS.append(pd.Timestamp(x[x.lead_h == 0].valid_utc.iloc[0]))
                X = np.stack([x[x.lead_h == ld].set_index("key").input_of_the_mapping_model_m.reindex(ckeys).to_numpy() for ld in range(7)])
                if not np.isfinite(X[:, model["used"]]).all():
                    continue
                p = np.asarray(predict(model, X[:, model["used"]], csel), np.float64); okc = p > wetm; tix = tm.get_indexer([ISS[-1] + pd.Timedelta(hours=ld) for ld in range(7)])
                for i in range(7):
                    sm_ = np.bincount(cblk, weights=np.where(okc[i], p[i] - cbed, 0.0), minlength=W["n"])[tb]; nn_ = np.bincount(cblk, weights=okc[i].astype(np.float64), minlength=W["n"])[tb]
                    if tix[i] >= 0:
                        DIFF[k, i] = VO[:, tix[i]] - np.where(nn_ >= a.min_cells, sm_ / np.maximum(nn_, 1), np.nan)
            rr, qq = wb // WB, wb % WB; nbr = np.stack([np.where((rr + dr >= 0) & (rr + dr < HB) & (qq + dq >= 0) & (qq + dq < WB), wpos[np.clip(rr + dr, 0, HB - 1) * WB + np.clip(qq + dq, 0, WB - 1)], -1) for dr, dq in ((1, 0), (-1, 0), (0, 1), (0, -1))], 1)

            def through_water(src):                                            # km through the water blocks from one block (steps of 400 m, four neighbours)
                dist = np.full(W["n"], np.inf, np.float32); dist[src] = 0; f = np.array([src]); lev = 0
                while len(f):
                    lev += 1; c_ = nbr[f].ravel(); c_ = c_[c_ >= 0]; c_ = np.unique(c_[np.isinf(dist[c_])]); dist[c_] = lev * 0.4; f = c_
                return dist

            DW = np.stack([through_water(b_) for b_ in tb]); KY_ = 111.2 * float(glat[4] - glat[0]); KX_ = 111.2 * np.cos(np.deg2rad(29.7)) * float(glon[4] - glon[0]); DS = np.hypot((rr[None, :] - rr[tb][:, None]) * KY_, (qq[None, :] - qq[tb][:, None]) * KX_).astype(np.float32)

            def carried(off, use, cols=slice(None)):                           # the differences of the gauges in use carried to the blocks (cols)
                S = np.flatnonzero(use & np.isfinite(off)); d = DW[S][:, cols].astype(np.float64); none = ~np.isfinite(d).any(0); d[:, none] = DS[S][:, cols][:, none]; kk = min(3, len(S)); ix = np.argpartition(d, kk - 1, 0)[:kk]; dk = np.take_along_axis(d, ix, 0)
                w = np.where(np.isfinite(dk), 1.0 / (dk + 1.0) ** 2, 0.0)
                if a.tie_scale > 0:                                            # far from every gauge the amount goes back to the median of all gauges
                    bg = float(np.nanmedian(off[S])); return bg + (w * (off[S][ix] - bg)).sum(0) / (w.sum(0) + 1.0 / (a.tie_scale + 1.0) ** 2)
                return (w * off[S][ix]).sum(0) / w.sum(0)

            if a.save_tie:                                                    # for the product: all the forecast times, one fixed amount per water block
                assert not Path(a.save_tie).exists(), a.save_tie; dd = DIFF.reshape(-1, len(tie))
                with np.errstate(all="ignore"):
                    off_all = np.where(np.isfinite(dd).sum(0) >= 7, np.nanmedian(dd, 0), np.nan); sp_all = np.nanquantile(dd, 0.75, 0) - np.nanquantile(dd, 0.25, 0)
                st_all = np.isfinite(off_all) & (sp_all <= a.steady) & (np.ones(len(tb), bool) if a.tie_crms else ~crms); F_all = carried(np.where(st_all, off_all, np.nan), st_all)
                np.savez_compressed(a.save_tie, block=wb.astype(np.int64), added_m=F_all.astype(np.float32), rows=HB, cols=WB, gauge_id=np.array([g["id"] for g in tie]), gauge_block=wb[tb], gauge_is_marsh=crms, gauge_difference_m=off_all, gauge_spread_m=sp_all, gauge_used=st_all, forecast_times=np.array(all_t), steady_m=a.steady, min_cells=a.min_cells)
                print(f"tie saved: {a.save_tie}; {len(wb):,} water blocks, added {np.nanmin(F_all):+.2f} to {np.nanmax(F_all):+.2f} m, median {np.nanmedian(F_all):+.2f} m; gauges used {int(st_all[~crms].sum())} and marsh gauges {int(st_all[crms].sum())}", file=sys.stderr, flush=True)
            TIE = {"ids": [g["id"] for g in tie], "tb": tb, "crms": crms, "VO": VO, "diff": DIFF, "iss": pd.DatetimeIndex(ISS), "carried": carried}; print(f"tie: {int((~crms).sum())} gauges and {int(crms.sum())} marsh gauges in a water block, {len(all_t)} forecast times", file=sys.stderr, flush=True)
        oc = np.bincount(wblk_of, weights=grid(Path(a.ida))[1][mj[wsel], mi[wsel]].astype(np.float64), minlength=len(wb)) >= 0.5 * np.bincount(wblk_of, minlength=len(wb))      # the block is water of the ocean model (half of its water cells or more), else of the land model
        out["water_blocks"] = {"n": int(len(wb)), "block": b64(wb, "<u4"), "ocean_model": b64(np.packbits(oc), "u1")}; lines0 = f"water blocks: {int((~oc).sum()):,} of the land model, {int(oc.sum()):,} of the ocean model"; fwany = blocks(fw7).any((1, 3)).ravel()                           # a gauge outside the floodway whose block holds water of the floodway (it stands across a levee or a flood gate from that water): kept in the list, marked, not compared
        out["water_gauges"] = [{**{k: g[k] for k in ("id", "name", "lat", "lon", "block", "control")}, **({"other_water": True} if fwany[g["block"]] and not (fw6 | fw7)[g["cell"]] else {})} for g in wg]
        lines0 += "".join(f"; gauge {g['id']} {g['name']}: its block holds water of the floodway, its own cell is outside the floodway; not compared with the level of the block" for g in out["water_gauges"] if g.get("other_water"))
    rnd = lambda x: [None if not np.isfinite(v) else round(float(v), 3) for v in x]; m2 = np.flatnonzero(any2); lines = [f"{len(mblk):,} blocks of the marsh half, {len(m2):,} of the mapping model, {len(f6):,} of the floodway from its gauges, {int(any3.sum()):,} leveed"] + ([lines0] if W is not None else []) + lines_c
    for t in a.times:
        d = Path(a.replays) / t; ms = pd.read_csv(d / "marsh_sites.csv"); issue = pd.Timestamp(ms[ms.lead_h == 0].valid_utc.iloc[0]); leads = sorted(int(x) for x in ms.lead_h.unique()); L = np.full((len(leads), NG), np.nan)
        for i, ld in enumerate(leads):
            g = ms[ms.lead_h == ld].set_index("site").level_m; L[i] = [g.get(s_, np.nan) for s_ in site]
        B = {key: np.stack([L[i] + TB["observed" if ld == 0 else "forecast"][key][np.digitize(np.nan_to_num(L[i] - norm), EDG), ag] for i, ld in enumerate(leads)]) for key in ("lo", "hi", "elo", "ehi")}
        hours = list(range(-a.before, max(leads) + 1)); ti = tm.get_indexer([issue + pd.Timedelta(hours=h) for h in hours]); obs = np.where((ti >= 0)[None, :], np.asarray(vals[rs][:, np.clip(ti, 0, None)], np.float64), np.nan)
        nc = netCDF4.Dataset(d / "floodmap.nc"); assert [int(x) for x in nc["lead"][:]] == leads; dm = np.zeros((len(leads), len(m2))); df = np.zeros((len(leads), len(f6))); wl7 = None
        if fw6.any() or fw7.any():                                           # the floodway must have been made at every lead of this time, or the blocks would show another map under its name
            assert json.loads(nc.floodway_made_for_leads) == leads, f"{t}: the floodway was not made at every lead"; fj, fi = np.nonzero(fw7); j0, j1, i0, i1 = fj.min(), fj.max() + 1, fi.min(), fi.max() + 1; wl7 = np.full((len(leads), HB * WB), np.nan); buf = np.full((NY, NX), np.nan, np.float32)
        for i in range(len(leads)):
            D = np.ma.filled(nc["depth"][i], np.nan).astype(np.float32)
            with np.errstate(all="ignore"):
                dm[i] = np.nan_to_num(np.nanmax(blocks(np.where(src == 2, D, np.nan)), (1, 3)).ravel()[m2])
                if len(f6):
                    df[i] = np.nan_to_num(np.nanmax(blocks(np.where(fw6, D, np.nan)), (1, 3)).ravel()[f6])
                if wl7 is not None:
                    buf[j0:j1, i0:i1] = np.where(fw7[j0:j1, i0:i1], np.ma.filled(nc["water_level"][i, j0:j1, i0:i1], np.nan), np.nan); wl7[i] = np.nanmean(blocks(buf), (1, 3)).ravel()
            if leads[i] == 6:                                                # check: the depth the page shows for the marsh blocks against the largest of the block in the stored map
                with np.errstate(all="ignore"):
                    want = np.nanmax(blocks(np.where((src == 1) & ~trench, D, np.nan)), (1, 3)).ravel()[mblk]
                page = {}
                for name, w in (("weights as in the product", wt), ("weights in 255 steps", w8.astype(np.float64))):
                    ww = w * np.isfinite(L[i])[nb]; page[name] = np.maximum((ww * np.nan_to_num(L[i])[nb]).sum(1) / np.where(ww.sum(1) > 0, ww.sum(1), np.nan) - np.rint(gr[rep] * 1000) / 1000, 0)
                e = np.abs(page["weights in 255 steps"] - want); f = np.isfinite(e); e0 = np.abs(page["weights as in the product"] - want)[f]
                lines.append(f"{t}: marsh blocks 6 h ahead, page against the largest depth of the block in the stored map: {int(f.sum()):,} compared, within 0.02 m {100 * (e[f] <= 0.02).mean():.1f}% (exact weights {100 * (e0 <= 0.02).mean():.1f}%), within 0.05 m {100 * (e[f] <= 0.05).mean():.1f}%, "
                             f"largest difference {e[f].max():.2f} m; above 0.3 m: page {int((page['weights in 255 steps'][f] > 0.3).sum()) * 0.16:,.0f} km2, map {int((want[f] > 0.3).sum()) * 0.16:,.0f} km2")
        nc.close(); wet = dm.max(0) >= STEP; water = None
        if W is not None:
            x = pd.read_csv(d / "inputs.csv", dtype={"station_id": str}); x["key"] = list(zip(x.source, x.station_id.str.lstrip("0"))); X = np.stack([x[x.lead_h == ld].set_index("key").input_of_the_mapping_model_m.reindex(ckeys).to_numpy() for ld in leads]); assert np.isfinite(X[:, model["used"]]).all(), t
            sm = np.zeros((len(leads), W["n"])); nn = np.zeros((len(leads), W["n"]))
            for s0 in range(0, len(W["sel"]), a.chunk):
                q = slice(s0, s0 + a.chunk); p = np.asarray(predict(model, X[:, model["used"]], W["sel"][q]), np.float64); okc = p > wetm
                for i in range(len(leads)):
                    sm[i] += np.bincount(W["blk"][q], weights=np.where(okc[i], p[i] - W["bed"][q], 0.0), minlength=W["n"]); nn[i] += np.bincount(W["blk"][q], weights=okc[i].astype(np.float64), minlength=W["n"])
            has = (nn >= a.min_cells).all(0); lvw = np.where(has[None, :], sm / np.maximum(nn, 1), np.nan); ENV = None
            if TIE is not None:
                tb, crms = TIE["tb"], TIE["crms"]; far = np.abs((TIE["iss"] - issue) / pd.Timedelta(days=1)) > 3; dd = TIE["diff"][np.asarray(far)].reshape(-1, len(tb))
                with np.errstate(all="ignore"):
                    off = np.where(np.isfinite(dd).sum(0) >= 7, np.nanmedian(dd, 0), np.nan); spread = np.nanquantile(dd, 0.75, 0) - np.nanquantile(dd, 0.25, 0)
                steady = np.isfinite(off) & (spread <= a.steady); off = np.where(steady, off, np.nan)                  # a gauge whose difference moves with the time (a fixed number does not describe it) is not a tie point
                lines.append(f"{t}: tie, gauges with a steady difference (middle half within {a.steady} m): {int(steady[~crms].sum())} of {int((~crms).sum())}, marsh gauges {int(steady[crms].sum())} of {int(crms.sum())}; left out: " + ", ".join(f"{TIE['ids'][g_]} ({spread[g_]:.2f} m)" for g_ in np.flatnonzero(~steady & ~crms)))
                every = np.ones(len(tb), bool); use = every if a.tie_crms else ~crms; F = TIE["carried"](off, use); tix = tm.get_indexer([issue + pd.Timedelta(hours=ld) for ld in leads]); ob = np.where((tix >= 0)[None, :], TIE["VO"][:, np.clip(tix, 0, None)], np.nan).T; raw = lvw[:, tb]

                def loo(use_):                                                 # the difference of every gauge taken from the other gauges only
                    o_ = np.full(len(tb), np.nan)
                    for g_ in range(len(tb)):
                        u_ = use_.copy(); u_[g_] = False; u_ &= tb != tb[g_]; o_[g_] = TIE["carried"](off, u_, np.array([tb[g_]]))[0]
                    return o_
                var = {"as the mapping model gives it": np.zeros(len(tb)), "with the gauge's own difference from the other times (gauges with a steady difference)": off, "difference from the other gauges": loo(~crms)}
                if crms.any():
                    var["difference from the other gauges and the marsh gauges"] = loo(every)
                sc0 = a.tie_scale
                for sc in a.try_scales:
                    a.tie_scale = sc; var[f"difference from the other gauges and the marsh gauges, fading with the distance ({sc:g} km)"] = loo(every)
                a.tie_scale = sc0
                for grp, gm in (("gauges", ~crms), ("marsh gauges in the water", crms)):
                    for name, o_ in var.items():
                        e = (raw + o_[None, :] - ob)[:, gm]; f_ = np.isfinite(e)
                        if f_.any():
                            with np.errstate(all="ignore"):
                                pr = np.sqrt(np.nanmean(e ** 2, 0)); pb = np.nanmean(e, 0); e = e[:, np.isfinite(o_[gm])] if name.startswith("with") else e
                            lines.append(f"{t}: tie, {grp} ({int(f_.any(0).sum())}), {name}: bias {np.nanmean(e):+.2f} m, RMSE {np.sqrt(np.nanmean(e ** 2)):.2f} m, median RMSE of a gauge {np.nanmedian(pr):.2f} m, gauges within 0.1 m on average {int((np.abs(pb) <= 0.1).sum())}, beyond 0.3 m {int((np.abs(pb) > 0.3).sum())}")
                lines.append(f"{t}: tie, added to the water blocks: {np.nanmin(F):+.2f} to {np.nanmax(F):+.2f} m, median {np.nanmedian(F):+.2f} m; gauges with a difference {int(np.isfinite(off[use]).sum())}"); lvw = lvw + F[None, :]
                # the range and the envelope of the water, from the other replayed times (as for the marsh half: observed minus level)
                lo_off = var["difference from the other gauges and the marsh gauges"] if crms.any() else var["difference from the other gauges"]; dfar = TIE["diff"][np.asarray(far)]; nl = len(leads); Rl = dfar - lo_off[None, None, :]; own = dfar - off[None, None, :]
                with np.errstate(all="ignore"):
                    rq = np.array([[np.nanquantile(Rl[:, i], 0.1), np.nanquantile(Rl[:, i], 0.9)] for i in range(nl)]); eh = np.fmax.accumulate(np.nanmax(own, 0), 0); es = np.fmin.accumulate(np.nanmin(own, 0), 0)
                rlo = np.minimum.accumulate(np.minimum(rq[:, 0], 0)); rhi = np.maximum.accumulate(np.maximum(rq[:, 1], 0))       # range of all gauges, by lead: a place between gauges (the difference of the gauge from the other gauges); not on the wrong side of zero, widening with the lead
                eh = np.where(np.isfinite(off)[None, :], np.fmax(eh, 0), np.nan); es = np.where(np.isfinite(off)[None, :], np.fmin(es, 0), np.nan)   # envelope of a gauge, by lead: the largest excess and shortfall it has had with its own difference, up to this lead
                ENV = np.stack([np.fmin(TIE["carried"](es[i], use), rlo[i]) if k_ == 0 else np.fmax(TIE["carried"](eh[i], use), rhi[i]) for i in (0, nl - 1) for k_ in (0, 1)], 1); RNG = (rlo, rhi)   # of a block: that of the gauges around (weights of the tie), at least the range; kept at the forecast time and at the last lead
                eo = ob - (raw + off[None, :]); e2 = ob - (raw + lo_off[None, :]); f1 = np.isfinite(e2); f3 = np.isfinite(eo) & np.isfinite(eh)
                lines.append(f"{t}: water, range of all gauges by lead (0.1/0.9 quantile of observed minus level, the difference of a gauge taken from the other gauges; {int(np.isfinite(Rl).sum()):,} values of the other times): " + ", ".join(f"{rlo[i]:+.2f}/{rhi[i]:+.2f}" for i in range(nl)) + f" m; at this time {100 * ((e2 >= rlo[:, None]) & (e2 <= rhi[:, None]))[f1].mean():.0f}% of {int(f1.sum())} values inside")
                lines.append(f"{t}: water, envelope of a gauge 6 h ahead (largest shortfall/excess with its own difference at the other times): median gauge {np.nanmedian(es[-1]):+.2f}/{np.nanmedian(eh[-1]):+.2f} m, widest {np.nanmin(es[-1]):+.2f}/{np.nanmax(eh[-1]):+.2f} m; at this time {100 * ((eo >= np.fmin(es, rlo[:, None])) & (eo <= np.fmax(eh, rhi[:, None])))[f3].mean():.0f}% of {int(f3.sum())} values at the gauges inside; of a block 6 h ahead: median {np.nanmedian(ENV[:, 2]):+.2f}/{np.nanmedian(ENV[:, 3]):+.2f} m, widest {np.nanmin(ENV[:, 2]):+.2f}/{np.nanmax(ENV[:, 3]):+.2f} m")
                for nm_ in ("8761955", "07374000", "07374525"):
                    if nm_ in TIE["ids"]:
                        g_ = TIE["ids"].index(nm_); lines.append(f"{t}:   gauge {nm_}: difference {off[g_]:+.2f} m, from the other gauges {lo_off[g_]:+.2f} m; envelope 6 h ahead {es[-1, g_]:+.2f}/{eh[-1, g_]:+.2f} m; observed minus level at this time {np.nanmin(eo[:, g_]):+.2f} to {np.nanmax(eo[:, g_]):+.2f} m")
            if wl7 is not None:                                               # water blocks of the floodway: the level of the stored map (from the gauges of the floodway), no range
                fwp = np.isfinite(wl7[:, wb]).all(0); lvw[:, fwp] = wl7[:, wb][:, fwp]; has = has | fwp; out["water_blocks"]["floodway"] = b64(np.packbits(fwp), "u1")
                if ENV is not None:
                    ENV[fwp] = 0
                lines.append(f"{t}: floodway from its gauges: {len(f6):,} land blocks, depth 6 h ahead up to {df[leads.index(6)].max():.2f} m, above 0.3 m {int((df[leads.index(6)] > 0.3).sum()) * 0.16:,.0f} km2; {int(fwp.sum()):,} water blocks, level 6 h ahead {np.nanmin(lvw[leads.index(6), fwp]):.2f} to {np.nanmax(lvw[leads.index(6), fwp]):.2f} m")
            base = np.where(has, np.clip(np.rint(np.nan_to_num(lvw[0]) * 100), -32000, 32000), -32768); dl = np.where(has[None, :], np.clip(np.rint((lvw[1:] - np.rint(lvw[0] * 100) / 100) / 0.02), -127, 127), 0)
            water = {"tied": TIE is not None, "base_cm": b64(base, "<i2"), "delta_2cm": b64(dl.T, "i1"), "observed": []}
            if ENV is not None:
                water.update({"range_lo": rnd(RNG[0]), "range_hi": rnd(RNG[1]), "range_n": int((np.asarray(far) & np.isfinite(TIE["diff"]).any((1, 2))).sum()), "envelope_2cm": b64(np.clip(np.rint(np.nan_to_num(ENV) / 0.02), -127, 127), "i1")})
            back = np.where(has[None, :], np.concatenate([base[None, :] / 100, base[None, :] / 100 + dl * 0.02]), np.nan); er = []; RD = None
            if a.readings and issue > tm[-1]:                                  # a scheduled run: the level observed at the gauges in the water, from the readings a later run saved
                cand = sorted(p_.name for p_ in Path(a.readings).iterdir() if (p_ / "levels.pkl").exists() and t <= p_.name <= (issue + pd.Timedelta(hours=60)).strftime("%Y%m%dT%H"))
                if cand:
                    RD = pd.read_pickle(Path(a.readings) / cand[-1] / "levels.pkl"); water["observed_from_readings_of"] = cand[-1]; hidx = pd.DatetimeIndex([issue + pd.Timedelta(hours=h) for h in hours])
            for g_ in W["gauges"]:
                og = np.where(ti >= 0, np.asarray(vals[g_["row"]][np.clip(ti, 0, None)], np.float64), np.nan) + g_["add"]
                if RD is not None:
                    s_ = RD.get(g_["key"]); og = np.full(len(hours), np.nan)
                    if s_ is not None and len(s_) > 1:
                        s_ = s_[~s_.index.duplicated(keep="first")].sort_index().dropna(); s_.index = s_.index + pd.Timedelta(minutes=30); og = s_.resample("1h").mean().reindex(hidx).to_numpy(np.float64) + g_["add"]
                water["observed"].append(rnd(og)); pg = back[:, np.searchsorted(wb, g_["block"])]
                er += [{"id": g_["id"], "name": g_["name"], "control": g_["control"], "lead": ld, "page": pg[i], "observed": og[hours.index(ld)]} for i, ld in enumerate(leads)]
            if RD is not None:
                last = [h for h, col in zip(hours, zip(*water["observed"])) if any(v is not None for v in col)]; water["observed_until_h"] = max(last) if last else None
                lines.append(f"{t}: observed level of the gauges in the water from the readings saved by the run of {water['observed_from_readings_of']}: {sum(any(v is not None for v in o_) for o_ in water['observed'])} of {len(W['gauges'])} gauges with a value, hours up to {water['observed_until_h']} h after the forecast time")
            er = pd.DataFrame(er); er = er[np.isfinite(er.page) & np.isfinite(er.observed)]; er["e"] = er.page - er.observed
            lines.append(f"{t}: water blocks with a level {int(has.sum()):,} of {W['n']:,}; level {np.nanmin(lvw):.2f} to {np.nanmax(lvw):.2f} m; largest change within 6 h {np.nanmax(np.abs(lvw[1:] - lvw[0])):.2f} m")
            for name, pick in (("gauges in the water, not control points", ~er.control), ("control points", er.control)):
                e = er[pick]
                if len(e):
                    per = e.groupby("id").e.agg(["mean", lambda v: float(np.sqrt((v ** 2).mean()))]); lines.append(f"{t}: page level against observed, {name}: {e.id.nunique()} gauges, {len(e)} values, bias {e.e.mean():+.2f} m, RMSE {np.sqrt((e.e ** 2).mean()):.2f} m; per gauge bias from {per['mean'].min():+.2f} to {per['mean'].max():+.2f} m, median RMSE {per.iloc[:, 1].median():.2f} m")
            for nm in ("Carrollton", "Mississippi River at Baton Rouge, LA", "Mississippi River at Belle Chasse, LA", "Pilottown"):
                e = er[er.name == nm]
                if len(e):
                    lines.append(f"{t}:   {nm}: page {e.page.min():.2f} to {e.page.max():.2f} m, observed {e.observed.min():.2f} to {e.observed.max():.2f} m, bias {e.e.mean():+.2f} m")
        out["cases"][t] = {"issue_utc": issue.strftime("%Y-%m-%d %H:%M"), **({"real_time": True} if issue > tm[-1] else {}), "leads_h": leads, "observed_hours": hours, "level": [rnd(L[:, s]) for s in range(NG)], "lo": [rnd(B["lo"][:, s]) for s in range(NG)], "hi": [rnd(B["hi"][:, s]) for s in range(NG)],
                           "elo": [rnd(B["elo"][:, s]) for s in range(NG)], "ehi": [rnd(B["ehi"][:, s]) for s in range(NG)], "observed": [rnd(obs[s]) for s in range(NG)],
                           "mapping_wet": {"n": int(wet.sum()), "block": b64(m2[wet], "<u4"), "depth": b64(np.clip(np.rint(dm[:, wet].T / STEP), 0, 255), "u1")}}
        if len(f6):
            out["cases"][t]["floodway"] = {"depth": b64(np.clip(np.rint(df.T / STEP), 0, 255), "u1")}
        if water is not None:
            out["cases"][t]["water"] = water
    out["check"] = lines; json.dump(out, sys.stdout, separators=(",", ":")); print(chr(10).join(lines), file=sys.stderr)


if __name__ == "__main__":
    main()
