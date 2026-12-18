"""Urban creeks of Houston: what the water-level forecast does in the rises of the test period, lead by lead.

Input: the files of urban_creek_hourly_forecasts.py (every hourly forecast of the test period at the urban creek gauges)
for two models: the one in use (rain of the next 6 h from the HRRR forecast) and the one trained and fed with the observed
rain of the next 6 h (upper bound, not available in real time).

A rise ("event") at a gauge: an observed peak that stands at least --rise m above the lowest level of the 24 h before it;
peaks of one gauge are at least 48 h apart. For every event and lead (1, 3, 6 h) the forecast valid at each hour that was
issued that many hours earlier is taken as one line, and from it
    share_at_peak   (forecast at the hour of the observed peak - level before the rise) / observed rise
    share_peak      (highest forecast within 6 h of the observed peak - level before the rise) / observed rise
    late_h          hour of the highest forecast (6 h before to 12 h after the peak) minus hour of the observed peak
    rmse_cm         RMSE over 24 h before to 24 h after the peak
Also per event: hours from the lowest level to the peak, and hours the level took from 10% to 90% of the rise.

Output (in --out): events.csv (one row per event, model and lead), summary.csv, by_gauge.csv, two figures.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9, "mathtext.fontset": "stix",
                     "axes.spines.top": False, "axes.spines.right": False, "legend.fontsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8})
INK = "#1a1a19"
LEAD_COL = {1: "#f6cdb8", 3: "#ee9468", 6: "#d6450c"}
LEADS = (1, 3, 6)
MODELS = [("hrrr", "Rain of the next 6 h from the HRRR forecast\n(model in use, mean of 5 models)"),
          ("observed", "Rain of the next 6 h as observed afterwards\n(upper bound, not available in real time)")]
FIG_GAUGES = ["08074500", "08075000", "08073600", "08076000", "08069000"]     # Whiteoak, Brays, Buffalo, Greens, Cypress


def lead_line(fc: np.ndarray, h: int) -> np.ndarray:
    """fc (hour, 6) of one gauge, forecast made at that hour -> the forecast valid at each hour issued h hours earlier."""
    out = np.full(fc.shape[0] + 6, np.nan, np.float32); out[h:h + fc.shape[0]] = fc[:, h - 1]
    return out


def events_of(obs: np.ndarray, rise_m: float, apart: int = 48, most: int = 40) -> list[tuple[int, int, float]]:
    """(hour of the peak, hour of the lowest level in the 24 h before, level before the rise)."""
    o = obs.copy(); found = []
    while len(found) < most and np.isfinite(o).any():
        pk = int(np.nanargmax(o))
        if pk < 30 or pk > len(o) - 30:
            o[max(0, pk - apart):pk + apart] = np.nan; continue
        pre = obs[pk - 24:pk]
        if np.isfinite(pre).sum() < 18 or np.isfinite(obs[pk - 6:pk + 7]).sum() < 11:
            o[max(0, pk - apart):pk + apart] = np.nan; continue
        b = int(np.nanargmin(pre)) + pk - 24
        if obs[pk] - obs[b] < rise_m:
            if obs[pk] - np.nanmin(obs) < rise_m:
                break                                         # nothing higher is left: no further event can reach the rise
            o[max(0, pk - apart):pk + apart] = np.nan; continue
        found.append((pk, b, float(obs[b]))); o[max(0, pk - apart):pk + apart] = np.nan
    return found


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hrrr", required=True); ap.add_argument("--observed", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--rise", type=float, default=1.0)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    z = {k: dict(np.load(f, allow_pickle=True)) for k, f in (("hrrr", a.hrrr), ("observed", a.observed))}     # read once: an npz unpacks an array at every access
    ids = z["hrrr"]["station_id"].astype(str); assert (ids == z["observed"]["station_id"].astype(str)).all()
    time = z["hrrr"]["time"]; names = z["hrrr"]["name"].astype(str); obs_all = z["hrrr"]["obs"]
    rows = []
    for k, sid in enumerate(ids):
        obs = obs_all[k]
        for pk, b, base in events_of(obs, a.rise):
            rise = float(obs[pk] - base); seg = obs[b:pk + 1]
            lo10, hi90 = base + 0.1 * rise, base + 0.9 * rise
            t10 = int(np.argmax(seg >= lo10)); t90 = int(np.argmax(seg >= hi90))
            for key, _ in MODELS:
                fc = z[key]["fc"][k]
                for h in LEADS:
                    f = lead_line(fc, h)
                    w = f[pk - 6:pk + 13]; n6 = f[pk - 6:pk + 7]
                    if not np.isfinite(f[pk]) or np.isfinite(n6).sum() < 9:
                        continue
                    e = f[pk - 24:pk + 25] - obs[pk - 24:pk + 25]
                    rows.append(dict(station_id=sid, name=names[k], peak_time=str(time[pk]), observed_rise_m=round(rise, 3), hours_lowest_to_peak=pk - b, hours_10_to_90_percent=t90 - t10,
                                     model=key, lead_h=h, share_at_peak=(f[pk] - base) / rise, share_peak=(np.nanmax(n6) - base) / rise,
                                     late_h=int(np.nanargmax(w)) - 6, rmse_cm=100 * float(np.sqrt(np.nanmean(e ** 2)))))
    ev = pd.DataFrame(rows)
    # the same events for both models and all leads
    n = ev.groupby(["station_id", "peak_time"]).size(); keep = n[n == len(MODELS) * len(LEADS)].index
    ev = ev.set_index(["station_id", "peak_time"]).loc[keep].reset_index()
    ev.round(4).to_csv(out / "events.csv", index=False)
    one = ev[(ev.model == "hrrr") & (ev.lead_h == 6)]
    print(f"{one.station_id.nunique()} gauges of {len(ids)} with a rise of {a.rise} m or more; {len(one)} events; observed rise median {one.observed_rise_m.median():.2f} m; "
          f"lowest level to peak, median {one.hours_lowest_to_peak.median():.0f} h; 10% to 90% of the rise, median {one.hours_10_to_90_percent.median():.0f} h "
          f"(quarter of the events within {one.hours_10_to_90_percent.quantile(0.25):.0f} h, three quarters within {one.hours_10_to_90_percent.quantile(0.75):.0f} h)")
    g = ev.groupby(["model", "lead_h", "station_id"])[["share_at_peak", "share_peak", "late_h", "rmse_cm"]].median().reset_index()
    g.round(4).to_csv(out / "by_gauge.csv", index=False)
    s = []
    for (m, h), d in g.groupby(["model", "lead_h"]):
        e = ev[(ev.model == m) & (ev.lead_h == h)]
        s.append(dict(model=m, lead_h=h, gauges=len(d), events=len(e), share_at_peak_mean=d.share_at_peak.mean(), share_at_peak_median=d.share_at_peak.median(),
                      share_peak_mean=d.share_peak.mean(), share_peak_median=d.share_peak.median(), late_h_mean=d.late_h.mean(), late_h_median=d.late_h.median(),
                      rmse_cm_mean=d.rmse_cm.mean(), rmse_cm_median=d.rmse_cm.median(), events_with_half_the_rise_at_peak=float((e.share_at_peak >= 0.5).mean())))
    s = pd.DataFrame(s); s.round(3).to_csv(out / "summary.csv", index=False)
    pd.set_option("display.width", 250); print(s.round(2).to_string(index=False))

    # figure 1: share of the rise that is forecast at the hour of the observed peak, per gauge, by lead; and how fast the creeks rise
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.5), gridspec_kw={"wspace": 0.28, "width_ratios": [1, 1, 0.9]})
    for ax, (key, title) in zip(axes[:2], MODELS):
        data = [100 * g[(g.model == key) & (g.lead_h == h)].share_at_peak.clip(-0.2, 1.4).to_numpy() for h in LEADS]
        bp = ax.boxplot(data, positions=range(3), widths=0.55, patch_artist=True, showfliers=False, medianprops=dict(color=INK, lw=1.2), whiskerprops=dict(color="#77776f"), capprops=dict(color="#77776f"))
        for p, h in zip(bp["boxes"], LEADS):
            p.set(facecolor=LEAD_COL[h], edgecolor="#77776f", lw=0.6)
        rng = np.random.default_rng(0)
        for i, d in enumerate(data):
            ax.scatter(i + rng.uniform(-0.18, 0.18, len(d)), d, s=5, color=INK, alpha=0.35, lw=0, zorder=3)
            ax.text(i, 146, f"median {np.median(d):.0f}%", ha="center", va="top", fontsize=8.3)
        ax.axhline(100, color="#77776f", lw=0.6, ls=(0, (4, 3))); ax.set_ylim(-25, 150); ax.set_xticks(range(3)); ax.set_xticklabels([f"{h} h ahead" for h in LEADS])
        ax.set_title(title, loc="left", fontsize=8.8, linespacing=1.25); ax.grid(axis="y", color="#e3e3df", lw=0.5); ax.set_axisbelow(True)
    axes[0].set_ylabel("share of the observed rise that is forecast\nat the hour of the observed peak (%)")
    ax = axes[2]; d = one.hours_10_to_90_percent.clip(0, 24)
    ax.hist(d, bins=np.arange(-0.5, 25.5, 1), color="#a3a39c", edgecolor="white", lw=0.4)
    ax.axvline(6, color=LEAD_COL[6], lw=1.0); ax.text(6.3, ax.get_ylim()[1] * 0.93, "6 h", color=LEAD_COL[6], fontsize=8.5)
    ax.set_xlabel("hours the level took from 10% to 90% of the rise"); ax.set_ylabel("events"); ax.set_title(f"How fast the creeks rise\n({len(one)} events at {one.station_id.nunique()} gauges)", loc="left", fontsize=8.8, linespacing=1.25)
    fig.suptitle(f"Urban creeks of Houston, test period 2024 to 2025: rises of {a.rise:g} m or more. One dot per gauge (median of its events)", x=0.012, ha="left", fontsize=10.5, y=1.04)
    fig.savefig(out / "urban_creek_share_of_the_rise_by_lead.png", dpi=300, bbox_inches="tight", pad_inches=0.05); plt.close(fig)

    # figure 2: gauges in Hurricane Beryl, one column per model, one continuous line per lead
    sel = [s_ for s_ in FIG_GAUGES if s_ in ids]
    t0, t1 = np.datetime64("2024-07-07T00"), np.datetime64("2024-07-11T00"); i0, i1 = np.searchsorted(time, t0), np.searchsorted(time, t1)
    fig, axes = plt.subplots(len(sel), 2, figsize=(9.6, 2.25 * len(sel)), sharey="row", sharex=True, gridspec_kw={"wspace": 0.08, "hspace": 0.22})
    tt = time[i0:i1].astype("datetime64[m]").astype(object)
    for i, sid in enumerate(sel):
        k = int(np.where(ids == sid)[0][0]); o = obs_all[k, i0:i1]; pk = int(np.nanargmax(o))
        for j, (key, title) in enumerate(MODELS):
            ax = axes[i, j]
            ax.axvspan(tt[max(0, pk - 12)], tt[min(len(tt) - 1, pk + 12)], color="#000000", alpha=0.05, lw=0)
            txt = []
            for h in LEADS:
                f = lead_line(z[key]["fc"][k], h)[i0:i1]
                ax.plot(tt, f, color=LEAD_COL[h], lw=1.0, zorder=4)
                txt.append(f"{h} h {100 * np.sqrt(np.nanmean((f - o) ** 2)):.0f}")
            ax.plot(tt, o, color=INK, lw=1.1, zorder=5)
            if j == 1:
                lo_, hi_ = ax.get_ylim(); ax.set_ylim(lo_, hi_ + 0.28 * (hi_ - lo_))
            ax.text(0.03, 0.96, "RMSE (cm)\n" + "   ".join(txt), transform=ax.transAxes, va="top", ha="left", fontsize=7.8, color=INK, linespacing=1.25,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.85), zorder=6)
            ax.xaxis.set_major_locator(mdates.DayLocator()); ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{mdates.num2date(x).day} {mdates.num2date(x):%b}"))
            ax.grid(axis="y", color="#e3e3df", lw=0.5); ax.set_axisbelow(True)
            if i == 0:
                ax.set_title(title, loc="left", fontsize=8.8, linespacing=1.25)
            if j == 0:
                nm = names[k].replace(", TX", "")
                ax.set_ylabel(f"{nm}\n(USGS {sid})\nwater level (m)", fontsize=8.2, linespacing=1.25)
    from matplotlib.lines import Line2D
    fig.legend([Line2D([], [], color=INK, lw=1.1)] + [Line2D([], [], color=LEAD_COL[h], lw=1.2) for h in LEADS], ["observed"] + [f"forecast issued {h} h earlier" for h in LEADS],
               loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 0.062))
    fig.suptitle("Urban creeks of Houston in Hurricane Beryl, 7 to 10 July 2024 (UTC): water-level forecast 1, 3 and 6 h ahead", x=0.012, ha="left", fontsize=10.5, y=0.925)
    fig.savefig(out / "urban_creek_stations_beryl.png", dpi=300, bbox_inches="tight", pad_inches=0.05); plt.close(fig)
    print("->", out)


if __name__ == "__main__":
    main()
