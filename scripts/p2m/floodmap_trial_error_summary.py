"""Flood map trial: summary of the error of the water-level forecast behind the maps over a span of forecast times.

The forecast of each scheduled time is compared with the observations 7 h 20 min later on the server (floodmap_score.sh);
this program only collects those scores. The depth of the map itself is not scored here (the marsh gauges are not real-time).
RMSE of a group over the span is given in two ways: the mean of the RMSE of the forecast times (as on the slides), and the
RMSE of all gauges and times together.
Input : --scores CSV ... (per forecast time, lead and group of stations: floodmap_trial/verify/summary_all_cycles.csv of the
        server and the scores of the times run afterwards), --gauges CSV (the verification.csv of every scheduled time one
        after the other, the forecast time in front of each row, no header), --since / --until (forecast times, UTC)
Output: --out PREFIX + _by_forecast_time.csv (the rows of --scores in the span), _summary.csv (group x lead), _by_gauge.csv
        (per gauge, lead 1 / 3 / 6 h); --fig PNG (RMSE at 1 / 3 / 6 h ahead per forecast time, one column per group)
Usage : python floodmap_trial_error_summary.py --scores A.csv B.csv --gauges FILE --since 2026-11-30 --out PREFIX --fig PNG
"""
from __future__ import annotations

import argparse
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 13, "mathtext.fontset": "stix"})
GROUPS = [("control points of the mapping model", "30 control points of the mapping model"), ("gauges of the marsh half", "146 gauges behind the marsh level"),
          ("all stations with a forecast", "All gauges with a forecast (three domains)")]
