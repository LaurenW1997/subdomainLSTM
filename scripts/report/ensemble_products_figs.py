"""Figures of ensemble_products.py: the 6 h forecast with the wind and rain of the target hours from HRRR, RAP, NAM or GFS.

  members   per domain, its five fixed stations (rows) x members (columns): observed level and continuous lines for 1, 3 and 6 h lead
  range     the same stations, one column per lead: observed, mean of the products and the range between them
  member lines   the same stations, 6 h lead: one line per member, the range between the members, their mean and the observed level
  maps      per storm: mean and largest spread of the 6 h forecast between the products, 6 h RMSE of the mean of the products minus HRRR alone
Usage : python ensemble_products_figs.py --dir data/ensemble_v1/members_four_products_v1 --out deliverables/39_ensemble/four_products
        [--storm December2026 --storm-title "11 to 15 December 2026, in real time"]   a period of ensemble_realtime.py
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
from matplotlib.lines import Line2D

from rain_perturbation_figs import EXTENT, FIXED, TITLE

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
REPO = Path(__file__).resolve().parents[2]
LEAD_COL = {1: "#f6cdb8", 3: "#ee9468", 6: "#d6450c"}; INK = "#111111"; MEMBER_COL = {"HRRR": "#2a78d6", "RAP": "#1baf7a", "NAM": "#eda100", "GFS": "#eb6834"}; WORD = {2: "two", 3: "three", 4: "four", 5: "five"}


def pick(z, st, storm, sid):
    row = {str(a): k for k, a in zip(st.row, st.station_id)}; m = (z["station"] == row[sid]) & (z["storm"] == storm); org = pd.to_datetime(z["origin"][m]); o = np.argsort(org)
    return org[o], z["forecast"][:, m][:, o], z["observed"][m][o]


def members_fig(z, st, names, storm, ids, cols, out, head):
    mem = list(z["members"]); fig, ax = plt.subplots(len(ids), len(cols), figsize=(3.3 * len(cols), 2.35 * len(ids)), sharey="row", squeeze=False, gridspec_kw={"wspace": 0.08, "hspace": 0.42})
    for r, sid in enumerate(ids):
        t0, f, ob = pick(z, st, storm, sid)
        for q, (key, title) in enumerate(cols):
            x = ax[r, q]; k = mem.index(key); txt = []
            for h in (1, 3, 6):
                x.plot(t0 + pd.Timedelta(hours=h), f[k, :, h - 1], color=LEAD_COL[h], lw=1.0, zorder=4); txt.append(f"{h} h {100 * np.sqrt(np.nanmean((f[k, :, h - 1] - ob[:, h - 1]) ** 2)):.1f}")
            x.plot(t0 + pd.Timedelta(hours=6), ob[:, 5], color=INK, lw=1.1, zorder=5)
            if q == len(cols) - 1:
                lo, hi = x.get_ylim(); x.set_ylim(lo, hi + 0.32 * (hi - lo))
            x.text(0.03, 0.96, "RMSE (cm)\n" + "   ".join(txt), transform=x.transAxes, va="top", ha="left", fontsize=8, linespacing=1.25, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
            x.xaxis.set_major_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.tick_params(labelsize=8); x.grid(axis="y", color="#e3e3df", lw=0.5); x.set_axisbelow(True)
            if r == 0:
                x.set_title(title, fontsize=10, loc="left")
            if q == 0:
                x.set_ylabel(f"{names.get(sid, sid)}\n({sid})\nwater level (m)", fontsize=8.5, linespacing=1.25)
    fig.legend([Line2D([], [], color=INK, lw=1.1)] + [Line2D([], [], color=LEAD_COL[h], lw=1.3) for h in (1, 3, 6)], ["observed"] + [f"forecast issued {h} h earlier" for h in (1, 3, 6)], loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 0.035), fontsize=10)
    fig.suptitle(f"{TITLE[storm]}: 6 h water-level forecast with the wind and rain of the target hours from {WORD[len(cols) - 1]} forecast products\n{head}", x=0.012, ha="left", fontsize=11.5, y=0.965)
    fig.savefig(out, dpi=170, bbox_inches="tight", pad_inches=0.08); plt.close(fig); print("->", out)


def range_fig(z, st, names, storm, ids, prods, out, head):
    mem = list(z["members"]); K = [mem.index(p) for p in prods]; km = len(mem) - 1; fig, ax = plt.subplots(len(ids), 3, figsize=(15, 2.5 * len(ids)), squeeze=False)
    for r, sid in enumerate(ids):
        t0, f, ob = pick(z, st, storm, sid)
        for q, h in enumerate((1, 3, 6)):
            x = ax[r, q]; t = t0 + pd.Timedelta(hours=h)
            x.fill_between(t, f[K, :, h - 1].min(0), f[K, :, h - 1].max(0), color="#ee9468", alpha=0.45, lw=0, label=f"range between {', '.join(prods)}")
            x.plot(t, f[km, :, h - 1], color="#d6450c", lw=1.2, label=f"mean of the {WORD[len(prods)]}"); x.plot(t, ob[:, h - 1], color=INK, lw=1.2, label="observed")
            x.set_title((f"{h} h lead\n" if r == 0 else "") + f"{names.get(sid, sid)} ({sid})", fontsize=10.5); x.grid(alpha=0.3); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.xaxis.set_major_locator(mdates.DayLocator())
            if q == 0:
                x.set_ylabel("water level (m)")
    h_, l_ = ax[0, 0].get_legend_handles_labels(); fig.legend(h_, l_, loc="lower center", ncol=3, frameon=False, fontsize=11)
    fig.suptitle(f"{TITLE[storm]}: range of the water-level forecast between {WORD[len(prods)]} forecast products of wind and rain\n{head}", fontsize=12.5)
    fig.tight_layout(rect=(0, 0.035, 1, 0.955)); fig.savefig(out, dpi=160); plt.close(fig); print("->", out)


def lines_fig(z, st, names, storm, ids, prods, out, head, h=6):
    """One line per member, the range between the members, their mean and the observed level at the five fixed stations, lead h (the layout of the flooded-area figure of the ensemble flood map)."""
    mem = list(z["members"]); K = [mem.index(p) for p in prods]; km = len(mem) - 1; fig, ax = plt.subplots(2, 3, figsize=(17, 8.2), gridspec_kw={"hspace": 0.42, "wspace": 0.16})
    for r, sid in enumerate(ids):
        x = ax.flat[r]; t0, f, ob = pick(z, st, storm, sid); t = t0 + pd.Timedelta(hours=h); v = f[K, :, h - 1]; o = ob[:, h - 1]
        x.fill_between(t, v.min(0), v.max(0), color="#000000", alpha=0.10, lw=0, zorder=1); x.plot(t, o, color=INK, lw=2.0, zorder=3)
        for k, n in zip(K, prods):
            x.plot(t, f[k, :, h - 1], color=MEMBER_COL.get(n, "grey"), lw=1.3, zorder=4)
        x.plot(t, f[km, :, h - 1], color="#000000", lw=1.2, ls="--", zorder=5)
        rm = lambda y: 100 * np.sqrt(np.nanmean((y - o) ** 2)); lo, hi = x.get_ylim(); x.set_ylim(lo, hi + 0.16 * (hi - lo))
        x.text(0.015, 0.975, "RMSE (cm):  " + "   ".join(f"{n} {rm(f[k, :, h - 1]):.1f}" for k, n in zip(K, prods)) + f"   mean {rm(f[km, :, h - 1]):.1f}", transform=x.transAxes, va="top", ha="left", fontsize=8.8, zorder=6)
        x.set_title(f"{names.get(sid, sid)} ({sid})", fontsize=12, loc="left"); x.grid(alpha=0.3); x.set_axisbelow(True); x.xaxis.set_major_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n00 UTC")); x.tick_params(labelsize=10)
        if r % 3 == 0:
            x.set_ylabel("water level (m)", fontsize=11)
    x = ax.flat[5]; x.axis("off")
    x.legend([Line2D([], [], color=INK, lw=2.0), plt.Rectangle((0, 0), 1, 1, fc="#000000", alpha=0.10, lw=0)] + [Line2D([], [], color=MEMBER_COL.get(n, "grey"), lw=1.6) for n in prods] + [Line2D([], [], color="#000000", lw=1.2, ls="--")],
             ["observed", "range between the members"] + [f"{n}: wind and rain of the target hours from {n}" for n in prods] + ["mean of the members"], loc="center left", frameon=False, fontsize=12, labelspacing=0.9)
    fig.suptitle(f"{TITLE[storm]}: water level forecast {h} h ahead by the members of the ensemble, by the hour the forecast is for\n{head}", x=0.012, ha="left", fontsize=13.5, y=0.995)
    fig.savefig(out, dpi=160, bbox_inches="tight", pad_inches=0.1); plt.close(fig); print("->", out)


def maps(P, storm, prods, out):
    q = P[P.storm == storm]; pc = ccrs.PlateCarree(); d = q[f"rmse_6h_cm | mean of {', '.join(prods)}"] - q["rmse_6h_cm | HRRR"]; lim = float(np.ceil(np.nanpercentile(np.abs(d), 97)))
    panels = [("(a) mean spread of the 6 h forecast (cm)", q.spread_6h_mean_cm, "Oranges", 0, float(np.ceil(np.nanpercentile(q.spread_6h_mean_cm, 97)))),
              ("(b) largest spread of the 6 h forecast (cm)", q.spread_6h_largest_cm, "Oranges", 0, float(np.ceil(np.nanpercentile(q.spread_6h_largest_cm, 97) / 10) * 10)),
              (f"(c) 6 h RMSE, mean of the {WORD[len(prods)]} minus HRRR alone (cm)", d, "RdBu_r", -lim, lim)]
    ex = EXTENT[storm]; fig = plt.figure(figsize=(17, 17 / 3 * (ex[3] - ex[2]) / (ex[1] - ex[0]) / np.cos(np.deg2rad(28.5)) + 1.5))
    for k, (ttl, v, cm, lo, hi) in enumerate(panels):
        ax = fig.add_subplot(1, 3, k + 1, projection=pc); ax.set_extent(ex, crs=pc)
        ax.add_feature(cf.NaturalEarthFeature("physical", "land", "10m"), facecolor="#f4f4f1", edgecolor="none", zorder=0); ax.add_feature(cf.NaturalEarthFeature("physical", "coastline", "10m"), facecolor="none", edgecolor="#7a7a74", linewidth=0.4, zorder=1)
        ax.add_feature(cf.NaturalEarthFeature("physical", "rivers_lake_centerlines", "10m"), facecolor="none", edgecolor="#b9c7d6", linewidth=0.6, zorder=1); ax.add_feature(cf.STATES, linewidth=0.3, edgecolor="#a3a39c", zorder=1)
        o = np.argsort(np.abs(v.to_numpy())); sc = ax.scatter(q.lon.to_numpy()[o], q.lat.to_numpy()[o], c=v.to_numpy()[o], s=26, cmap=cm, vmin=lo, vmax=hi, edgecolor="#555555", linewidth=0.3, transform=pc, zorder=3)
        ax.set_title(ttl, fontsize=12); cb = fig.colorbar(sc, ax=ax, orientation="horizontal", pad=0.03, fraction=0.05, extend="max" if k < 2 else "both"); cb.ax.tick_params(labelsize=10)
    fig.suptitle(f"{TITLE[storm]}: where the 6 h water-level forecast differs between {', '.join(prods)} ({len(q)} stations with real-time data)\n"
                 f"Spread: largest minus smallest forecast among the {WORD[len(prods)]} products; a forecast from every hour of the four days.", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.savefig(out, dpi=160); plt.close(fig); print("->", out)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--storm", help="another period than the hurricanes: its name in forecasts.npz (ensemble_realtime.py); the five fixed stations of every domain are drawn for it"); ap.add_argument("--storm-title"); ap.add_argument("--only-member-lines", action="store_true", help="draw the member-lines figures only (the others exist)"); ap.add_argument("--extent", type=float, nargs=4, default=[-99.2, -88.3, 25.7, 31.3])
    a = ap.parse_args(); D = Path(a.dir)
    if a.storm:
        for dom in FIXED:
            FIXED[dom] = (a.storm, FIXED[dom][1])
        TITLE[a.storm] = a.storm_title or a.storm; EXTENT[a.storm] = a.extent; Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    z = np.load(D / "forecasts.npz", allow_pickle=True); st = pd.read_csv(D / "stations.csv", dtype={"station_id": str}); P = pd.read_csv(D / "per_station.csv", dtype={"station_id": str})
    c = pd.read_csv(REPO / "config" / "stations_census.csv", dtype={"station_id": str}); names = dict(zip(c.station_id, c.name.str.replace(", TX", "").str.replace(", LA", "").str.replace(", MS", "")))
    mem = list(z["members"]); prods = mem[1:-1]; cols = [(p, f"wind and rain from {p}") for p in prods] + [(mem[-1], f"mean of the {WORD[len(prods)]}")]
    for dom, (storm, ids) in FIXED.items():
        if not a.only_member_lines:
            members_fig(z, st, names, storm, ids, cols, f"{a.out}_{dom}_five_fixed_stations_members.png", f"The five fixed stations of {dom}; a forecast from every hour, drawn at the hour it is for.")
            range_fig(z, st, names, storm, ids, prods, f"{a.out}_{dom}_five_fixed_stations_range.png", f"The five fixed stations of {dom}; a forecast from every hour, drawn at the hour it is for.")
        lines_fig(z, st, names, storm, ids, prods, f"{a.out}_{dom}_five_fixed_stations_member_lines_6h.png", f"The five fixed stations of {dom}; a forecast from every hour.")
    if a.only_member_lines:
        return
    for storm in P.storm.unique():
        maps(P, storm, prods, f"{a.out}_{storm.lower()}_maps.png")


if __name__ == "__main__":
    main()
