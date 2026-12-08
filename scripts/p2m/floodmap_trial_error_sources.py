"""Flood map trial: where the error of the water-level forecast comes from, over the scheduled forecast times.

Every scored forecast (one gauge, one forecast time, one lead) is put in one class by what the observations did between the
forecast time and the lead, and the squared error is summed per class: its share of the sum says how much of the RMSE that
class makes. The classes (the limits are choices of this program, not of the trial):
  reading   a reading that is wrong or jumps: the cases of --wrong (gauge and first / last forecast time, found by hand), and
            a jump of more than 0.3 m from one hour to the next that is back within 0.1 m one hour later
  fast      river, canal or creek whose level changed by --fast m or more within the lead (rise and fall apart)
  moderate  river, canal or creek, change of 0.1 m to --fast m
  steady    river, canal or creek, change below 0.1 m
  tidal     tide gauge, estuary / tidal channel, lake, marsh gauge (any change)
For the tidal gauges of a domain the squared error is also split into the part all gauges share at a forecast time (the mean
error of that time), the part a gauge keeps through all times (its own mean error) and the rest.
--drop SOURCE:ID ... leaves gauges out of everything.
Input : --gauges CSV (the verification.csv of every scheduled time one after the other, the forecast time in front of each
        row, no header: last observation, and observation, forecast, error per lead), --controls CSV (the control points)
Output: --out PREFIX + _classes.csv (population x lead x class), _tidal_parts.csv, _largest.csv (the 40 largest errors at
        --lead with their class); --fig PNG (share of the squared error per class at --lead, three populations)
Usage : python floodmap_trial_error_sources.py --gauges FILE --controls FILE --wrong 07376000:20261202T12:20261203T12 --out PREFIX --fig PNG
"""
from __future__ import annotations

import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 13, "mathtext.fontset": "stix"})
TIDAL = ["tide gauge", "estuary / tidal channel", "lake", "marsh"]
NAMES = {"reading": "Wrong or jumping reading", "fast rise": "River or creek, rise of {f} m or more", "fast fall": "River or creek, fall of {f} m or more", "moderate": "River or creek, change of 0.1 to {f} m",
         "steady": "River or creek, change below 0.1 m", "tidal": "Tide gauge, estuary, lake"}
