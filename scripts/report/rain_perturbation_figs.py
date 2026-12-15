"""Figures of rain_perturbation.py: the 6 h forecast when the rain forecast of the next 6 h is multiplied by factors (0.8 ... 1.2, or any other set that holds 1).

  time    per storm, the five stations with the largest spread, and per domain its five fixed stations (domain_station_figs.py):
          observed level, forecast with the rain as it is (continuous line for 1, 3 and 6 h lead, one column each) and the
          range between the factors as bands
  space   per storm, maps of the stations: mean and largest spread of the 6 h forecast between the factors, and the change of
          the 6 h RMSE from the smallest to the largest factor
Usage : python rain_perturbation_figs.py --dir data/ensemble_v1/rain_perturbation_hrrr_v1 --out deliverables/39_ensemble/rain_perturbation_hrrr
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cf
import matplotlib
matplotlib.use("Agg")
import matplotlib.colors
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
REPO = Path(__file__).resolve().parents[2]
FIXED = {"Louisiana100m": ("Francine", ["8761724", "8761927", "07387050", "07381590", "07374000"]), "Galveston100m": ("Beryl", ["8771450", "8770613", "08072050", "08114000", "08068310"]),
         "Texas100m": ("Beryl", ["8774770", "8773259", "08188810", "08211500", "08176500"])}
TITLE = {"Beryl": "Hurricane Beryl, 7 to 10 July 2024", "Francine": "Hurricane Francine, 10 to 13 September 2024"}
EXTENT = {"Beryl": [-99.2, -93.9, 25.7, 31.3], "Francine": [-94.2, -88.3, 28.7, 31.25]}
BLUE = "#1f5fa8"


def lines(z, st, names, storm, ids, out, head):
    fac = list(z["factors"]); one = fac.index(1.0); S, W = z["station"], z["storm"]; org = pd.to_datetime(z["origin"]); row = {str(a): k for k, a in zip(st.row, st.station_id)}
    fig, ax = plt.subplots(len(ids), 3, figsize=(15, 2.5 * len(ids)), squeeze=False)
    for r, sid in enumerate(ids):
        m = (S == row[sid]) & (W == storm); o = np.argsort(org[m]); t0 = org[m][o]
        for q, h in enumerate((1, 3, 6)):
            x = ax[r, q]; t = t0 + pd.Timedelta(hours=h); f = z["forecast"][:, m, h - 1][:, o]; ob = z["observed"][m, h - 1][o]
            x.fill_between(t, f.min(0), f.max(0), color=BLUE, alpha=0.22, lw=0, label=f"range between rain x{min(fac)} and x{max(fac)}")
            lo_, hi_ = max(v for v in fac if v < 1), min(v for v in fac if v > 1); inner = [k for k, v in enumerate(fac) if lo_ <= v <= hi_]; x.fill_between(t, f[inner].min(0), f[inner].max(0), color=BLUE, alpha=0.38, lw=0, label=f"range between rain x{lo_} and x{hi_}")
            x.plot(t, f[one], color=BLUE, lw=1.3, label="forecast with the rain forecast as it is"); x.plot(t, ob, color="black", lw=1.3, label="observed")
            x.set_title((f"{h} h lead\n" if r == 0 else "") + f"{names.get(sid, sid)} ({sid})", fontsize=10.5); x.grid(alpha=0.3); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.xaxis.set_major_locator(mdates.DayLocator())
            if q == 0:
                x.set_ylabel("water level (m)")
    h_, l_ = ax[0, 0].get_legend_handles_labels(); fig.legend(h_, l_, loc="lower center", ncol=4, frameon=False, fontsize=11)
    fig.suptitle(f"{TITLE[storm]}: water-level forecast when the rain forecast of the next 6 hours (HRRR) is multiplied by {min(fac)} to {max(fac)}\n{head}", fontsize=12.5)
    fig.tight_layout(rect=(0, 0.035, 1, 0.955)); fig.savefig(out, dpi=160); plt.close(fig); print("->", out)


def diffs(z, st, names, storm, ids, out, head):
    """Difference of the forecast from the one with the rain as it is, for every other factor, by the hour the forecast is for."""
    fac = list(z["factors"]); one = fac.index(1.0); S, W = z["station"], z["storm"]; org = pd.to_datetime(z["origin"]); row = {str(a): k for k, a in zip(st.row, st.station_id)}
    low, high = sorted(v for v in fac if v < 1), sorted(v for v in fac if v > 1); shade = lambda c0, c1, n: [matplotlib.colors.to_hex(c) for c in matplotlib.colors.LinearSegmentedColormap.from_list("s", [c0, c1])(np.linspace(0, 1, max(n, 2)))][:n]
    col = {round(float(v), 2): c for v, c in list(zip(low, shade("#a6611a", "#dfa35a", len(low)))) + list(zip(high, shade("#6fa8dc", "#1f5fa8", len(high))))}; fig, ax = plt.subplots(len(ids), 3, figsize=(15, 2.3 * len(ids)), squeeze=False, sharex=True)
    for r, sid in enumerate(ids):
        m = (S == row[sid]) & (W == storm); o = np.argsort(org[m]); t0 = org[m][o]; top = 0
        for q, h in enumerate((1, 3, 6)):
            x = ax[r, q]; t = t0 + pd.Timedelta(hours=h); f = z["forecast"][:, m, h - 1][:, o]
            for k, v in enumerate(fac):
                if k != one:
                    x.plot(t, 100 * (f[k] - f[one]), color=col.get(round(float(v), 2), "grey"), lw=1.3, label=f"rain x{v}")
            x.axhline(0, color="black", lw=0.6); top = max(top, float(np.abs(100 * (f - f[one])).max()))
            x.set_title((f"{h} h lead\n" if r == 0 else "") + f"{names.get(sid, sid)} ({sid})", fontsize=10.5); x.grid(alpha=0.3); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.xaxis.set_major_locator(mdates.DayLocator())
            if q == 0:
                x.set_ylabel("difference (cm)")
        for q in range(3):
            ax[r, q].set_ylim(-1.08 * top, 1.08 * top)
    h_, l_ = ax[0, 0].get_legend_handles_labels(); fig.legend(h_, l_, loc="lower center", ncol=4, frameon=False, fontsize=11)
    fig.suptitle(f"{TITLE[storm]}: change of the water-level forecast when the rain forecast of the next 6 hours (HRRR) is multiplied by a factor\n{head} Difference from the forecast with the rain as it is; one scale per station.", fontsize=12.5)
    fig.tight_layout(rect=(0, 0.035, 1, 0.95)); fig.savefig(out, dpi=160); plt.close(fig); print("->", out)


def maps(P, storm, out):
    q = P[P.storm == storm]; pc = ccrs.PlateCarree(); fac = sorted(float(c.split("x")[1]) for c in q.columns if c.startswith("rmse_6h_cm"))
    d = q[f"rmse_6h_cm | x{fac[-1]}"] - q[f"rmse_6h_cm | x{fac[0]}"]; lim = float(np.ceil(np.nanpercentile(np.abs(d), 97)))
    panels = [("(a) mean spread of the 6 h forecast (cm)", q.spread_6h_mean_cm, "Blues", 0, float(np.ceil(np.nanpercentile(q.spread_6h_mean_cm, 97)))),
              ("(b) largest spread of the 6 h forecast (cm)", q.spread_6h_largest_cm, "Blues", 0, float(np.ceil(np.nanpercentile(q.spread_6h_largest_cm, 97) / 5) * 5)),
              (f"(c) 6 h RMSE with rain x{fac[-1]} minus with rain x{fac[0]} (cm)", d, "RdBu_r", -lim, lim)]
    ex = EXTENT[storm]; fig = plt.figure(figsize=(17, 17 / 3 * (ex[3] - ex[2]) / (ex[1] - ex[0]) / np.cos(np.deg2rad(28.5)) + 1.5))
    for k, (ttl, v, cm, lo, hi) in enumerate(panels):
        ax = fig.add_subplot(1, 3, k + 1, projection=pc); ax.set_extent(ex, crs=pc)
        ax.add_feature(cf.NaturalEarthFeature("physical", "land", "10m"), facecolor="#f4f4f1", edgecolor="none", zorder=0); ax.add_feature(cf.NaturalEarthFeature("physical", "coastline", "10m"), facecolor="none", edgecolor="#7a7a74", linewidth=0.4, zorder=1)
        ax.add_feature(cf.NaturalEarthFeature("physical", "rivers_lake_centerlines", "10m"), facecolor="none", edgecolor="#b9c7d6", linewidth=0.6, zorder=1); ax.add_feature(cf.STATES, linewidth=0.3, edgecolor="#a3a39c", zorder=1)
        o = np.argsort(np.abs(v.to_numpy())); sc = ax.scatter(q.lon.to_numpy()[o], q.lat.to_numpy()[o], c=v.to_numpy()[o], s=26, cmap=cm, vmin=lo, vmax=hi, edgecolor="#555555", linewidth=0.3, transform=pc, zorder=3)
        ax.set_title(ttl, fontsize=12); cb = fig.colorbar(sc, ax=ax, orientation="horizontal", pad=0.03, fraction=0.05, extend="max" if k < 2 else "both"); cb.ax.tick_params(labelsize=10)
    fig.suptitle(f"{TITLE[storm]}: where the 6 h water-level forecast depends on the rain forecast ({len(q)} stations with real-time data)\n"
                 f"Spread: largest minus smallest forecast among rain x{', x'.join(str(f) for f in fac)}; a forecast from every hour of the four days.", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.savefig(out, dpi=160); plt.close(fig); print("->", out)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--out", required=True); a = ap.parse_args(); D = Path(a.dir); Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    z = np.load(D / "forecasts.npz", allow_pickle=True); st = pd.read_csv(D / "stations.csv", dtype={"station_id": str}); P = pd.read_csv(D / "per_station.csv", dtype={"station_id": str})
    c = pd.read_csv(REPO / "config" / "stations_census.csv", dtype={"station_id": str}); names = dict(zip(c.station_id, c.name.str.replace(", TX", "").str.replace(", LA", "").str.replace(", MS", "")))
    for storm in P.storm.unique():
        top = P[P.storm == storm].sort_values("spread_6h_largest_cm", ascending=False).station_id.head(5).tolist()
        lines(z, st, names, storm, top, f"{a.out}_{storm.lower()}_five_stations_with_the_largest_spread.png", "The five stations with the largest spread at 6 h lead; a forecast from every hour, drawn at the hour it is for.")
        diffs(z, st, names, storm, top, f"{a.out}_{storm.lower()}_five_stations_with_the_largest_spread_differences.png", "The five stations with the largest spread at 6 h lead.")
        maps(P, storm, f"{a.out}_{storm.lower()}_maps.png")
    for dom, (storm, ids) in FIXED.items():
        lines(z, st, names, storm, ids, f"{a.out}_{dom}_five_fixed_stations.png", f"The five fixed stations of {dom}; a forecast from every hour, drawn at the hour it is for.")


if __name__ == "__main__":
    main()
