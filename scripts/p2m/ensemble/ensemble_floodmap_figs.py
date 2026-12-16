"""Figures of ensemble_floodmap.py (flood map of the ensemble, Louisiana100m).

  <out>_peak.png          peak depth: mean of the members, spread between the members, share of the members at or above 0.5 m
  <out>_peak_members.png  peak depth of every member, one panel each
  <out>_area.png          flooded land area 6 h ahead by valid time, every member and the mean of the members, three depth limits
  <out>_lead6_<tag>.png   one forecast time: 6 h lead depth of the mean of the members, spread, share at or above 0.5 m
Usage : python ensemble_floodmap_figs.py --dir data/ensemble_v1/floodmap_francine_v1/ensemble --title "Hurricane Francine, ..." --out deliverables/39_ensemble/floodmap_francine [--tags 20240911T18]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cf
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
BOX = [-94.11, -88.39, 28.74, 31.15]; COL = {"HRRR": "#2a78d6", "RAP": "#1baf7a", "NAM": "#eda100", "GFS": "#eb6834"}
DEPTH = (ListedColormap(["#dcebfa", "#a9cdf0", "#6faae3", "#3b84cf", "#1c5cab", "#0d366b"]), [0.05, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0])
SPREAD = (ListedColormap(["#fdebd9", "#f9c79b", "#f09a5c", "#dc6a2a", "#a8430f"]), [0.05, 0.1, 0.25, 0.5, 1.0, 2.0])
SHARE = (ListedColormap(["#f3d9c9", "#e9a57f", "#d6693b", "#9c3208"]), [0.125, 0.375, 0.625, 0.875, 1.01])


def panel(ax, lat, lon, f, cmap, bounds, title, ticks=None, ticklabels=None, label=""):
    pc = ccrs.PlateCarree(); ax.set_extent(BOX, crs=pc); ax.add_feature(cf.NaturalEarthFeature("physical", "land", "10m"), facecolor="#f4f4f1", edgecolor="none", zorder=0)
    norm = BoundaryNorm(bounds, cmap.N); g = np.where(np.nan_to_num(f, nan=-1) >= bounds[0], f, np.nan); im = ax.pcolormesh(lon, lat, g, cmap=cmap, norm=norm, shading="nearest", transform=pc, zorder=2, rasterized=True)
    ax.add_feature(cf.NaturalEarthFeature("physical", "coastline", "10m"), facecolor="none", edgecolor="#555555", linewidth=0.35, zorder=3); ax.add_feature(cf.NaturalEarthFeature("physical", "lakes", "10m"), facecolor="none", edgecolor="#555555", linewidth=0.3, zorder=3)
    ax.add_feature(cf.STATES, linewidth=0.3, edgecolor="#a3a39c", zorder=3); ax.set_title(title, fontsize=11.5, loc="left")
    cb = plt.colorbar(im, ax=ax, orientation="horizontal", pad=0.03, fraction=0.05, extend="max" if ticklabels is None else "neither", ticks=ticks if ticks is not None else bounds); cb.ax.tick_params(labelsize=9); cb.set_label(label, fontsize=10)
    if ticklabels:
        cb.ax.set_xticklabels(ticklabels)


def three(z, keys, titles, sup, out, M):
    lat, lon = z["lat"], z["lon"]; fig = plt.figure(figsize=(18, 4.9))
    for k, (key, ttl, (cm, b), lab) in enumerate(zip(keys, titles, (DEPTH, SPREAD, SHARE), ("depth (m)", "largest minus smallest member (m)", "members"))):
        ax = fig.add_subplot(1, 3, k + 1, projection=ccrs.PlateCarree())
        if cm is SHARE[0]:      # one colour per number of members, whatever the number of members
            if M != 4:
                cm = ListedColormap({2: ["#e9a57f", "#9c3208"], 3: ["#f3d9c9", "#d6693b", "#9c3208"]}[M]); b = [(i + 0.5) / M for i in range(M)] + [1.01]
            panel(ax, lat, lon, z[key], cm, b, ttl, ticks=[(i + 1) / M - (0.06 if i == M - 1 else 0) for i in range(M)], ticklabels=[f"{i} of {M}" for i in range(1, M + 1)], label=lab)
        else:
            panel(ax, lat, lon, z[key], cm, b, ttl, label=lab)
    fig.suptitle(sup, fontsize=13, x=0.01, ha="left"); fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(out, dpi=170); plt.close(fig); print("->", out)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--title", required=True); ap.add_argument("--out", required=True); ap.add_argument("--tags", nargs="*", default=[]); a = ap.parse_args()
    D = Path(a.dir); z = np.load(D / "fields_400m.npz"); mem = [str(m) for m in z["members"]]; M = len(mem); tags = [str(t) for t in z["tags"]]; A = pd.read_csv(D / "area_by_time.csv", parse_dates=["forecast_time_utc", "valid_utc"])
    span = f"forecasts issued every 6 h from {pd.Timestamp(tags[0]):%d %B %H} UTC to {pd.Timestamp(tags[-1]):%d %B %H} UTC, 1 to 6 h ahead".replace(" 0", " ")
    three(z, ["peak_mean", "peak_spread", "peak_share_at_least_0.5m"], ["(a) peak depth on land, mean of the members", "(b) spread of the peak depth between the members", "(c) members with a peak depth of 0.5 m or more"],
          f"{a.title}: flood map of the ensemble, members with the wind and rain of {', '.join(mem)}\nPeak over the {span}; land cells with a map, means of 400 m blocks.", f"{a.out}_peak.png", M)
    lat, lon = z["lat"], z["lon"]; fig = plt.figure(figsize=(6 * M, 4.9))
    for k, n in enumerate(mem):
        panel(fig.add_subplot(1, M, k + 1, projection=ccrs.PlateCarree()), lat, lon, z[f"peak_{n}"], *DEPTH, f"wind and rain from {n}", label="depth (m)")
    fig.suptitle(f"{a.title}: peak depth on land of every member\nPeak over the {span}; means of 400 m blocks.", fontsize=13, x=0.01, ha="left"); fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(f"{a.out}_peak_members.png", dpi=170); plt.close(fig); print("->", f"{a.out}_peak_members.png")
    thr = sorted({c.split("at_least_")[1].split("m |")[0] for c in A.columns if c.startswith("area_km2_at_least_")}, key=float); q = A[A.lead_h == 6].sort_values("valid_utc")
    fig, ax = plt.subplots(1, len(thr), figsize=(5.2 * len(thr), 3.9), squeeze=False)
    for k, t in enumerate(thr):
        x = ax[0, k]; v = np.stack([q[f"area_km2_at_least_{t}m | {n}"].to_numpy() for n in mem]); x.fill_between(q.valid_utc, v.min(0), v.max(0), color="#000000", alpha=0.08, lw=0, label="range between the members")
        for n in mem:
            x.plot(q.valid_utc, q[f"area_km2_at_least_{t}m | {n}"], color=COL.get(n, "grey"), lw=1.5, marker="o", ms=3.5, label=n)
        x.plot(q.valid_utc, q[f"area_km2_at_least_{t}m | mean of the members"], color="black", lw=1.3, ls="--", label="map of the mean depth of the members")
        x.set_title(f"depth of {t} m or more", fontsize=11.5, loc="left"); x.grid(alpha=0.3); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%H UTC")); x.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12])); x.tick_params(labelsize=9)
        if k == 0:
            x.set_ylabel("flooded land area (km$^2$)")
    h, l = ax[0, 0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=len(h), frameon=False, fontsize=10)
    fig.suptitle(f"{a.title}: flooded land area 6 h ahead, by the hour the forecast is for", fontsize=12.5, x=0.01, ha="left"); fig.tight_layout(rect=(0, 0.07, 1, 0.94)); fig.savefig(f"{a.out}_area.png", dpi=170); plt.close(fig); print("->", f"{a.out}_area.png")
    for tag in a.tags:
        t = pd.Timestamp(tag); three(z, [f"lead6_mean_{tag}", f"lead6_spread_{tag}", f"lead6_share_at_least_0.5m_{tag}"], ["(a) depth on land, mean of the members", "(b) spread of the depth between the members", "(c) members with a depth of 0.5 m or more"],
                                     f"{a.title}: flood map of the ensemble for {t + pd.Timedelta(hours=6):%d %B %H} UTC, forecast issued {t:%d %B %H} UTC (6 h ahead)\nMembers with the wind and rain of {', '.join(mem)}; land cells with a map, means of 400 m blocks.".replace(" 0", " "), f"{a.out}_lead6_{tag}.png", M)


if __name__ == "__main__":
    main()
