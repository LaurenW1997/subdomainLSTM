"""Flood map: put fits of p2m_paper.py made for different areas together into one mapping model.

The fits must share the training hours (same mean and standard deviation of the control-point levels), the control points, the
number of nearest control points, the 'wet' depth and the assumed error of the inputs; no cell may be in two of them. The cells
are put one after the other; nothing is refitted.
Input : --parts model.npz ...
Output: --out DIR/model.npz and merge_summary.txt
Usage : python p2m_merge_areas.py --parts A/model.npz B/model.npz --out DIR
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

PER_CELL = ("jj", "ii", "type", "model", "cv_rmse", "valid_folds", "cols", "coef_linear", "coef_logit", "coef_tobit")


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--parts", nargs="+", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "model.npz").exists(), f"{out} has a model already"
    Z = [np.load(p, allow_pickle=True) for p in a.parts]; b = Z[0]; L = []
    for p, z in zip(a.parts, Z):
        assert (z["used"] == b["used"]).all() and float(z["wet"]) == float(b["wet"]) and int(z["k"]) == int(b["k"]) and float(z["noise"]) == float(b["noise"]), f"{p}: other settings"
        assert np.allclose(z["xmean"], b["xmean"], rtol=0, atol=1e-9) and np.allclose(z["xstd"], b["xstd"], rtol=0, atol=1e-9), f"{p}: other training hours (mean or standard deviation of the inputs differ)"
        L.append(f"{p}: {len(z['jj'])} cells, with a model {int((z['model'] > 0).sum())}")
    o = {k: np.concatenate([z[k] for z in Z]) for k in PER_CELL}; lin = o["jj"].astype(np.int64) * 100000 + o["ii"]; assert len(np.unique(lin)) == len(lin), "a cell is in two of the fits"
    for k in ("xmean", "xstd", "used", "train_runs", "wet", "k", "noise"):
        o[k] = b[k]
    o["merged_from"] = np.array([str(p) for p in a.parts]); np.savez_compressed(out / "model.npz", **o)
    L.append(f"together: {len(lin)} cells, with a model {int((o['model'] > 0).sum())}; Type 1 {int((o['type'] == 1).sum())}, Type 2 with a model {int((o['type'] == 2).sum())}, low flood risk {int((o['type'] == 3).sum())}, never flooded {int((o['type'] == 4).sum())}")
    (out / "merge_summary.txt").write_text(chr(10).join(L), encoding="utf-8"); print(chr(10).join(L)); print("->", out / "model.npz")


if __name__ == "__main__":
    main()
