"""Flood map trial: summary of the error of the water-level forecast behind the maps over a span of forecast times.

The forecast of each scheduled time is compared with the observations 7 h 20 min later on the server (floodmap_score.sh);
this program only collects those scores. The depth of the map itself is not scored here (the marsh gauges are not real-time).
RMSE of a group over the span is given in two ways: the mean of the RMSE of the forecast times (as on the slides), and the
RMSE of all gauges and times together.
With --drop SOURCE:ID ... the gauges named are left out of every number: the scores per forecast time are then made again from
the rows per gauge (--gauges; groups from --controls and --marsh-gauges) instead of being taken from --scores, which is only
used to check that the rows per gauge give the same scores when no gauge is left out.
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


def again(a, server: pd.DataFrame) -> pd.DataFrame:
    """The scores per forecast time, lead and group from the rows per gauge, without the gauges of --drop."""
    c = ["time", "source", "station_id", "name", "domains", "last_obs_m", "type"] + [f"{k}_{L}h" for L in range(1, 7) for k in ("obs", "fcst", "err")]
    v = pd.concat([pd.read_csv(f, names=c, dtype={"station_id": str}) for f in a.gauges]); key = v.source + ":" + v.station_id; cp = pd.read_csv(a.controls, dtype={"station_id": str}); mg = pd.read_csv(a.marsh_gauges, dtype={"station_id": str})
    grp = {"all stations with a forecast": np.ones(len(v), bool), "control points of the mapping model": key.isin(cp.source + ":" + cp.station_id).to_numpy(), "gauges of the marsh half": key.isin(mg.source + ":" + mg.station_id).to_numpy()}
    when = pd.to_datetime(v.time, format="%Y%m%dT%H").dt.strftime("%Y-%m-%d %H:%M:%S"); out = {}
    for name, keep in (("with", np.ones(len(v), bool)), ("without", ~key.isin(a.drop).to_numpy())):
        rows = []
        for g, m in grp.items():
            for L in range(1, 7):
                x = v[m & keep].assign(forecast_time_utc=when[m & keep]).groupby("forecast_time_utc")[f"err_{L}h"]
                rows.append(pd.DataFrame({"lead_h": L, "stations": g, "n": x.count(), "rmse_cm": x.apply(rms), "mean_error_cm": x.mean(), "median_abs_error_cm": x.apply(lambda e: e.abs().median()), "largest_abs_error_cm": x.apply(lambda e: e.abs().max())}).reset_index())
        out[name] = pd.concat(rows)
    k = ["forecast_time_utc", "lead_h", "stations"]; j = out["with"].merge(server, on=k, suffixes=("", "_server")); print(f"rows per gauge against the score table, no gauge left out: {len(j)} scores, largest difference of the RMSE {np.abs(j.rmse_cm - j.rmse_cm_server).max():.2f} cm, of the number of gauges {int(np.abs(j.n - j.n_server).max())}")
    print(f"left out: {', '.join(a.drop)} ({int((~key.isin(a.drop)).sum())} of {len(v)} rows kept)"); return out["without"]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--scores", nargs="+", required=True); ap.add_argument("--gauges", nargs="+", required=True); ap.add_argument("--since", required=True); ap.add_argument("--until", default="2100-01-01")
    ap.add_argument("--out", required=True); ap.add_argument("--fig", required=True); ap.add_argument("--drop", nargs="*", default=[]); ap.add_argument("--controls"); ap.add_argument("--marsh-gauges"); a = ap.parse_args(); warnings.simplefilter("ignore", RuntimeWarning)
    t = pd.concat([pd.read_csv(f) for f in a.scores]).drop_duplicates(["forecast_time_utc", "lead_h", "stations"])
    if a.drop:
        t = again(a, t)
    t = t[(t.forecast_time_utc >= a.since) & (t.forecast_time_utc <= a.until)].sort_values(["forecast_time_utc", "stations", "lead_h"])
    t.to_csv(a.out + "_by_forecast_time.csv", index=False); nt = t.forecast_time_utc.nunique(); rows = []
    for (g, L), x in t.groupby(["stations", "lead_h"]):
        rows.append({"group": g, "how_grouped": "group of the score table", "lead_h": L, "forecast_times": x.forecast_time_utc.nunique(), "gauges": round(x.n.mean(), 1), "mean_of_the_rmse_of_the_forecast_times_cm": x.rmse_cm.mean(), "median_of_the_rmse_of_the_forecast_times_cm": x.rmse_cm.median(),
                     "largest_rmse_of_a_forecast_time_cm": x.rmse_cm.max(), "rmse_all_gauges_and_times_together_cm": np.sqrt((x.n * x.rmse_cm ** 2).sum() / x.n.sum()), "mean_error_cm": (x.n * x.mean_error_cm).sum() / x.n.sum()})
    c = ["time", "source", "station_id", "name", "domains", "last_obs_m", "type"] + [f"{k}_{L}h" for L in range(1, 7) for k in ("obs", "fcst", "err")]
    v = pd.concat([pd.read_csv(f, names=c, dtype={"station_id": str}) for f in a.gauges]); v = v[~(v.source + ":" + v.station_id).isin(a.drop)]; v["forecast_time_utc"] = pd.to_datetime(v.time, format="%Y%m%dT%H").dt.strftime("%Y-%m-%d %H:%M:%S"); v = v[(v.forecast_time_utc >= a.since) & (v.forecast_time_utc <= a.until)]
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
    nm = len(set(a.drop) & set((lambda q: q.source + ":" + q.station_id)(pd.read_csv(a.marsh_gauges, dtype={"station_id": str})))) if a.drop else 0; left = f"; left out: {', '.join(a.drop)}" if a.drop else ""
    for x, (g, head) in zip(ax, [(g, h.replace("146", str(146 - nm))) for g, h in GROUPS]):
        p = t[t.stations == g].pivot(index="forecast_time_utc", columns="lead_h", values="rmse_cm"); when = pd.to_datetime(p.index)
        for L, col in LEAD.items():
            x.plot(when, np.minimum(p[L], TOP), "-o", color=col, lw=2, ms=3.5, label=f"{L} h ahead")
            for k, (d, val) in enumerate(zip(when, p[L])):
                if val > TOP and L == 6:
                    x.annotate(f"{val:.0f} cm", (d, TOP), xytext=(-16 if k % 2 == 0 else 16, 5), textcoords="offset points", ha="center", fontsize=10.5, color=col, annotation_clip=False)
        x.set_title(head, fontsize=13, loc="left", pad=16); x.set_ylim(0, TOP); x.grid(alpha=0.3); x.spines[["top", "right"]].set_visible(False)
        x.xaxis.set_major_locator(mdates.DayLocator(interval=1 if nt <= 44 else 2)); x.xaxis.set_minor_locator(mdates.DayLocator()); x.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); x.tick_params(axis="x", labelsize=10 if nt > 34 else 11)
    ax[0].set_ylabel("RMSE of the water-level forecast (cm)"); ax[0].legend(frameon=False, fontsize=11, loc="upper right", ncol=3, handlelength=1.6, columnspacing=1.0); d = pd.to_datetime(t.forecast_time_utc)
    fig.suptitle(f"Flood map trial: error of the water-level forecast at each of the {nt} forecast times, {d.min().day} {d.min():%B} to {d.max().day} {d.max():%B %Y} (values above {TOP:.0f} cm written at the top{left})", fontsize=13, x=0.01, ha="left", y=0.99)
    fig.supxlabel("Forecast time (UTC)", fontsize=13, y=0.02); fig.tight_layout(w_pad=1.2); fig.savefig(a.fig, dpi=200, bbox_inches="tight", pad_inches=0.05); plt.close(fig)
    s = pd.DataFrame(rows); print(f"{nt} forecast times, {t.forecast_time_utc.min()} to {t.forecast_time_utc.max()}; per-gauge rows of {v.time.nunique()} times, {v.station_id.nunique()} gauges")
    print(s[s.lead_h.isin([1, 3, 6])].pivot(index=["how_grouped", "group"], columns="lead_h", values=["mean_of_the_rmse_of_the_forecast_times_cm", "rmse_all_gauges_and_times_together_cm"]).round(1).to_string())


if __name__ == "__main__":
    main()
