"""Flood map, Galveston100m: the mapping model of Bao et al. (2025, npj Natural Hazards 2, 71) fitted on a packed run
and on the forecast cycles of the operational model (fit_packed.py with more than one run).

The cycles (--cycles DIR, depth_operational_<cycle>.nc of pack_operational_cycles.py) follow the packed run in the training
hours. As in p2m_paper.py (the Louisiana product) the folds are consecutive fifths of every run. An hour of a cycle for which
the archive holds no values (stored as 0: an ocean-model cell with no water, or no water on any land-model cell) is left out.
The water level at the control points in the cycles is depth - h at the control cells, as in the packed runs.

The regressions are those of p2m_paper.py (the Louisiana product): for every cell an own model, input = water level at the
control points, output = water depth of the cell.
  Type 1   flooded in every training hour              Model-1  linear regression on the whole series
  Type 2   flooded at times                            the best of Model-2 (linear, flooded hours), Model-3 (hurdle) and
                                                       Model-4 (Tobit) by five-fold cross-validation; folds = consecutive fifths of every run
  Type 3   low flood risk: fewer than two folds count  no model
  Type 4   never flooded in the training hours         no model
Which folds count (--fold-rule):
  as_in_the_code     a fold counts if the cell is flooded at some hour of the fold and at some hour of the other four. This is
                     what the code of the paper does (KFold without shuffling, 'kfold_wet >= 2').
  flooded_and_dry    a fold counts if it holds flooded and dry hours (p2m_paper.py, the Louisiana product).
The number of folds under both rules is stored for every cell.
What is set for this domain: every cell uses all control points (--noise 0.12 m assumed error of the inputs, as in the product);
'flooded' = deeper than --wet (0.11 m: the ocean model keeps 0.09 to 0.105 m on a dry cell; the code of the paper takes 0.1 m off
every depth). Cells never deeper than --wet in the training run are not stored. 'Land' for the tables = flooded in fewer than
half of the hours before --dry-before (the days of the run before the storm); written to land.npz for the whole grid.
Input : --runs DIR (depth_<run>.npy, info_<run>.npz, grid.npz), --controls DIR (controls.npz, controls_used.csv), --train-run
Output: --out DIR (new): model.npz in the layout of p2m_paper.py, land.npz, fit_summary.txt
Usage : python fit_packed_runs.py --runs DIR --controls DIR --train-run Harvey --cycles DIR --dry-before "2017-08-21 03:00" --out DIR
"""
from __future__ import annotations

import argparse
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p2m_paper_v3 import MODELS, lin_wet, logit, proj, tobit  # noqa: E402


G: dict = {}                                                               # set before the pool starts; the workers inherit it


