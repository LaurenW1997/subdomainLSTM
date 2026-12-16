"""Station figure of the ensemble members in real time: the five fixed stations of each domain, 6 h ahead.

One line per member (the same water-level forecast with the wind and rain of the next 6 h from one atmospheric forecast
product), the range between the members, their mean and the observed level, by the hour the forecast is for: the form of
scripts/report/ensemble_products_figs.py (lines_fig), for forecasts made by hand at a row of forecast times.

  --forecasts DIR [DIR ...]   folders with <YYYYmmddTHH>/forecast_<PRODUCT>.csv (forecast.py --future-products)
  --observed FILE             csv with source, station_id, time_utc, level_m: hourly observed level (mean of the readings of the
                              hour centred on the time), taken from the readings a later forecast saved
  python scripts/p2m/ensemble/members_station_fig.py --forecasts A B --observed obs.csv --out deliverables/39_ensemble/NAME
"""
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

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "report"))
from domain_station_figs import DOMAINS  # noqa: E402

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix"})
COL = {"HRRR": "#0072b2", "RAP": "#e69f00", "GFS": "#b0478a", "NAM": "#3a7d44"}; INK = "#1a1a1a"
ap = argparse.ArgumentParser(); ap.add_argument("--forecasts", nargs="+", required=True); ap.add_argument("--observed", required=True); ap.add_argument("--products", nargs="+", default=["HRRR", "RAP", "GFS"])
ap.add_argument("--lead", type=int, default=6); ap.add_argument("--out", required=True); a = ap.parse_args(); h = a.lead
rows = []
for d in a.forecasts:
    for t in sorted(p for p in Path(d).iterdir() if p.is_dir() and all((p / f"forecast_{n}.csv").exists() for n in a.products)):
        for n in a.products:
            f = pd.read_csv(t / f"forecast_{n}.csv", dtype={"station_id": str}); f = f[f.status == "ok"]
            rows.append(pd.DataFrame({"product": n, "station_id": f.station_id, "valid": pd.to_datetime(f.cycle_utc) + pd.Timedelta(hours=h), "fc": f[f"fcst_{h}h_m"]}))
F = pd.concat(rows, ignore_index=True); O = pd.read_csv(a.observed, dtype={"station_id": str}); O["time_utc"] = pd.to_datetime(O.time_utc)
names = dict(zip(O.station_id, O.name)) if "name" in O else {}; tab = []
print(f"forecast times {F.valid.nunique()}: forecasts for {F.valid.min():%d %b %H} to {F.valid.max():%d %b %H} UTC; observed to {O.dropna(subset=['level_m']).time_utc.max():%d %b %H} UTC")
for dom, ids in DOMAINS.items():
    fig, ax = plt.subplots(2, 3, figsize=(17, 8.2), gridspec_kw={"hspace": 0.42, "wspace": 0.2})
    for r, sid in enumerate(ids):
        x = ax.flat[r]; q = F[F.station_id == sid].pivot(index="valid", columns="product", values="fc").reindex(columns=a.products); o = O[O.station_id == sid].set_index("time_utc").level_m.dropna()
        x.set_title(f"{names.get(sid, sid)} ({sid})", fontsize=12, loc="left"); x.grid(alpha=0.3); x.set_axisbelow(True); x.tick_params(labelsize=10)
        if r % 3 == 0:
            x.set_ylabel("water level (m, datum of the gauge)", fontsize=11)
        if q.dropna().empty:
            x.text(0.5, 0.5, "no forecast at this gauge\nat these forecast times", transform=x.transAxes, ha="center", va="center", fontsize=11, color="#555555"); x.plot(o.index, o.values, color=INK, lw=2.0); continue
        q = q.dropna(); t0 = q.index.min() - pd.Timedelta(hours=12); o = o[o.index >= t0]; m = q.mean(1)
        x.fill_between(q.index, q.min(1), q.max(1), color="#000000", alpha=0.10, lw=0, zorder=1); x.plot(o.index, o.values, color=INK, lw=2.0, zorder=3)
        for n in a.products:
            x.plot(q.index, q[n], color=COL.get(n, "grey"), lw=1.4, marker="o", ms=3, zorder=4)
        x.plot(q.index, m, color="#000000", lw=1.2, ls="--", zorder=5); ob = o.reindex(q.index); k = ob.notna(); rm = lambda y: 100 * float(np.sqrt(np.mean((y[k] - ob[k]) ** 2))) if k.any() else np.nan
        lo, hi = x.get_ylim(); pad = max(0.02, 0.5 * (hi - lo)); x.set_ylim(lo - 0.15 * pad, hi + 0.5 * pad)
        x.text(0.015, 0.975, (f"RMSE (cm, {int(k.sum())} h):  " + "   ".join(f"{n} {rm(q[n]):.1f}" for n in a.products) + f"   mean {rm(m):.1f}") if k.any() else "the level for these hours is not observed yet", transform=x.transAxes, va="top", ha="left", fontsize=8.8, zorder=6)
        x.text(0.015, 0.90, f"largest minus smallest of the members: mean {100 * (q.max(1) - q.min(1)).mean():.1f} cm, largest {100 * (q.max(1) - q.min(1)).max():.1f} cm", transform=x.transAxes, va="top", ha="left", fontsize=8.8, zorder=6)
        x.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 6))); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%H UTC"))
        tab.append(dict(domain=dom, station_id=sid, name=names.get(sid, ""), forecasts=len(q), hours_with_the_observed_level=int(k.sum()), **{f"rmse_{n}_cm": round(rm(q[n]), 2) for n in a.products}, rmse_mean_of_the_members_cm=round(rm(m), 2),
                        mean_largest_minus_smallest_cm=round(100 * (q.max(1) - q.min(1)).mean(), 2), largest_largest_minus_smallest_cm=round(100 * (q.max(1) - q.min(1)).max(), 2)))
    x = ax.flat[5]; x.axis("off")
    x.legend([Line2D([], [], color=INK, lw=2.0), plt.Rectangle((0, 0), 1, 1, fc="#000000", alpha=0.10, lw=0)] + [Line2D([], [], color=COL.get(n, "grey"), lw=1.6, marker="o", ms=3) for n in a.products] + [Line2D([], [], color="#000000", lw=1.2, ls="--")],
             ["observed", "range between the members"] + [f"{n}: wind and rain of the target hours from {n}" for n in a.products] + ["mean of the members"], loc="center left", frameon=False, fontsize=12, labelspacing=0.9)
    fig.suptitle(f"Real time, {F.valid.min():%d %B %Y}: water level forecast {h} h ahead by the members of the ensemble, by the hour the forecast is for\nThe five fixed stations of {dom}; a forecast from every hour, {F.valid.nunique()} forecast times.", x=0.012, ha="left", fontsize=13.5, y=0.995)
    out = f"{a.out}_{dom}_five_fixed_stations_member_lines_{h}h.png"; fig.savefig(out, dpi=160, bbox_inches="tight", pad_inches=0.1); plt.close(fig); print("->", out)
T = pd.DataFrame(tab); T.to_csv(f"{a.out}_five_fixed_stations.csv", index=False); print(T.drop(columns=["name"]).to_string(index=False))