BLUE, INK = "#2a78d6", "#1a1a1a"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--gauges", required=True); ap.add_argument("--controls", required=True); ap.add_argument("--wrong", nargs="*", default=[]); ap.add_argument("--drop", nargs="*", default=[]); ap.add_argument("--fast", type=float, default=0.3)
    ap.add_argument("--lead", type=int, default=6); ap.add_argument("--out", required=True); ap.add_argument("--fig", required=True); a = ap.parse_args()
    c = ["time", "source", "station_id", "name", "domains", "last_obs_m", "type"] + [f"{k}_{L}h" for L in range(1, 7) for k in ("obs", "fcst", "err")]
    v = pd.read_csv(a.gauges, names=c, dtype={"station_id": str}); v = v[~(v.source + ":" + v.station_id).isin(a.drop)].reset_index(drop=True); O = v[["last_obs_m"] + [f"obs_{L}h" for L in range(1, 7)]].to_numpy(float); F = v[[f"fcst_{L}h" for L in range(1, 7)]].to_numpy(float); d = np.diff(O, axis=1)
    cp = pd.read_csv(a.controls, dtype={"station_id": str}); v["control"] = v.station_id.isin(set(cp.station_id)); tidal = v.type.isin(TIDAL).to_numpy(); wrong = np.zeros(len(v), bool)
    for w in a.wrong:
        g, t0, t1 = w.split(":"); wrong |= ((v.station_id == g) & (v.time >= t0) & (v.time <= t1)).to_numpy()
    pops = [("all gauges with a forecast, three domains", np.ones(len(v), bool))] + [(f"gauges of {dm}", v.domains.str.split(";").apply(lambda s: dm in s).to_numpy()) for dm in ("Louisiana100m", "Galveston100m", "Texas100m")] + [("30 control points of the mapping model", v.control.to_numpy())]
    rows, big = [], None
    for L in range(1, 7):
        jump = np.zeros(len(v), bool)
        for k in range(L - 1):                                             # a jump inside the lead that is back one hour later
            jump |= (np.abs(d[:, k]) > 0.3) & (np.abs(O[:, k + 2] - O[:, k]) < 0.1)
        e = F[:, L - 1] - O[:, L]; ch = O[:, L] - O[:, 0]; ok = np.isfinite(e) & np.isfinite(ch); ac = np.abs(ch)
        cl = np.where(wrong | jump, "reading", np.where(tidal, "tidal", np.where(ac < 0.1, "steady", np.where(ac < a.fast, "moderate", np.where(ch > 0, "fast rise", "fast fall")))))
        for pn, pm in pops:
            m = pm & ok; tot = (e[m] ** 2).sum()
            for k in NAMES:
                q = m & (cl == k); n = int(q.sum())
                rows.append({"population": pn, "lead_h": L, "class": NAMES[k].format(f=a.fast), "forecasts": n, "share_of_the_forecasts_percent": 100 * n / m.sum(), "share_of_the_squared_error_percent": 100 * (e[q] ** 2).sum() / tot, "rmse_cm": 100 * np.sqrt((e[q] ** 2).mean()) if n else np.nan,
                             "mean_error_cm": 100 * e[q].mean() if n else np.nan, "mean_observed_change_m": ch[q].mean() if n else np.nan, "mean_forecast_change_m": (F[q, L - 1] - O[q, 0]).mean() if n else np.nan, "gauges": int(v.station_id[q].nunique()), "forecast_times": int(v.time[q].nunique())})
            keep = m & (cl != "reading"); k2 = keep & ~np.isin(cl, ["fast rise", "fast fall"])
            rows.append({"population": pn, "lead_h": L, "class": "all", "forecasts": int(m.sum()), "share_of_the_forecasts_percent": 100.0, "share_of_the_squared_error_percent": 100.0, "rmse_cm": 100 * np.sqrt((e[m] ** 2).mean()), "mean_error_cm": 100 * e[m].mean(), "gauges": int(v.station_id[m].nunique()), "forecast_times": int(v.time[m].nunique())})
            rows.append({"population": pn, "lead_h": L, "class": "all without the wrong or jumping readings", "forecasts": int(keep.sum()), "rmse_cm": 100 * np.sqrt((e[keep] ** 2).mean()), "mean_error_cm": 100 * e[keep].mean()})
            rows.append({"population": pn, "lead_h": L, "class": f"all without those and without the rivers that changed by {a.fast} m or more", "forecasts": int(k2.sum()), "rmse_cm": 100 * np.sqrt((e[k2] ** 2).mean()), "mean_error_cm": 100 * e[k2].mean()})
        if L == a.lead:
            x = v[["time", "source", "station_id", "name", "domains", "type", "last_obs_m", f"obs_{L}h", f"fcst_{L}h"]].copy(); x["error_cm"] = 100 * e; x["class"] = [NAMES[k].format(f=a.fast) for k in cl]; big = x[ok].reindex(x[ok].error_cm.abs().sort_values(ascending=False).index).head(40); E6, C6, OK6 = e, cl, ok
    t = pd.DataFrame(rows); t.round(2).to_csv(a.out + "_classes.csv", index=False); big.round(2).to_csv(a.out + "_largest.csv", index=False)

    parts = []                                                             # tidal gauges: shared at a time, kept by a gauge, rest
    for pn, pm in pops:
        for L in range(1, 7):
            e = F[:, L - 1] - O[:, L]; m = pm & tidal & np.isfinite(e) & ~wrong
            if m.sum() < 50:
                continue
            y = pd.DataFrame({"t": v.time[m], "g": v.station_id[m], "e": e[m]}); at = y.groupby("t").e.transform("mean"); r = y.e - at; ag = r.groupby(y.g).transform("mean"); tot = (y.e ** 2).sum()
            parts.append({"population": pn, "lead_h": L, "tidal_gauges": y.g.nunique(), "forecasts": len(y), "rmse_cm": 100 * np.sqrt(tot / len(y)), "shared_by_the_gauges_at_a_forecast_time_percent": 100 * (at ** 2).sum() / tot, "kept_by_a_gauge_through_all_times_percent": 100 * (ag ** 2).sum() / tot,
                          "rest_percent": 100 * ((r - ag) ** 2).sum() / tot, "rmse_of_the_rest_cm": 100 * np.sqrt(((r - ag) ** 2).mean())})
    pd.DataFrame(parts).round(2).to_csv(a.out + "_tidal_parts.csv", index=False)

    show = [pops[0][0], pops[1][0], pops[4][0]]; keys = [NAMES[k].format(f=a.fast) for k in ("fast rise", "fast fall", "moderate", "steady", "tidal", "reading")]; fig, ax = plt.subplots(1, 3, figsize=(15.5, 3.9), sharey=True)
    for x, pn in zip(ax, show):
        s = t[(t.population == pn) & (t.lead_h == a.lead)].set_index("class"); val = [s.loc[k, "share_of_the_squared_error_percent"] for k in keys]; yy = np.arange(len(keys))[::-1]
        x.barh(yy, val, height=0.62, color=BLUE)
        for y0, k, w in zip(yy, keys, val):
            n = int(s.loc[k, "forecasts"]); txt = f"{w:.0f}%   ({s.loc[k, 'share_of_the_forecasts_percent']:.1f}%" + (f"; {s.loc[k, 'rmse_cm']:.0f} cm)" if n else ")")
            x.text(w + 1.5, y0, txt, va="center", fontsize=11, color=INK)
        x.set_xlim(0, 100); x.set_yticks(yy); x.set_yticklabels(keys); x.set_xticks([0, 25, 50, 75, 100]); x.spines[["top", "right"]].set_visible(False); x.grid(axis="x", alpha=0.3); x.set_axisbelow(True)
        x.set_title(f"{pn[0].upper() + pn[1:]}\nRMSE {s.loc['all', 'rmse_cm']:.1f} cm, {int(s.loc['all', 'forecasts']):,} forecasts", fontsize=12.5, loc="left")
    T0, T1 = pd.to_datetime(v.time.min(), format="%Y%m%dT%H"), pd.to_datetime(v.time.max(), format="%Y%m%dT%H")
    fig.supxlabel(f"Share of the squared error of the forecast {a.lead} h ahead (%); in brackets: share of the forecasts in the class; RMSE of the class", fontsize=13, y=0.0)
    fig.suptitle(f"Flood map trial: where the error of the water-level forecast {a.lead} h ahead comes from, {v.time.nunique()} scheduled forecast times ({T0.day} {T0:%B %H} UTC to {T1.day} {T1:%B %Y %H} UTC{'; left out: ' + ', '.join(a.drop) if a.drop else ''})", fontsize=13, x=0.01, ha="left", y=1.0)
    fig.tight_layout(w_pad=1.0); fig.savefig(a.fig, dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)
    pd.set_option("display.width", 250); print(t[(t.lead_h == a.lead) & t.population.isin(show)][["population", "class", "forecasts", "share_of_the_forecasts_percent", "share_of_the_squared_error_percent", "rmse_cm", "mean_error_cm", "mean_observed_change_m", "mean_forecast_change_m", "gauges", "forecast_times"]].round(2).to_string(index=False))
    print(pd.DataFrame(parts)[lambda p: p.lead_h.isin([1, 3, 6])].round(1).to_string(index=False))
    g = pd.DataFrame({"g": v.station_id[OK6], "n": v.name[OK6], "s": E6[OK6] ** 2, "r": C6[OK6] == "reading"}); g = g[~g.r].groupby(["g", "n"]).s.sum().sort_values(ascending=False); cs = 100 * g.cumsum() / g.sum()
    print(f"without the wrong or jumping readings, lead {a.lead} h: the worst 5 / 10 / 20 / 42 of {len(g)} gauges make {cs.iloc[4]:.0f} / {cs.iloc[9]:.0f} / {cs.iloc[19]:.0f} / {cs.iloc[41]:.0f}% of the squared error")


if __name__ == "__main__":
    main()