def cycle(job):
    path, mode = job; d = netCDF4.Dataset(path); d.set_auto_mask(False); times = d.times.split(";"); nt = len(times); v = d["depth"]; roms = G["roms"]
    good = np.ones(nt, bool); ctl = np.empty((nt, len(G["bj"])), np.float32); out = np.full(roms.shape, -np.inf, np.float32) if mode == "max" else np.empty((nt, len(G["flat"])), np.float32)
    for k in range(nt):
        x = np.asarray(v[k]); good[k] = bool(x[roms].min() > 0.01 and x[~roms].max() > 0); ctl[k] = x[G["bj"], G["bi"]] - G["hc"]
        if mode == "max":
            if good[k]:
                np.maximum(out, x, out=out)
        else:
            out[k] = x.ravel()[G["flat"]]
    d.close(); return Path(path).stem.replace("depth_", ""), times, good, ctl, out


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--controls", required=True); ap.add_argument("--train-run", default="Harvey"); ap.add_argument("--out", required=True)
    ap.add_argument("--dry-before", required=True); ap.add_argument("--wet", type=float, default=0.11); ap.add_argument("--noise", type=float, default=0.12); ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--ridge", type=float, default=1e-6); ap.add_argument("--chunk", type=int, default=40000); ap.add_argument("--threads", type=int, default=32); ap.add_argument("--fold-rule", default="as_in_the_code", choices=["as_in_the_code", "flooded_and_dry"])
    ap.add_argument("--cycles", required=True, help="folder of depth_operational_<cycle>.nc"); ap.add_argument("--max-cycles", type=int, help="for a test: only the first cycles"); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--k", type=int, default=0, help="every cell uses its K nearest control points (0: all)")
    ap.add_argument("--max-cells", type=int, help="for a test: only the first cells"); ap.add_argument("--cells", help="NPZ:key, boolean [y, x]: only these cells get a model (e.g. the prediction area of the paper)")
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time(); R = Path(a.runs); r = a.train_run
    g = np.load(R / "grid.npz"); roms = g["mask_rho"] == 1; NY, NX = roms.shape; info = np.load(R / f"info_{r}.npz"); times = pd.DatetimeIndex(pd.to_datetime(info["times"])); T = len(times)
    c = np.load(Path(a.controls) / "controls.npz"); X = c[f"model_{r}"].astype(np.float64); P = X.shape[1]; assert len(X) == T and np.isfinite(X).all()
    files = sorted(Path(a.cycles).glob("depth_operational_*.nc"))[:a.max_cycles]; assert files, "no cycles"; G.update(roms=roms, bj=c["best_j"].astype(int), bi=c["best_i"].astype(int)); G["hc"] = g["h"][G["bj"], G["bi"]].astype(np.float32)
    with Pool(a.workers) as pool:
        first = pool.map(cycle, [(str(f), "max") for f in files])
    dmax_c = np.maximum.reduce([o[4] for o in first]); nbad = int(sum((~o[2]).sum() for o in first)); del first
    print(f"{len(files)} cycles read once, {nbad} hours without values; cells deeper than {a.wet} m at some hour of the cycles {int((dmax_c > a.wet).sum())}, of them not in {r} {int(((dmax_c > a.wet) & ~(info['dmax'] > a.wet)).sum())}; {time.time() - t00:.0f} s", flush=True)
    ever = (info["dmax"] > a.wet) | (dmax_c > a.wet)
    if a.cells:
        f_, _, key_ = a.cells.rpartition(":"); ever &= np.load(f_)[key_].astype(bool)
    jj, ii = np.where(ever)
    if a.max_cells:
        jj, ii = jj[:a.max_cells], ii[:a.max_cells]
    N = len(jj); flat = jj.astype(np.int64) * NX + ii; G["flat"] = flat; TH = T; Ycs = []; Xcs = []; names = []; first_last = []
    with Pool(a.workers) as pool:
        for name, tms, good, ctl, val in pool.imap(cycle, [(str(f), "values") for f in files]):
            Ycs.append(val[good]); Xcs.append(ctl[good].astype(np.float64)); names.append(name); first_last.append((tms[0], tms[-1]))
    lens = [TH] + [len(x) for x in Xcs]; T = int(sum(lens)); Y = np.empty((T, N), np.float32); k0 = TH
    for v_ in Ycs:
        Y[k0:k0 + len(v_)] = v_; k0 += len(v_)
    del Ycs; Xc = np.concatenate(Xcs); mm = np.load(R / f"depth_{r}.npy", mmap_mode="r")
    print(f"{len(files)} cycles, {T - TH} hours kept, read in {time.time() - t00:.0f} s; water level at the control points in the cycles: lowest {np.round(Xc.min(0), 2).tolist()}, highest {np.round(Xc.max(0), 2).tolist()}; in {r}: lowest {np.round(X.min(0), 2).tolist()}, highest {np.round(X.max(0), 2).tolist()}", flush=True)
    for k in range(TH):
        Y[k] = np.asarray(mm[k]).ravel()[flat]
        if k % 240 == 0:
            print(f"  hour {k} of {TH} of {r} read, {time.time() - t00:.0f} s", flush=True)
    X = np.concatenate([X, Xc]); assert len(X) == T and np.isfinite(X).all() and np.isfinite(Y).all()
    print(f"{N} cells deeper than {a.wet} m at some training hour ({int(ever.sum())} in the grid of {NY * NX}), {P} control points, {T} training hours ({TH} of {r}, {T - TH} of {len(files)} cycles); read in {time.time() - t00:.0f} s", flush=True)
    kpre = int((times < pd.Timestamp(a.dry_before)).sum()); assert kpre >= 48; land = np.ones((NY, NX), bool); land[jj, ii] = (Y[:kpre] > a.wet).mean(0) < 0.5
    np.savez_compressed(out / "land.npz", land=land, rule=f"flooded (deeper than {a.wet} m) in fewer than half of the hours of {r} before {a.dry_before}", hours=kpre)
    fold = np.concatenate([np.minimum(np.arange(n) * a.folds // n, a.folds - 1) for n in lens]); ft = torch.from_numpy(fold); K = a.k or P; q = K + 1; cols = np.zeros((N, K), np.int16); xmean, xstd = X.mean(0), X.std(0); cj, ci = c["best_j"].astype(np.float32), c["best_i"].astype(np.float32)
    for s0 in range(0, N, 500000):                                         # the K nearest control points of every cell (distance in cells of the grid)
        d2 = (jj[s0:s0 + 500000, None] - cj[None, :]) ** 2 + (ii[s0:s0 + 500000, None] - ci[None, :]) ** 2; cols[s0:s0 + 500000] = np.sort(np.argsort(d2, 1, kind="stable")[:, :K], 1)
    key = np.ascontiguousarray(cols).view([("", cols.dtype)] * K).ravel(); _, inv = np.unique(key, return_inverse=True); ng = int(inv.max()) + 1; order = np.argsort(inv, kind="stable"); bounds = np.searchsorted(inv[order], np.arange(ng + 1))
    print(f"{ng} groups of cells with the same {K} control points", flush=True)
    typ = np.zeros(N, np.int8); mdl = np.zeros(N, np.int8); cv = np.full((N, 3), np.nan, np.float32); nval = np.zeros(N, np.int8); nval_code = np.zeros(N, np.int8); nval_dry = np.zeros(N, np.int8)
    B1 = np.zeros((N, q), np.float32); BL = np.zeros((N, q), np.float32); BT = np.zeros((N, q), np.float32); share = np.zeros(N, np.float32); torch.set_num_threads(a.threads)
    todo = [(order[bounds[gk]:bounds[gk + 1]][s0:s0 + a.chunk], gk) for gk in range(ng) for s0 in range(0, bounds[gk + 1] - bounds[gk], a.chunk)]; last = -1; done = 0
    for nchunk, (cs, gk) in enumerate(todo):
        if gk != last:
            cc = cols[cs[0]]; Xd = torch.from_numpy(np.concatenate([np.ones((T, 1)), X[:, cc]], 1).astype(np.float32)); Xs = torch.from_numpy(np.concatenate([np.ones((T, 1)), (X[:, cc] - xmean[cc]) / xstd[cc]], 1).astype(np.float32)); Pinv = proj(Xd, a.noise); last = gk
        done += len(cs); Yg = torch.from_numpy(Y[:, cs]); W = Yg > a.wet; Yt = torch.where(W, Yg, torch.zeros_like(Yg)); share[cs] = W.float().mean(0).numpy()
        alw = W.all(0).numpy(); nev = (~W.any(0)).numpy(); some = ~alw & ~nev
        if alw.any():
            B1[cs[alw]] = (Pinv @ Yg[:, torch.from_numpy(alw)]).T.numpy(); typ[cs[alw]] = 1; mdl[cs[alw]] = 1
        typ[cs[nev]] = 4
        if some.any():
            sm = torch.from_numpy(some); Ws, Ys = W[:, sm], Yt[:, sm]; idx_some = cs[some]
            v_code = torch.stack([Ws[ft == f].any(0) & Ws[ft != f].any(0) for f in range(a.folds)]); v_dry = torch.stack([Ws[ft == f].any(0) & (~Ws[ft == f]).any(0) for f in range(a.folds)])
            nval_code[idx_some] = v_code.sum(0).numpy(); nval_dry[idx_some] = v_dry.sum(0).numpy(); valid = v_code if a.fold_rule == "as_in_the_code" else v_dry; nv = valid.sum(0); el = nv >= 2
            nval[idx_some] = nv.numpy(); typ[idx_some] = np.where(el.numpy(), 2, 3)
            if el.any():
                We, Ye = Ws[:, el], Ys[:, el]; ve = valid[:, el].float(); sse = torch.zeros(3, int(el.sum()))
                for f in range(a.folds):
                    tr, te = ft != f, ft == f
                    b2 = lin_wet(Xd[tr], Ye[tr], We[tr], a.ridge, a.noise); g3 = logit(Xs[tr], We[tr]); b4 = tobit(Xd[tr], Ye[tr], We[tr], a.wet, noise=a.noise)
                    p2 = (Xd[te] @ b2.T).clamp_min(0); p3 = torch.where((Xs[te] @ g3.T) > 0, p2, torch.zeros_like(p2)); p4 = (Xd[te] @ b4.T).clamp_min(0)
                    for k_, p in enumerate((p2, p3, p4)):
                        sse[k_] += ve[f] * ((p - Ye[te]) ** 2).mean(0).sqrt()
                cvr = (sse / ve.sum(0)[None, :]).T.numpy(); ide = idx_some[el.numpy()]; cv[ide] = cvr; mdl[ide] = 2 + np.nanargmin(cvr, 1)
                B1[ide] = lin_wet(Xd, Ye, We, a.ridge, a.noise).numpy(); BL[ide] = logit(Xs, We).numpy(); BT[ide] = tobit(Xd, Ye, We, a.wet, noise=a.noise).numpy()
        if nchunk % max(1, len(todo) // 20) == 0:
            print(f"  cells {done} of {N}, {time.time() - t00:.0f} s", flush=True)
    np.savez_compressed(out / "model.npz", jj=jj.astype(np.int32), ii=ii.astype(np.int32), type=typ, model=mdl, cv_rmse=cv, valid_folds=nval, valid_folds_as_in_the_code=nval_code, valid_folds_flooded_and_dry=nval_dry,
                        flooded_share=share, cols=cols, coef_linear=B1, coef_logit=BL, coef_tobit=BT, xmean=xmean, xstd=xstd, used=np.ones(P, bool), control_station_id=c["station_id"], train_runs=np.array([r] + names), hours_of_the_runs=np.array(lens), wet=a.wet, k=P, noise=a.noise, fold_rule=a.fold_rule)
    ld = land[jj, ii]; km = lambda m: f"{int(m.sum()) / 100:,.0f} km2"; t2 = typ == 2; some_ = (typ == 2) | (typ == 3)
    L = [f"training: {r} ({TH} hours, {times[0]} to {times[-1]}) and {len(files)} forecast cycles of the operational model ({T - TH} hours, {first_last[0][0]} to {first_last[-1][1]}; {nbad} hours without values left out); folds = consecutive fifths of every run; grid {NY * NX / 100:,.0f} km2, of it deeper than {a.wet} m at some hour {km(np.ones(N, bool))}; every cell uses {'all ' + str(P) if not a.k else 'its ' + str(K) + ' nearest of the ' + str(P)} control points; assumed error of the inputs {a.noise} m; folds counted: {a.fold_rule}",
         f"Type 1 (flooded in every hour, Model-1): {km(typ == 1)}",
         f"Type 2 with a model: {km(t2)} - " + "; ".join(f"{MODELS[k]} {km(mdl == k)} ({100 * (mdl == k).sum() / max(t2.sum(), 1):.0f}%)" for k in (2, 3, 4)),
         f"low flood risk (flooded at times, fewer than two folds count; no model): {km(typ == 3)}", f"never flooded in the training hours (no model): {(NY * NX - N) / 100:,.0f} km2",
         f"flooded at times: at least two folds count under 'as_in_the_code' {km(some_ & (nval_code >= 2))}, under 'flooded_and_dry' {km(some_ & (nval_dry >= 2))}",
         f"land ({np.load(out / 'land.npz')['rule']}): {land.sum() / 100:,.0f} km2 of the grid; of it Type 1 {km(ld & (typ == 1))}, Type 2 with a model {km(ld & t2)}, low flood risk {km(ld & (typ == 3))}, never flooded {(land.sum() - ld.sum()) / 100:,.0f} km2",
         f"water: {(~land).sum() / 100:,.0f} km2; of it Type 1 {km(~ld & (typ == 1))}, Type 2 with a model {km(~ld & t2)}, low flood risk {km(~ld & (typ == 3))}",
         "cross-validation RMSE of the Type 2 cells (m), median: " + ", ".join(f"{MODELS[k + 2]} {np.nanmedian(cv[t2, k]):.3f}" for k in range(3)) + f"; of the model chosen {np.nanmedian(np.nanmin(cv[t2], 1)):.3f}; on land {np.nanmedian(np.nanmin(cv[t2 & ld], 1)):.3f}"]
    (out / "fit_summary.txt").write_text("\n".join(L), encoding="utf-8"); print("\n".join(L)); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
