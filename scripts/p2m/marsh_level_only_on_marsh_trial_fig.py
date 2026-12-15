"""Figure of marsh_level_only_on_marsh_trial.py: the marsh level kept only on ground below 1 m, the mapping model on the other cells.

Top two rows: lower Pearl River, depth 6 h ahead at two valid times: numerical model, product, and the rule of the trial
(fields of pearl_river_block_check.py; the rule is applied here: inside the outline, product where the ground of the grid is
below 1 m, mapping model alone elsewhere).
Bottom: area deeper than 0.3 m on ground of 1 m or more inside the area with the marsh level, lower Pearl River block and
whole grid (against_numerical_model.csv of the trial).
Usage : python marsh_level_only_on_marsh_trial_fig.py --block DIR --trial DIR --issues 20240911T00 20240912T12 --out PNG
"""
import argparse, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--block", required=True); ap.add_argument("--trial", required=True); ap.add_argument("--issues", nargs=2, required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
z = np.load(f"{a.block}/block.npz"); la, lo, src, gr = z["lat"], z["lon"], z["source"], z["ground"].astype(float); blk = src == 1; water = z["ocean_model"] | (src == 4)
RULE = "ground below 1.0 m"; NAME = {"numerical model": "Numerical model (hindcast of Francine)", "product": "Product (marsh level on every cell of the outline)", RULE: "Marsh level only on ground below 1 m,\nmapping model on the other cells"}
COL = {"numerical model": "#1f5fa8", "product": "#d6450c", RULE: "#2a8f5b"}
bounds = [0.05, 0.3, 0.5, 1, 1.5, 2, 3]; cm = ListedColormap(["#d6e6f5", "#a9cbe8", "#74a9d8", "#4a86c5", "#2f62a8", "#12265e"]); cm.set_under("#f2f2ee"); cm.set_bad("white")
fig = plt.figure(figsize=(15.5, 15.5)); gs = fig.add_gridspec(3, 6, height_ratios=[1, 1, 0.62], hspace=0.32, wspace=0.5); asp = 1 / np.cos(np.deg2rad(float(la.mean())))
for r, iss in enumerate(a.issues):
    t = pd.Timestamp(iss) + pd.Timedelta(hours=6); P = z[f"{iss} | product"].astype(float); M = z[f"{iss} | mapping model alone"].astype(float)
    F = {"numerical model": z[f"{iss} | numerical model"].astype(float), "product": P, RULE: np.where(blk & (gr >= 1.0), M, P)}
    for c, (n, v) in enumerate(F.items()):
        x = fig.add_subplot(gs[r, 2 * c:2 * c + 2]); im = x.pcolormesh(lo, la, np.ma.masked_invalid(np.where(water, np.nan, v)), cmap=cm, norm=BoundaryNorm(bounds, cm.N), shading="auto", rasterized=True)
        x.contour(lo, la, blk.astype(float), levels=[0.5], colors="black", linewidths=0.9); x.set_aspect(asp); x.set_title(f"{NAME[n]}\nvalid {t:%d %b %Y %H} UTC", fontsize=11.5); x.set_xlabel("longitude"); x.set_ylabel("latitude")
        if r == 0 and c == 0:
            x.plot([], [], color="black", lw=0.9, label="area where the product uses the marsh level"); x.legend(loc="lower left", fontsize=9)
cax = fig.add_axes([0.92, 0.47, 0.012, 0.36]); fig.colorbar(im, cax=cax, extend="both", label="depth on land (m)")
A = pd.read_csv(f"{a.trial}/against_numerical_model.csv"); A = A[(A.lead_h == 6) & A.ground.isin(["ground 1 to 2 m", "ground 2 m or more"])]
for c, (area, ttl) in enumerate((("lower Pearl River block", "Lower Pearl River block"), ("whole area with the marsh level", "Whole area with the marsh level (all marsh gauges of the grid)"))):
    B = A[A.area == area]; km2 = B.drop_duplicates("ground").km2.sum(); x = fig.add_subplot(gs[2, 3 * c:3 * c + 3]); S = B.groupby(["valid_time", "rule"])[["deeper_than_0.3m_km2", "numerical_model_deeper_than_0.3m_km2"]].sum().reset_index(); t = pd.to_datetime(sorted(S.valid_time.unique()))
    x.plot(t, S[S.rule == "product"].sort_values("valid_time")["numerical_model_deeper_than_0.3m_km2"], color=COL["numerical model"], lw=2, marker="o", ms=5, label="Numerical model")
    for n in ("product", RULE):
        x.plot(t, S[S.rule == n].sort_values("valid_time")["deeper_than_0.3m_km2"], color=COL[n], lw=2, marker="o", ms=5, label="Product" if n == "product" else "Marsh level only on ground below 1 m")
    x.set_title(f"{ttl}\nground of 1 m or more: {km2:.0f} km$^2$", fontsize=11.5); x.set_ylabel("area deeper than 0.3 m (km$^2$)"); x.grid(alpha=0.3); x.set_ylim(bottom=0); x.set_xlabel("valid time, 6 h ahead (UTC)"); x.set_xticks(t); x.set_xticklabels([f"{u:%d %b}\n{u:%H}" for u in t], fontsize=9)
    if c == 0:
        x.legend(fontsize=10, frameon=False)
fig.suptitle("Hurricane Francine (September 2024), trial: the marsh level fitted on observations kept only on ground below 1 m (NAVD88)\nDepth 6 h ahead, member with the wind and rain of HRRR; the numerical model is the hindcast, not an observation; the product is not changed", fontsize=13, y=0.945)
fig.savefig(a.out, dpi=160, bbox_inches="tight"); print("->", a.out)
