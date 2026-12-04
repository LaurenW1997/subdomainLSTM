"""Flood map, a trial: take the steps out of the water level of the mapping model at the borders between sets of control points.

Every cell of the mapping model takes its 8 nearest control points; where the set changes the regression changes, and far from
the control points the water level jumps there (straight borders in the maps). Trial of a transition across the borders, on the
water only, on the peak level in blocks of 400 m (fields.npz of p2m_paper_format.py) - not yet the hourly maps at 100 m:
  1. S = the level averaged over the water blocks around (Gaussian, standard deviation --width / 2 km; blocks without water or
     without a model do not count);
  2. blocks whose level stands more than --apart m from S (a river between levees beside a lake) are left as they are and
     taken out of the average, and S is computed again without them;
  Only the sea is treated: the largest connected body of water of the ocean model (the Gulf with the bays and lakes open to
  it). Ponds and lakes shut off by land keep their level - they have levels of their own and must not be averaged together.
  3. new level = w S + (1 - w) level, w = 1 on a border, falling to 0 at --width km from it. Away from the borders nothing changes.
Nothing is fitted; the numerical model is used only to score the result.
Scores, water blocks with a model, by inside / outside the area the control points surround: RMSE of the peak level against the
numerical model, and the step between neighbouring blocks across a border.
Input : --dir DIR (fields.npz), --name input series, --groups control_point_groups_400m.npz, --grid grid_coarse_400m.npz, --widths KM ...
Output: --out PREFIX -> PREFIX.csv, PREFIX.png (level and difference before and after, for --show KM)
Usage : python p2m_blend_borders_trial.py --dir DIR --name "fed with observed levels" --groups FILE --grid FILE --storm "Hurricane Ida (2021)" --widths 5 10 20 --show 10 --out PREFIX
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from scipy.ndimage import distance_transform_edt, gaussian_filter, label

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10, "axes.titlesize": 11.5, "axes.linewidth": 0.6})
LEV = LinearSegmentedColormap.from_list("green", ["#eef7f1", "#bfe5d2", "#6cc7a1", "#1baf7a", "#0f7a56", "#084a35"]); DIV = LinearSegmentedColormap.from_list("paper", ["#7f7fff", "#ffffff", "#e0606a"])
KM = 0.4                                                                                                        # size of a block


def average(L, ok, sigma):
    num = gaussian_filter(np.where(ok, L, 0.0), sigma, mode="constant"); den = gaussian_filter(ok.astype(np.float64), sigma, mode="constant")
    with np.errstate(all="ignore"):
        return np.where(den > 1e-6, num / den, np.nan)


def blend(L, dist_km, width, apart, where):
    ok = np.isfinite(L) & where; sigma = width / 2 / KM; S = average(L, ok, sigma); use = ok & (np.abs(L - S) <= apart); S = average(L, use, sigma)
    w = np.clip(1 - dist_km / width, 0, 1); return np.where(use & np.isfinite(S), w * S + (1 - w) * L, L), int((ok & ~use).sum())


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--name", required=True); ap.add_argument("--groups", required=True); ap.add_argument("--grid", required=True); ap.add_argument("--storm", required=True)
    ap.add_argument("--widths", type=float, nargs="+", default=[5, 10, 20]); ap.add_argument("--show", type=float, default=10); ap.add_argument("--apart", type=float, default=0.5); ap.add_argument("--isobath", type=float, default=200.0); ap.add_argument("--out", required=True)
    a = ap.parse_args(); z = np.load(Path(a.dir) / "fields.npz"); g = np.load(a.groups)["group"]; G = np.load(a.grid); lon, lat = z["lon"], z["lat"]
    cell = (z["cell_share"] > 0) & (z["area_share"] >= 0.5); water = ~(z["land_share"] >= 0.5) & cell; lab, _ = label(water & (G["ocean_model_share"] > 0.5)); cnt = np.bincount(lab.ravel()); cnt[0] = 0; sea = lab == cnt.argmax()   # the sea: the largest connected body of water of the ocean model
    L = np.where(water, z[f"level | {a.name}"], np.nan).astype(np.float64); N = np.where(water, z["level | numerical model"], np.nan).astype(np.float64)
    bx = np.zeros(g.shape, bool); bx[:, :-1] |= g[:, :-1] != g[:, 1:]; bx[:-1, :] |= g[:-1, :] != g[1:, :]; dist = distance_transform_edt(~bx) * KM; inside = z["hull_share"] >= 0.5
    R = {"water outside the area the control points surround": ~inside, "water inside it": inside, "all water": np.ones(g.shape, bool), "the sea (the connected water of the ocean model), outside the area": sea & ~inside, "the sea, inside the area": sea & inside}
    print(f"water blocks {water.sum() * KM * KM:.0f} km2, of them the sea (largest connected body of water of the ocean model) {sea.sum() * KM * KM:.0f} km2"); rows = []; keep = {}

    def score(F, label, left):
        for nm, m in R.items():
            ok = m & np.isfinite(F) & np.isfinite(N); d = F - N; sx = np.abs(d[:, 1:] - d[:, :-1]); pair = ok[:, 1:] & ok[:, :-1]; cross = (g[:, 1:] != g[:, :-1]) & pair
            rows.append({"storm": a.storm, "input": a.name, "transition": label, "region": nm, "area_km2": ok.sum() * KM * KM, "rmse_m": float(np.sqrt((d[ok] ** 2).mean())), "mean_difference_m": float(d[ok].mean()),
                         "step_across_a_border_median_m": float(np.median(sx[cross])), "step_across_a_border_90th_percentile_m": float(np.percentile(sx[cross], 90)), "step_across_a_border_largest_m": float(sx[cross].max()),
                         "changed_by_more_than_0.05m_km2": float((np.abs(F - L)[ok] > 0.05).sum() * KM * KM), "largest_change_m": float(np.nanmax(np.abs(F - L)[ok])), "blocks_left_as_they_are": left})

    score(L, "none", 0)
    for wd in a.widths:
        F, left = blend(L, dist, wd, a.apart, sea); score(F, f"{wd:g} km", left); keep[wd] = F
    T = pd.DataFrame(rows); T.to_csv(a.out + ".csv", index=False); pd.set_option("display.width", 250); print(T.drop(columns=["storm", "input"]).round(3).to_string(index=False))
    F = keep[a.show]; ch = np.abs(F - L); ch[~np.isfinite(ch)] = 0; top = np.argsort(ch.ravel())[::-1][:8]
    print("largest changes with", a.show, "km:", [(round(float(lat[j]), 2), round(float(lon[i]), 2), round(float(L[j, i]), 2), round(float(F[j, i]), 2), round(float(N[j, i]), 2)) for j, i in zip(*np.unravel_index(top, ch.shape))], "(lat, lon, before, after, numerical model)")
    fig, ax = plt.subplots(2, 2, figsize=(15.5, 9.4)); kw = dict(origin="lower", extent=[lon[0], lon[-1], lat[0], lat[-1]], aspect=1 / np.cos(np.deg2rad(29.9)), interpolation="nearest")
    for r, (fa, fb, cm, v0, v1) in enumerate(((L, F, LEV, -0.5, 2.5), (L - N, F - N, DIV, -1.5, 1.5))):
        for c, f in enumerate((fa, fb)):
            x = ax[r, c]; x.set_facecolor("#f1efe8"); im = x.imshow(f, cmap=cm, vmin=v0, vmax=v1, **kw); x.contour(lon, lat, np.where(G["ocean_model_share"] > 0.5, G["ocean_depth"], 0.0), levels=[a.isobath], colors="#333333", linewidths=0.7)
            x.set_xlim(lon[0], lon[-1]); x.set_ylim(lat[0], lat[-1]); x.tick_params(length=2.5, width=0.5, labelsize=8.5)
            if c:
                x.set_yticklabels([])
            x.set_title(("(a) Mapping model, as it is" if c == 0 else f"(b) Mapping model with a transition of {a.show:g} km across the borders") if r == 0 else ("(c) (a) − numerical model" if c == 0 else "(d) (b) − numerical model"))
        cb = fig.colorbar(im, cax=fig.add_axes([0.2, 0.515 - 0.455 * r, 0.6, 0.014]), orientation="horizontal", extend="both"); cb.outline.set_linewidth(0.4); cb.ax.tick_params(labelsize=8.5, length=2)
        cb.set_label("peak water level on water (m above the level zero of the numerical model)" if r == 0 else "difference of the peak level (m); colour scale as in Fig. 4 of Bao et al. (2025)", fontsize=9.3)
    q = lambda lab, reg, col: float(T[(T.transition == lab) & (T.region == reg)][col].iloc[0]); o = "water outside the area the control points surround"; s = f"{a.show:g} km"
    fig.suptitle(f"{a.storm}: a trial of a transition across the borders between sets of control points (the sea only, peak level, blocks of 400 m)\n"
                 f"Water outside the area the control points surround: RMSE against the numerical model {q('none', o, 'rmse_m'):.3f} → {q(s, o, 'rmse_m'):.3f} m; "
                 f"step across a border, one in ten above {q('none', o, 'step_across_a_border_90th_percentile_m'):.3f} → {q(s, o, 'step_across_a_border_90th_percentile_m'):.3f} m", fontsize=12, y=0.985, va="top", linespacing=1.3)
    fig.subplots_adjust(left=0.04, right=0.99, top=0.9, bottom=0.115, wspace=0.03, hspace=0.36); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")


if __name__ == "__main__":
    main()
