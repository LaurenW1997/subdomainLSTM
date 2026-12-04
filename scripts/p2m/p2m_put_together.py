"""Flood map: put fits of p2m_paper.py made for parts of an area together into one mapping model, and let marked cells take
their model from other fits - in one step and one file (p2m_merge_areas.py followed by p2m_compose.py writes a full copy of the
model at every step).

  --parts   fits of the parts of the area: same training hours, control points, number of control points per cell, 'wet' depth
            and assumed error of the inputs; no cell in two of them. The cells are put one after the other, nothing is refitted.
  --other, --cells (pairs)   a run whose own grid differs from the Ida grid at some cells gives a wrong depth there, so those
            cells must not learn from that run: the cells marked in --cells take the model of the fit --other, made without
            that run (it may hold only those cells). Linear and Tobit coefficients act on the control-point levels themselves
            and are copied; the logistic regression acts on levels standardised with the mean and standard deviation of the
            training hours, which differ between the fits, and its coefficients are converted exactly to those of the parts.
With --check N the result is read again and N cells of every source are compared with their source (coefficients; for the
logistic regression its value for random inputs).
Input : --parts model.npz ..., --other model.npz ..., --cells NPZ[:key] ... (boolean [lat, lon]; key 'area' if none is given)
Output: --out DIR/model.npz and put_together_summary.txt
Usage : python p2m_put_together.py --parts A/model.npz B/model.npz --other C/model.npz --cells area_c.npz:area --out DIR --check 2000
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

PER_CELL = ("jj", "ii", "type", "model", "cv_rmse", "valid_folds", "cols", "coef_linear", "coef_logit", "coef_tobit")
TAKEN = ("type", "model", "cv_rmse", "valid_folds", "coef_linear", "coef_logit", "coef_tobit")
NAMES = {1: "Type 1", 2: "Type 2 with a model", 3: "low flood risk", 4: "never flooded"}


def place(jj, ii, oj, oi, NX):
    """Position in the other fit (oj, oi) of the cells (jj, ii)."""
    lo = oj.astype(np.int64) * NX + oi; order = np.argsort(lo); lb = jj.astype(np.int64) * NX + ii; pos = np.searchsorted(lo[order], lb)
    assert (pos < len(order)).all() and (lo[order][np.minimum(pos, len(order) - 1)] == lb).all(), "the other fit lacks some of the cells"; return order[pos]


def logit_to(g, c, mo, so, mb, sb):
    """Coefficients of a logistic regression on levels standardised with (mo, so), rewritten for levels standardised with (mb, sb)."""
    g = g.astype(np.float64); g2 = g.copy(); g2[:, 1:] = g[:, 1:] * sb[c] / so[c]; g2[:, 0] = g[:, 0] + (g[:, 1:] * (mb[c] - mo[c]) / so[c]).sum(1); return g2


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--parts", nargs="+", required=True); ap.add_argument("--other", nargs="*", default=[]); ap.add_argument("--cells", nargs="*", default=[]); ap.add_argument("--out", required=True); ap.add_argument("--check", type=int, default=0)
    a = ap.parse_args(); assert len(a.other) == len(a.cells), "--other and --cells go in pairs"; out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "model.npz").exists(), f"{out} has a model already"
    Z = [np.load(p, allow_pickle=True) for p in a.parts]; b = Z[0]; L = []
    for p, z in zip(a.parts, Z):
        assert (z["used"] == b["used"]).all() and float(z["wet"]) == float(b["wet"]) and int(z["k"]) == int(b["k"]) and float(z["noise"]) == float(b["noise"]), f"{p}: other settings"
        assert np.allclose(z["xmean"], b["xmean"], rtol=0, atol=1e-9) and np.allclose(z["xstd"], b["xstd"], rtol=0, atol=1e-9), f"{p}: other training hours (mean or standard deviation of the inputs differ)"
        L.append(f"{p}: {len(z['jj'])} cells, with a model {int((z['model'] > 0).sum())}")
    o = {k: np.concatenate([z[k] for z in Z]) for k in PER_CELL}; N = len(o["jj"]); NX = int(o["ii"].max()) + 1; lin = o["jj"].astype(np.int64) * NX + o["ii"]; assert len(np.unique(lin)) == N, "a cell is in two of the fits"
    for k in ("xmean", "xstd", "used", "train_runs", "wet", "k", "noise"):
        o[k] = b[k]
    mb, sb = o["xmean"], o["xstd"]; taken = np.full(N, -1, np.int8); n1 = int((o["model"] > 0).sum())
    for n, (f, cs) in enumerate(zip(a.other, a.cells)):
        O = np.load(f, allow_pickle=True); cf, _, key = cs.partition(":"); mask = np.load(cf)[key or "area"].astype(bool); sel = np.where(mask[o["jj"], o["ii"]])[0]
        assert (O["used"] == o["used"]).all() and float(O["wet"]) == float(o["wet"]) and int(O["k"]) == int(o["k"]) and float(O["noise"]) == float(o["noise"]), f"{f}: other settings"; assert (taken[sel] < 0).all(), f"{cs}: a cell is marked twice"
        so_ = place(o["jj"][sel], o["ii"][sel], O["jj"], O["ii"], NX); assert (o["cols"][sel] == O["cols"][so_]).all(), "a cell does not have the same control points in the two fits"; before = {k: o[k][sel].copy() for k in ("type", "model")}
        for k in TAKEN:
            o[k][sel] = O[k][so_]
        o["coef_logit"][sel] = logit_to(O["coef_logit"][so_], o["cols"][sel].astype(int), O["xmean"], O["xstd"], mb, sb).astype(o["coef_logit"].dtype); taken[sel] = n
        L += [f"cells of {cs} take the model of {f} (trained on {len(O['train_runs'])} runs): {len(sel)} cells ({int(mask.sum())} marked on the grid)",
              "  their type before -> after: " + "; ".join(f"{NAMES[t]}: {int((before['type'] == t).sum())} -> {int((o['type'][sel] == t).sum())}" for t in (1, 2, 3, 4)) + f"; with a model {int((before['model'] > 0).sum())} -> {int((o['model'][sel] > 0).sum())}"]
    o["put_together_from"] = np.array([str(p) for p in a.parts]); o["taken_from"] = np.array([str(f) for f in a.other]); o["cell_taken_from"] = taken; np.savez_compressed(out / "model.npz", **o)
    L.append(f"together: {N} cells, {int(o['k'])} control points per cell, with a model {int((o['model'] > 0).sum())} ({n1} before the marked cells took their models); Type 1 {int((o['type'] == 1).sum())}, Type 2 with a model {int((o['type'] == 2).sum())}, low flood risk {int((o['type'] == 3).sum())}, never flooded {int((o['type'] == 4).sum())}")
    if a.check:
        M = np.load(out / "model.npz", allow_pickle=True); R = {k: M[k] for k in PER_CELL}; tk = M["cell_taken_from"]; rng = np.random.default_rng(1); s0 = 0; worst = 0.0
        for p, z in zip(a.parts, Z):
            n = len(z["jj"]); pick = rng.choice(n, min(a.check, n), replace=False); pick = pick[tk[s0 + pick] < 0]
            for k in PER_CELL:
                x, y = R[k][s0 + pick], z[k][pick]; assert np.array_equal(x, y, equal_nan=True), f"check failed: {p}, {k}"
            s0 += n
        for n, f in enumerate(a.other):
            O = np.load(f, allow_pickle=True); sel = np.where(tk == n)[0]; sel = rng.choice(sel, min(a.check, len(sel)), replace=False); so_ = place(R["jj"][sel], R["ii"][sel], O["jj"], O["ii"], NX)
            for k in TAKEN:
                if k != "coef_logit":
                    assert np.array_equal(R[k][sel], O[k][so_], equal_nan=True), f"check failed: {f}, {k}"
            c = R["cols"][sel].astype(int); X = rng.normal(0.3, 0.8, (50, len(mb))); v1 = O["coef_logit"][so_][:, :1].T + np.einsum("tnk,nk->tn", (X[:, c] - O["xmean"][c][None]) / O["xstd"][c][None], O["coef_logit"][so_][:, 1:].astype(np.float64))
            v2 = R["coef_logit"][sel][:, :1].T + np.einsum("tnk,nk->tn", (X[:, c] - mb[c][None]) / sb[c][None], R["coef_logit"][sel][:, 1:].astype(np.float64)); worst = max(worst, float(np.abs(v1 - v2).max()))
        L.append(f"check: {a.check} cells of every part and of every other fit read again from the file: coefficients equal; logistic regression of the marked cells for random inputs, largest difference {worst:.2e}")
    (out / "put_together_summary.txt").write_text(chr(10).join(L), encoding="utf-8"); print(chr(10).join(L)); print("->", out / "model.npz")


if __name__ == "__main__":
    main()
