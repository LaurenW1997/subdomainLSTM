"""Flood map: a mapping model for the cells that hold water in normal conditions and fall dry in a few training hours only.

p2m_paper.py follows Bao et al. (2025): a cell that is flooded at times gets a model only if two or more of the five folds hold
flooded and dry hours; with fewer it is a 'low-flood-risk location' and gets no model. The rule is meant for land that is hardly
ever flooded. It also catches shallow water (bays 1 to 2 m deep) that is flooded in nearly every hour and falls dry in a few hours
of a storm, when the wind blows the water out: such a cell is water, not a low-flood-risk location, and the map is blank there.

Extension of the rule of the paper (that these cells get a model: decided by the author of the grid, 10 December 2026; how: the
choice made in this program). For every cell of --area, with the training hours, control points and settings of the existing fit:
  flooded in every training hour                     Model-1, as in the paper (type 1)
  flooded in at least --min-flooded of the hours     the three models of the paper for cells flooded at times (Model-2 linear on
                                                     the flooded hours, Model-3 hurdle, Model-4 Tobit); the one with the lowest
                                                     mean RMSE over all five folds is taken - a fold counts whether or not it
                                                     holds dry hours (type 5 in model.npz)
  flooded in fewer hours                             left as it is: low flood risk, no model (type 3)
  never flooded                                      no model (type 4)
Everything else (depths up to --wet count as 0, folds = consecutive fifths of every run, --noise, ridge) is as in p2m_paper.py,
whose functions are used. model.npz has the layout of p2m_paper.py, so p2m_put_together.py can let the cells take these models.

Input : --ida DIR, --sums DIR, --area NPZ[:key] (boolean [lat, lon]), --train-runs RUN ..., --hours DIR, --land eval_<run>.npz
Output: --out DIR (new): model.npz (as p2m_paper.py, plus flooded_share per cell), fit_summary.txt
Usage : python p2m_fit_water_cells_seldom_dry.py --ida DIR --sums DIR --area area.npz --train-runs RUN ... --hours DIR --noise 0.12 --k 30 --out DIR
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapping_fit import grid  # noqa: E402
from p2m_paper_v3 import MODELS, controls, lin_wet, load_depth, logit, proj, tobit  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--ida", required=True); ap.add_argument("--sums", required=True); ap.add_argument("--area", required=True); ap.add_argument("--train-runs", nargs="+", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--land"); ap.add_argument("--hours"); ap.add_argument("--k", type=int, default=30); ap.add_argument("--wet", type=float, default=0.05); ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--noise", type=float, default=0.0); ap.add_argument("--ridge", type=float, default=1e-6); ap.add_argument("--chunk", type=int, default=20000); ap.add_argument("--threads", type=int, default=32)
    ap.add_argument("--min-flooded", type=float, default=0.5, help="share of the training hours in which a cell must be flooded to get a model here (default 0.5: the dry hours are the rare ones)")
    a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; out.mkdir(parents=True); t00 = time.time()
    ida, sums = Path(a.ida), Path(a.sums); h, roms, lat, lon = grid(ida); f, _, key = a.area.partition(":"); area = np.load(f)[key or "area"].astype(bool); jj, ii = np.where(area); N = len(jj); assert N > 0, "no cell in the area"
    c, used = controls(sums); P = int(used.sum()); assert a.k == P, "this program is for the mapping model in which every cell uses all control points"
    Xr = [np.load(sums / f"sums_{r}.npz")["X"][:, used] for r in a.train_runs]
    keep = [np.load(Path(a.hours) / f"hours_{r}.npy").astype(bool) if a.hours and (Path(a.hours) / f"hours_{r}.npy").exists() else np.ones(len(x), bool) for r, x in zip(a.train_runs, Xr)]
    assert all(len(k) == len(x) and k.sum() >= a.folds for k, x in zip(keep, Xr)), "an hours file does not fit its run or leaves fewer hours than folds"
    X = np.concatenate([x[k] for x, k in zip(Xr, keep)]).astype(np.float64)
    Y = np.concatenate([load_depth(ida, r, h, roms, jj, ii)[k] for r, k in zip(a.train_runs, keep)]); T = len(X); assert Y.shape[0] == T
    fold = np.concatenate([np.minimum(np.arange(n) * a.folds // n, a.folds - 1) for n in [int(k.sum()) for k in keep]]); ft = torch.from_numpy(fold)
    print(f"{N} cells, {P} control points, {T} training hours of {len(a.train_runs)} run(s); loaded in {time.time() - t00:.0f} s", flush=True)
    cols = np.tile(np.arange(P, dtype=np.int16), (N, 1)); xmean, xstd = X.mean(0), X.std(0); q = P + 1; torch.set_num_threads(a.threads)
    Xd = torch.from_numpy(np.concatenate([np.ones((T, 1)), X], 1).astype(np.float32)); Xs = torch.from_numpy(np.concatenate([np.ones((T, 1)), (X - xmean) / xstd], 1).astype(np.float32)); Pinv = proj(Xd, a.noise)
    typ = np.zeros(N, np.int8); mdl = np.zeros(N, np.int8); cv = np.full((N, 3), np.nan, np.float32); nval = np.zeros(N, np.int8); share = np.zeros(N, np.float32)
    B1 = np.zeros((N, q), np.float32); BL = np.zeros((N, q), np.float32); BT = np.zeros((N, q), np.float32)
    for s0 in range(0, N, a.chunk):
        cs = np.arange(s0, min(s0 + a.chunk, N)); Yg = torch.from_numpy(Y[:, cs]); W = Yg > a.wet; Yt = torch.where(W, Yg, torch.zeros_like(Yg)); sh = W.float().mean(0).numpy(); share[cs] = sh
        alw = W.all(0).numpy(); nev = (~W.any(0)).numpy(); some = ~alw & ~nev; take = some & (sh >= a.min_flooded)
        if alw.any():                                                      # flooded in every hour: Model-1, as in the paper
            B1[cs[alw]] = (Pinv @ Yg[:, torch.from_numpy(alw)]).T.numpy(); typ[cs[alw]] = 1; mdl[cs[alw]] = 1
        typ[cs[nev]] = 4; typ[cs[some & ~take]] = 3
        nval[cs] = torch.stack([W[ft == f].any(0) & (~W[ft == f]).any(0) for f in range(a.folds)]).sum(0).numpy()
        if take.any():
            tk = torch.from_numpy(take); We, Ye = W[:, tk], Yt[:, tk]; sse = torch.zeros(3, int(take.sum()))
            for f in range(a.folds):                                       # every fold counts
                tr, te = ft != f, ft == f
                b2 = lin_wet(Xd[tr], Ye[tr], We[tr], a.ridge, a.noise); g3 = logit(Xs[tr], We[tr]); b4 = tobit(Xd[tr], Ye[tr], We[tr], a.wet, noise=a.noise)
                p2 = (Xd[te] @ b2.T).clamp_min(0); p3 = torch.where((Xs[te] @ g3.T) > 0, p2, torch.zeros_like(p2)); p4 = (Xd[te] @ b4.T).clamp_min(0)
                for k_, p in enumerate((p2, p3, p4)):
                    sse[k_] += ((p - Ye[te]) ** 2).mean(0).sqrt()
            cvr = (sse / a.folds).T.numpy(); ide = cs[take]; cv[ide] = cvr; mdl[ide] = 2 + np.nanargmin(cvr, 1); typ[ide] = 5
            B1[ide] = lin_wet(Xd, Ye, We, a.ridge, a.noise).numpy(); BL[ide] = logit(Xs, We).numpy(); BT[ide] = tobit(Xd, Ye, We, a.wet, noise=a.noise).numpy()
        print(f"  cells {cs[-1] + 1} of {N}, {time.time() - t00:.0f} s", flush=True)
    assert np.isfinite(B1).all() and np.isfinite(BL).all() and np.isfinite(BT).all(), "a coefficient is not finite"
    np.savez_compressed(out / "model.npz", jj=jj.astype(np.int32), ii=ii.astype(np.int32), type=typ, model=mdl, cv_rmse=cv, valid_folds=nval, cols=cols, coef_linear=B1, coef_logit=BL, coef_tobit=BT, xmean=xmean, xstd=xstd,
                        used=used, train_runs=np.array(a.train_runs), wet=a.wet, k=a.k, noise=a.noise, flooded_share=share, min_flooded=a.min_flooded)
    land = np.load(a.land)["dmax_no_storm"][jj, ii] <= 0.1 if a.land else np.zeros(N, bool); om = roms[jj, ii]; km = lambda m: f"{int(m.sum()) / 100:,.0f} km2"; t5 = typ == 5
    runs_txt = ", ".join(a.train_runs) if len(a.train_runs) <= 14 else ", ".join(a.train_runs[:12]) + f", ... ({len(a.train_runs)} runs, listed in model.npz)"
    qs = lambda v: ", ".join(f"{x:.3f}" for x in np.percentile(v, [0, 5, 25, 50, 75, 95, 100])) if len(v) else "-"
    L = [f"training: {runs_txt} ({T} hours" + (f", hours chosen by {a.hours}" if a.hours else "") + f"); cells {km(np.ones(N, bool))}, of them of the ocean model {km(om)}, land (dry in the run without a hurricane) {km(land)}; every cell uses all {P} control points; flooded = deeper than {a.wet} m; assumed error of the inputs {a.noise} m",
         f"share of the training hours in which a cell is flooded (minimum, 5%, 25%, median, 75%, 95%, maximum): {qs(share)}",
         f"flooded in every hour (Model-1, as in the paper): {km(typ == 1)}",
         f"flooded in at least {a.min_flooded:.0%} of the hours, model chosen over all five folds: {km(t5)} - " + "; ".join(f"{MODELS[k]} {km(t5 & (mdl == k))} ({100 * (t5 & (mdl == k)).sum() / max(t5.sum(), 1):.0f}%)" for k in (2, 3, 4)),
         f"  of them with no fold / one fold holding flooded and dry hours: {km(t5 & (nval == 0))} / {km(t5 & (nval == 1))}; share of flooded hours of these cells: {qs(share[t5])}",
         f"flooded in fewer hours, left without a model (low flood risk): {km(typ == 3)}", f"never flooded in the training hours (no model): {km(typ == 4)}",
         "cross-validation RMSE over all five folds (m), median: " + ", ".join(f"{MODELS[k + 2]} {np.nanmedian(cv[t5, k]):.3f}" for k in range(3)) + f"; of the model chosen: median {np.nanmedian(np.nanmin(cv[t5], 1)):.3f}, 95% of the cells below {np.nanpercentile(np.nanmin(cv[t5], 1), 95):.3f}" if t5.any() else "no cell got a model here"]
    (out / "fit_summary.txt").write_text(chr(10).join(L), encoding="utf-8"); print(chr(10).join(L)); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