LEAD = {1: "#9ec5ea", 3: "#4a90d2", 6: "#14427e"}; TOP = 30.0
rms = lambda x: float(np.sqrt(np.nanmean(np.square(x)))) if np.isfinite(x).any() else np.nan


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--scores", nargs="+", required=True); ap.add_argument("--gauges", required=True); ap.add_argument("--since", required=True); ap.add_argument("--until", default="2100-01-01")
    ap.add_argument("--out", required=True); ap.add_argument("--fig", required=True); a = ap.parse_args(); warnings.simplefilter("ignore", RuntimeWarning)
    t = pd.concat([pd.read_csv(f) for f in a.scores]).drop_duplicates(["forecast_time_utc", "lead_h", "stations"]); t = t[(t.forecast_time_utc >= a.since) & (t.forecast_time_utc <= a.until)].sort_values(["forecast_time_utc", "stations", "lead_h"])
    t.to_csv(a.out + "_by_forecast_time.csv", index=False); nt = t.forecast_time_utc.nunique(); rows = []
    for (g, L), x in t.groupby(["stations", "lead_h"]):
        rows.append({"group": g, "how_grouped": "group of the score table", "lead_h": L, "forecast_times": x.forecast_time_utc.nunique(), "gauges": round(x.n.mean(), 1), "mean_of_the_rmse_of_the_forecast_times_cm": x.rmse_cm.mean(), "median_of_the_rmse_of_the_forecast_times_cm": x.rmse_cm.median(),
                     "largest_rmse_of_a_forecast_time_cm": x.rmse_cm.max(), "rmse_all_gauges_and_times_together_cm": np.sqrt((x.n * x.rmse_cm ** 2).sum() / x.n.sum()), "mean_error_cm": (x.n * x.mean_error_cm).sum() / x.n.sum()})
    c = ["time", "source", "station_id", "name", "domains", "last_obs_m", "type"] + [f"{k}_{L}h" for L in range(1, 7) for k in ("obs", "fcst", "err")]
    v = pd.read_csv(a.gauges, names=c, dtype={"station_id": str}); v["forecast_time_utc"] = pd.to_datetime(v.time, format="%Y%m%dT%H").dt.strftime("%Y-%m-%d %H:%M:%S"); v = v[(v.forecast_time_utc >= a.since) & (v.forecast_time_utc <= a.until)]
    sets = [(d, "domain", v[v.domains.str.split(";").apply(lambda s: d in s)]) for d in sorted({d for s in v.domains.unique() for d in s.split(";")})]
    sets += [(f"{d}: {k}", "domain and type of gauge", x) for d, _, y in sets for k, x in y.groupby("type")]
    for g, how, x in sets:
        for L in range(1, 7):
            e = x[f"err_{L}h"]; per = x.groupby("time")[f"err_{L}h"].apply(rms)
            rows.append({"group": g, "how_grouped": how, "lead_h": L, "forecast_times": x.time.nunique(), "gauges": x.station_id.nunique(), "mean_of_the_rmse_of_the_forecast_times_cm": per.mean(), "median_of_the_rmse_of_the_forecast_times_cm": per.median(),
                         "largest_rmse_of_a_forecast_time_cm": per.max(), "rmse_all_gauges_and_times_together_cm": rms(e), "mean_error_cm": float(np.nanmean(e))})
    pd.DataFrame(rows).round(2).to_csv(a.out + "_summary.csv", index=False)
    ag = {"scored_times": ("err_6h", "count")}; ag.update({f"rmse_{L}h_cm": (f"err_{L}h", rms) for L in (1, 3, 6)}); ag.update({"mean_error_6h_cm": ("err_6h", "mean"), "largest_abs_error_6h_cm": ("err_6h", lambda x: np.nanmax(np.abs(x)) if x.notna().any() else np.nan)})
    v.groupby(["source", "station_id", "name", "domains", "type"]).agg(**ag).reset_index().sort_values("rmse_6h_cm", ascending=False).round(2).to_csv(a.out + "_by_gauge.csv", index=False)

    fig, ax = plt.subplots(1, 3, figsize=(15.5, 4.3), sharey=True)
    for x, (g, head) in zip(ax, GROUPS):
        p = t[t.stations == g].pivot(index="forecast_time_utc", columns="lead_h", values="rmse_cm"); when = pd.to_datetime(p.index)
        for L, col in LEAD.items():
            x.plot(when, np.minimum(p[L], TOP), "-o", color=col, lw=2, ms=3.5, label=f"{L} h ahead")
            for d, val in zip(when, p[L]):
                if val > TOP and L == 6:
                    x.annotate(f"{val:.0f} cm", (d, TOP), xytext=(0, 5), textcoords="offset points", ha="center", fontsize=10.5, color=col, annotation_clip=False)
        x.set_title(head, fontsize=13, loc="left", pad=16); x.set_ylim(0, TOP); x.grid(alpha=0.3); x.spines[["top", "right"]].set_visible(False)
        x.xaxis.set_major_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.tick_params(axis="x", labelsize=11)
    ax[0].set_ylabel("RMSE of the water-level forecast (cm)"); ax[0].legend(frameon=False, fontsize=11, loc="upper right", ncol=3, handlelength=1.6, columnspacing=1.0); d = pd.to_datetime(t.forecast_time_utc)
    fig.suptitle(f"Flood map trial: error of the water-level forecast at each of the {nt} forecast times, {d.min().day} {d.min():%B} to {d.max().day} {d.max():%B %Y} (values above {TOP:.0f} cm written at the top)", fontsize=13, x=0.01, ha="left", y=0.99)
    fig.supxlabel("Forecast time (UTC)", fontsize=13, y=0.02); fig.tight_layout(w_pad=1.2); fig.savefig(a.fig, dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)
    s = pd.DataFrame(rows); print(f"{nt} forecast times, {t.forecast_time_utc.min()} to {t.forecast_time_utc.max()}; per-gauge rows of {v.time.nunique()} times, {v.station_id.nunique()} gauges")
    print(s[s.lead_h.isin([1, 3, 6])].pivot(index=["how_grouped", "group"], columns="lead_h", values=["mean_of_the_rmse_of_the_forecast_times_cm", "rmse_all_gauges_and_times_together_cm"]).round(1).to_string())


if __name__ == "__main__":
    main()
