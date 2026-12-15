"""Figure of pearl_river_block_check.py: the block on the lower Pearl River where the product uses the marsh level.

Top two rows: depth 6 h ahead at two valid times (before the rain of the storm, and after it): numerical model, product,
mapping model alone; the outline is the area where the product uses the marsh level fitted on observations.
Bottom: area deeper than 0.3 m inside that outline at the eight valid times, on ground below 1 m and on ground of 1 m or more.
Usage : python pearl_river_block_fig.py --dir DIR --issues 20240911T00 20240912T12 --out PNG
"""
import argparse, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--issues", nargs=2, required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
z = np.load(f"{a.dir}/block.npz"); G = pd.read_csv(f"{a.dir}/gauges.csv", dtype={"station_id": str}); la, lo, src, gr = z["lat"], z["lon"], z["source"], z["ground"].astype(float); blk = src == 1; water = z["ocean_model"] | (src == 4)
COL = {"numerical model": "#1f5fa8", "product": "#d6450c", "mapping model alone": "#e08a1e"}; TTL = {"numerical model": "Numerical model (hindcast of Francine)", "product": "Product (marsh level inside the outline)", "mapping model alone": "Mapping model alone"}
bounds = [0.05, 0.3, 0.5, 1, 1.5, 2, 3]; cm = ListedColormap(["#d6e6f5", "#a9cbe8", "#74a9d8", "#4a86c5", "#2f62a8", "#12265e"]); cm.set_under("#f2f2ee"); cm.set_bad("white")
fig = plt.figure(figsize=(15.5, 15.5)); gs = fig.add_gridspec(3, 6, height_ratios=[1, 1, 0.62], hspace=0.3, wspace=0.5); asp = 1 / np.cos(np.deg2rad(float(la.mean())))
for r, iss in enumerate(a.issues):
    t = pd.Timestamp(iss) + pd.Timedelta(hours=6)
    for c, n in enumerate(COL):
        x = fig.add_subplot(gs[r, 2 * c:2 * c + 2]); v = np.where(water, np.nan, z[f"{iss} | {n}"].astype(float)); im = x.pcolormesh(lo, la, np.ma.masked_invalid(v), cmap=cm, norm=BoundaryNorm(bounds, cm.N), shading="auto", rasterized=True)
        x.contour(lo, la, blk.astype(float), levels=[0.5], colors="black", linewidths=0.9); x.set_aspect(asp); x.set_title(f"{TTL[n]}\nvalid {t:%d %b %Y %H} UTC", fontsize=11.5)
        for q in G.itertuples():
            riv = q.source == "USGS"; x.scatter(q.lon, q.lat, s=34 if riv else 18, marker="^" if riv else "o", facecolor="white", edgecolor="black", lw=0.9, zorder=5)
        x.set_xlabel("longitude"); x.set_ylabel("latitude")
        if r == 0 and c == 0:
            x.scatter([], [], s=34, marker="^", facecolor="white", edgecolor="black", label="river gauge (USGS)"); x.scatter([], [], s=18, marker="o", facecolor="white", edgecolor="black", label="marsh gauge (CRMS)"); x.plot([], [], color="black", lw=0.9, label="area with the marsh level"); x.legend(loc="lower left", fontsize=9)
cax = fig.add_axes([0.92, 0.47, 0.012, 0.36]); fig.colorbar(im, cax=cax, extend="both", label="depth on land (m)")
for c, (ttl, m) in enumerate((("ground below 1 m (NAVD88)", blk & (gr < 1.0)), ("ground of 1 m or more", blk & (gr >= 1.0)))):
    x = fig.add_subplot(gs[2, 3 * c:3 * c + 3]); iss = [str(s) for s in z["issues"]]; t = [pd.Timestamp(s) + pd.Timedelta(hours=6) for s in iss]
    for n, col in COL.items():
        x.plot(t, [(z[f"{s} | {n}"][m] > 0.3).sum() / 100 for s in iss], color=col, lw=2, marker="o", ms=5, ls="--" if n == "mapping model alone" else "-", label=TTL[n].split(" (")[0])
    x.set_title(f"Inside the outline, {ttl}: {m.sum() / 100:.0f} km$^2$", fontsize=11.5); x.set_ylabel("area deeper than 0.3 m (km$^2$)"); x.grid(alpha=0.3); x.set_ylim(bottom=0); x.set_xlabel("valid time, 6 h ahead (UTC)")
    x.set_xticks(t); x.set_xticklabels([f"{u:%d %b}\n{u:%H}" for u in t], fontsize=9)
    if c == 0:
        x.legend(fontsize=10, frameon=False)
fig.suptitle("Hurricane Francine (September 2024), lower Pearl River: depth 6 h ahead where the product uses the marsh level fitted on observations\nMember with the wind and rain of HRRR (the map program of the trial product); the numerical model is the hindcast, not an observation", fontsize=13, y=0.94)
fig.savefig(a.out, dpi=160, bbox_inches="tight"); print("->", a.out)
