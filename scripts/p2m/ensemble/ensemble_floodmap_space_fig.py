"""Figure of ensemble_floodmap_space.py: every member minus the reference, depth on land, one panel per member.

Usage : python ensemble_floodmap_space_fig.py --dir DIR --tags 20240911T18 peak --title "Hurricane Francine ..." --out PREFIX [--limit 0.5]
        writes PREFIX_<tag>.png for every tag ("peak" = peak depth over the forecast times)
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--tags", nargs="+", required=True); ap.add_argument("--title", required=True); ap.add_argument("--out", required=True); ap.add_argument("--limit", type=float, default=0.5); ap.add_argument("--lead", type=int, default=6)
ap.add_argument("--box", nargs=4, type=float, default=[-94.11, -88.39, 28.74, 31.15]); a = ap.parse_args(); F = np.load(Path(a.dir) / "fields_400m.npz", allow_pickle=True); lat, lon = F["lat"], F["lon"]; ext = [lon[0], lon[-1], lat[0], lat[-1]]
ref = str(F["reference"]); names = [str(n) for n in F["members"] if str(n) != ref]; cm = plt.get_cmap("RdBu").copy(); cm.set_bad("#e9e9e4"); nice = lambda n: n.replace("rain_x", "rain x").replace("_", " ")
for tag in a.tags:
    n = len(names); nc = 2 if n > 2 else n; nr = int(np.ceil(n / nc)); fig, ax = plt.subplots(nr, nc, figsize=(8.6 * nc, 4.25 * nr + 0.9), squeeze=False)
    for x, m in zip(ax.ravel(), names):
        v = F[f"{tag} | {m}"]; im = x.imshow(v, extent=ext, origin="lower", cmap=cm, vmin=-a.limit, vmax=a.limit, aspect="auto", interpolation="nearest"); x.set_xlim(a.box[0], a.box[1]); x.set_ylim(a.box[2], a.box[3]); x.set_aspect(1 / np.cos(np.deg2rad(29.7)))
        x.set_title(f"{nice(m)} minus {'the mean of the members' if ref == 'mean' else nice(ref)}", fontsize=12, loc="left"); x.xaxis.set_major_formatter(lambda q, p: f"{-q:.0f}°W"); x.yaxis.set_major_formatter(lambda q, p: f"{q:.1f}°N"); x.tick_params(labelsize=9)
    for x in ax.ravel()[n:]:
        x.axis("off")
    cb = fig.colorbar(im, ax=ax.ravel().tolist(), fraction=0.018, pad=0.012, extend="both"); cb.set_label("difference of the depth on land (m),\nmean of each 400 m block; blue: deeper")
    when = "peak depth over the eight forecast times" if tag == "peak" else f"forecast issued {pd.Timestamp(tag):%d %b %Y %H} UTC, {a.lead} h ahead"
    fig.suptitle(f"{a.title}\n{when}. Grey: water or no depth on land.", fontsize=13.5, y=0.995); f = f"{a.out}_{tag}.png"; fig.savefig(f, dpi=150, bbox_inches="tight"); plt.close(fig); print("->", f)
