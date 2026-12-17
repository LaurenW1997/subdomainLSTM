"""Bertha case: the water-level forecast of Tropical Storm Bertha (landfall 2026-07-22 19:00 UTC) against the readings.

The forecasts were made afterwards from every hour of landfall plus and minus five days (forecasts_every_hour.sh on sv7, the
model in use: scaling + gap filling + HRRR rainfall, mean of 5 models); July 2026 is in no training of the water-level model.
Only the valid hours inside landfall plus and minus five days are scored. RMSE only; over the stations the mean next to the median.
The station figure has the five fixed stations of Louisiana100m (domain_station_figs.py): observed level black, one continuous
line per lead (1, 3, 6 h): the value drawn at an hour is the forecast issued 1 / 3 / 6 h earlier. One version, one column.
USGS 07387050 (Vermilion Bay, B. Fearman) returned no readings for these days; the gauge beside it (07387040) is drawn in its
row and the panel says so.
Input : --src CSV of operational/extract_hourly_test.py (source, station_id, name, origin, lead, valid, forecast, obs), all stations
        --stations CSV with source, station_id, domains (one forecast.csv of the forecast program)
Output: <out>_per_station.csv   RMSE (cm) of every station at every lead, hours scored
        <out>_summary.csv       per domain and lead: stations, mean and median of the station RMSE, RMSE over all pairs
        <out>_stations.png      the five fixed stations of Louisiana100m (one column); <out>_stations_slide.png: the same, three rows by two columns, for a slide
Usage : python forecast_station_figs.py --src hourly_fc.csv --stations forecast.csv --out deliverables/35_floodmap/bertha_water_level_forecast
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "report"))
from domain_station_figs import DOMAINS  # noqa: E402
from versions_figs import INK, LEAD_COL  # noqa: E402  (also sets the figure style: Times New Roman, thin axes)

LANDFALL = pd.Timestamp("2026-07-22 19:00"); B, E = LANDFALL - pd.Timedelta(days=5), LANDFALL + pd.Timedelta(days=5)
K = ["source", "station_id"]; LEADS = (1, 3, 6)
NEIGHBOUR = {"07387050": "07387040"}          # Vermilion Bay (B. Fearman) nr Intracoastal City -> Vermilion Bay near Cypremort Point
VERSION = "Scaling + gap filling + HRRR rainfall, mean of 5 models"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--stations", required=True); ap.add_argument("--col", default="forecast"); ap.add_argument("--out", required=True)
    a = ap.parse_args(); out = Path(a.out)
    d = pd.read_csv(a.src, dtype={"station_id": str}); d["valid"] = pd.to_datetime(d.valid, format="mixed"); d = d[(d.valid >= B) & (d.valid <= E)]
    st = pd.read_csv(a.stations, dtype={"station_id": str})[K + ["domains"]].drop_duplicates(K); d = d.merge(st, on=K, how="left"); d["err"] = d[a.col] - d.obs
    s = d.dropna(subset=["err"])
    ps = s.groupby(K + ["name", "domains", "lead"]).err.agg(n="size", rmse_cm=lambda e: 100 * float(np.sqrt((e ** 2).mean()))).reset_index()
    ps.round(3).to_csv(f"{out}_per_station.csv", index=False)
    rows = []
    for dom in ["Louisiana100m", "Galveston100m", "Texas100m", "all stations"]:
        m = ps if dom == "all stations" else ps[ps.domains.fillna("").str.contains(dom)]; e = s if dom == "all stations" else s[s.domains.fillna("").str.contains(dom)]
        for h in range(1, 7):
            q = m[(m.lead == h) & (m.n >= 120)].rmse_cm                       # a station counts with at least half of the 241 hours
            rows.append({"domain": dom, "lead_h": h, "stations": int(len(q)), "rmse_mean_over_stations_cm": float(q.mean()), "rmse_median_over_stations_cm": float(q.median()),
                         "rmse_all_pairs_cm": 100 * float(np.sqrt((e.err[e.lead == h] ** 2).mean())), "pairs": int((e.lead == h).sum())})
    r = pd.DataFrame(rows); r.round(2).to_csv(f"{out}_summary.csv", index=False); print(r.round(2).to_string(index=False))

    ids = DOMAINS["Louisiana100m"]; la = r[r.domain == "Louisiana100m"].set_index("lead_h")
    for wide in (False, True):                                               # one column for the record; three rows by two columns for a slide
        H = 6.6 if wide else 1.75 * len(ids) + 1.25
        fig, axes = plt.subplots(3, 2, figsize=(13.0, H)) if wide else plt.subplots(len(ids), 1, figsize=(8.6, H))
        axes = list(axes.T.ravel()) if wide else list(axes)
        for ax, sid in zip(axes, ids):
            x = d[d.station_id == sid]; note = ""
            if not len(x) and sid in NEIGHBOUR:                               # the fixed station has no readings in these days: the gauge beside it, said in the panel
                note = f"in place of the fixed station USGS {sid},\nwhich has no readings in these days"; sid = NEIGHBOUR[sid]; x = d[d.station_id == sid]
            if not len(x):
                ax.text(0.5, 0.5, f"no forecast for {sid}", transform=ax.transAxes, ha="center"); continue
            o = x.drop_duplicates("valid").set_index("valid").obs.sort_index().dropna(); rm = []
            ax.axvline(LANDFALL, color="#8a8a86", lw=0.7, ls=(0, (4, 3)), zorder=2)
            for h in LEADS:
                g = x[x.lead == h].sort_values("valid"); ax.plot(g.valid, g[a.col], color=LEAD_COL[h], lw=1.0, zorder=4)
                rm.append(100 * float(np.sqrt(((g[a.col] - g.obs).dropna() ** 2).mean())))
            ax.plot(o.index, o.values, color=INK, lw=1.15, zorder=5)
            lo, hi = ax.get_ylim(); ax.set_ylim(lo, hi + 0.30 * (hi - lo))
            ax.text(0.012, 0.95, "RMSE (cm)   " + "   ".join(f"{h} h {v:.1f}" for h, v in zip(LEADS, rm)), transform=ax.transAxes, va="top", ha="left", fontsize=8.6, color=INK,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
            if note:
                ax.text(0.988, 0.95, note, transform=ax.transAxes, va="top", ha="right", fontsize=8.4, color="#b3261e", linespacing=1.25, bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
            name = str(x.name.iloc[0]); name = name.title() if name.isupper() else name
            ax.text(0.0, 1.03, f"{name}  ({x.source.iloc[0].replace('NOAA_COOPS', 'NOAA')} {sid})", transform=ax.transAxes, fontsize=9.8, color=INK, va="bottom")
            ax.set_ylabel("water level (m)", fontsize=9); ax.grid(axis="y", color="#e3e3df", lw=0.5); ax.set_axisbelow(True)
            ax.xaxis.set_major_locator(mdates.DayLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); ax.xaxis.set_minor_locator(mdates.HourLocator(byhour=[6, 12, 18]))
            ax.set_xlim(B - pd.Timedelta(hours=1), E + pd.Timedelta(hours=1)); ax.tick_params(labelbottom=wide or sid == ids[-1])
        if wide:                                                             # the sixth cell: the RMSE over the stations of the domain
            ax = axes[5]; ax.axis("off")
            ax.text(0.04, 1.04, f"All {int(la.stations.max())} stations of Louisiana100m with a forecast,\nvalid hours of landfall plus and minus five days", transform=ax.transAxes, va="top", fontsize=10.5, fontweight="bold", linespacing=1.3)
            ax.text(0.04, 0.72, "RMSE over the stations (cm)\n" + "\n".join(f"{h} h ahead:   mean {la.rmse_mean_over_stations_cm[h]:.1f},   median {la.rmse_median_over_stations_cm[h]:.1f}" for h in LEADS) + "\nJuly 2026 is in no training of the water-level model.", transform=ax.transAxes, va="top", fontsize=10.2, linespacing=1.35)
        fig.suptitle(f"Tropical Storm Bertha, Louisiana100m: 17 to 27 July 2026 (UTC)" + ("     " if wide else "\n") + VERSION, x=0.06 if wide else 0.075, ha="left", fontsize=10.5, fontweight="bold", y=1 - (0.12 if wide else 0.18) / H, linespacing=1.3)
        h = [Line2D([], [], color=INK, lw=1.15)] + [Line2D([], [], color=LEAD_COL[v], lw=1.3) for v in LEADS] + [Line2D([], [], color="#8a8a86", lw=0.7, ls=(0, (4, 3)))]
        fig.legend(h, ["observed"] + [f"forecast issued {v} h earlier" for v in LEADS] + ["landfall"], loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.003), fontsize=9.2)
        if wide:
            fig.subplots_adjust(left=0.06, right=0.99, top=1 - 0.72 / H, bottom=0.68 / H, hspace=0.5, wspace=0.13)
        else:
            fig.subplots_adjust(left=0.075, right=0.99, top=1 - 0.95 / H, bottom=0.62 / H, hspace=0.42)
        f = f"{out}_stations" + ("_slide" if wide else "") + ".png"; fig.savefig(f, dpi=250 if not wide else 200); plt.close(fig); print("->", f)

if __name__ == "__main__":
    main()
