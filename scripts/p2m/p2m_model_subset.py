"""Flood map: the cells of an area taken out of a mapping model of p2m_paper.py (nothing refitted).

Input : --model model.npz, --area NPZ (area [lat, lon], boolean)
Output: --out DIR/model.npz (the same arrays for the cells of the area only) and subset_summary.txt
Usage : python p2m_model_subset.py --model A/model.npz --area area.npz --out DIR
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--area", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "model.npz").exists(), f"{out} has a model already"
    z = np.load(a.model, allow_pickle=True); area = np.load(a.area)["area"].astype(bool); jj, ii = z["jj"], z["ii"]; N = len(jj); sel = np.where(area[jj, ii])[0]; assert len(sel) == int(area.sum()), "cells of the area are missing in the model"
    o = {}
    for k in z.files:
        if k in ("merged_from", "composed_from", "cells_from_other"):
            continue
        v = z[k]; o[k] = v[sel] if v.ndim >= 1 and v.shape[0] == N else v
    o["subset_of"] = np.array(str(a.model)); np.savez_compressed(out / "model.npz", **o)
    s = f"{a.model}: {N} cells; in {a.area}: {len(sel)} cells, with a model {int((o['model'] > 0).sum())}"; (out / "subset_summary.txt").write_text(s, encoding="utf-8"); print(s); print("->", out / "model.npz")


if __name__ == "__main__":
    main()
