"""Francine case: is the tide of the open boundary (HYCOM) itself too large in the west, or does the model enlarge it?

The run has a tidal range about 20% too large at the two westernmost gauges on the open coast (Texas Point, Calcasieu Pass).
Check without any model run: the hourly water level of HYCOM (ESPC-D-V02, the source of the open boundary) at its sea point
nearest to each gauge on the open coast, beside the observation and the run, five days before to five days after the landfall.
Three numbers per series, each as a ratio to the observation:
    the standard deviation of the ten days (as in the validation of the run);
    the standard deviation of the tide: the series minus its 25 h running mean, without the day before and after the landfall;
    the highest level above the mean of the ten days.
Input : --hycom FILES (surf_el, hourly), --series (_fig_data.npz of run_fig_batch.py), --stations (_stations.csv of run_error_summary.py)
Output: --out PREFIX: .csv (one row per gauge), .png
Usage : python hycom_tide_at_gauges.py --hycom data/francine_prep/hycom_ssh/ssh_*.nc --series deliverables/35_floodmap/francine_run_validation_fig_data.npz
            --stations deliverables/35_floodmap/francine_run_error_summary_stations.csv --out deliverables/35_floodmap/francine_run_hycom_tide_at_gauges
"""
from __future__ import annotations

import argparse
import glob

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import netCDF4 as nc
import numpy as np
import pandas as pd

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 10, "axes.titlesize": 10.5, "axes.labelsize": 10, "axes.linewidth": 0.6, "mathtext.fontset": "stix"})
INK, MODEL, HYCOM = "#111111", "#3a7bbf", "#d2691e"
LANDFALL = pd.Timestamp("2024-09-11 22:00")


def tide(x: pd.Series) -> pd.Series:
    """The series minus its 25 h running mean (centred); the first and last 12 h are lost."""
    return x - x.rolling(25, center=True, min_periods=25).mean()


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--hycom", nargs="+", required=True); ap.add_argument("--series", required=True); ap.add_argument("--stations", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--group", default="open coast and passes"); a = ap.parse_args()
    z = np.load(a.series, allow_pickle=True); t = pd.DatetimeIndex(z["time"]); st = pd.read_csv(a.stations, dtype={"station_id": str}); ids = {k.split(" | ")[1] for k in z.files if " | " in k}
    st["station_id"] = [s if s in ids else next((i for i in ids if i.lstrip("0") == s), s) for s in st.station_id]; st = st[(st.group == a.group) & st.station_id.isin(ids)].sort_values("lon").reset_index(drop=True)

    H, T = [], []                                                              # HYCOM: the files overlap by one record
    for f in sorted(sum((glob.glob(p) for p in a.hycom), [])):
        d = nc.Dataset(f); lat, lon = np.array(d["lat"][:]), np.array(d["lon"][:]); tv = d["time"]; T.append(pd.DatetimeIndex(nc.num2date(tv[:], tv.units, only_use_cftime_datetimes=False)).round("h")); H.append(np.ma.filled(d["surf_el"][:].astype(np.float32), np.nan)); d.close()
    T = np.concatenate([x.values for x in T]); H = np.concatenate(H); _, first = np.unique(T, return_index=True); T, H = pd.DatetimeIndex(T[first]), H[first]; lon = np.where(lon > 180, lon - 360, lon)
    pos = T.get_indexer(t); assert (pos >= 0).all(), "HYCOM does not cover the ten days"; H = H[pos]; sea = np.isfinite(H).all(0); LON, LAT = np.meshgrid(lon, lat)
    calm = np.abs((t - LANDFALL) / pd.Timedelta("1h")) > 24; rows, S = [], {}
    for r in st.itertuples():
        km = np.hypot((LON - r.lon) * 111.2 * np.cos(np.deg2rad(r.lat)), (LAT - r.lat) * 111.2); km[~sea] = np.inf; j, i = np.unravel_index(np.argmin(km), km.shape)
        s = {"observed": pd.Series(z[f"observed | {r.station_id}"].astype(float), t), "model": pd.Series(z[f"model_datum_difference_removed | {r.station_id}"].astype(float), t), "hycom": pd.Series(H[:, j, i].astype(float), t)}
        ok = np.isfinite(s["observed"].to_numpy()) & np.isfinite(s["model"].to_numpy()); s = {k: (v - v[ok].mean()) for k, v in s.items()}; S[r.station_id] = s; row = {"station_id": r.station_id, "name": r.name, "lon": r.lon, "lat": r.lat, "hycom_point_lon": lon[i], "hycom_point_lat": lat[j], "hycom_point_km_from_gauge": km[j, i], "hours": int(ok.sum())}
        for k, v in s.items():
            td = tide(v); q = ok & calm & np.isfinite(td.to_numpy()) & np.isfinite(tide(s["observed"]).to_numpy()); row[f"std_ten_days_{k}_m"] = float(v[ok].std()); row[f"std_tide_{k}_m"] = float(td[q].std()); row[f"highest_above_mean_{k}_m"] = float(v[ok].max())
        for k in ("model", "hycom"):
            row[f"std_ten_days_{k}_over_observed"] = row[f"std_ten_days_{k}_m"] / row["std_ten_days_observed_m"]; row[f"std_tide_{k}_over_observed"] = row[f"std_tide_{k}_m"] / row["std_tide_observed_m"]
        row["correlation_tide_hycom_observed"] = float(np.corrcoef(tide(s["hycom"])[q], tide(s["observed"])[q])[0, 1]); row["correlation_tide_model_observed"] = float(np.corrcoef(tide(s["model"])[q], tide(s["observed"])[q])[0, 1]); rows.append(row)
    R = pd.DataFrame(rows); R.to_csv(a.out + ".csv", index=False); pd.set_option("display.width", 250)
    print(R[["name", "lon", "hycom_point_km_from_gauge", "std_tide_observed_m", "std_tide_hycom_over_observed", "std_tide_model_over_observed", "std_ten_days_hycom_over_observed", "std_ten_days_model_over_observed", "highest_above_mean_observed_m", "highest_above_mean_hycom_m", "highest_above_mean_model_m", "correlation_tide_hycom_observed", "correlation_tide_model_observed"]].round(2).to_string())

    n = len(R); fig = plt.figure(figsize=(12.4, 1.55 * n + 1.5)); gs = fig.add_gridspec(n, 2, width_ratios=[2.5, 1], left=0.055, right=0.985, top=1 - 1.0 / (1.55 * n + 1.5), bottom=0.07, hspace=0.42, wspace=0.34)
    for k, r in enumerate(R.itertuples()):
        ax = fig.add_subplot(gs[k, 0]); s = S[r.station_id]; ax.plot(t, s["observed"], color=INK, lw=1.3, label="observed"); ax.plot(t, s["hycom"], color=HYCOM, lw=1.1, label="HYCOM, the source of the open boundary, at its sea point nearest to the gauge"); ax.plot(t, s["model"], color=MODEL, lw=1.1, label="numerical model at the gauge")
        ax.axvline(LANDFALL, color="0.4", lw=0.7, ls="--"); ax.set_xlim(t[0], t[-1]); ax.grid(alpha=0.3, lw=0.4); ax.spines[["top", "right"]].set_visible(False); ax.tick_params(labelsize=8.5, length=2.5); ax.set_ylabel("m", fontsize=9)
        ax.set_title(f"{r.name}  ({-r.lon:.2f}°W; HYCOM point {r.hycom_point_km_from_gauge:.0f} km away)    tide: HYCOM {r.std_tide_hycom_over_observed:.2f}, model {r.std_tide_model_over_observed:.2f} times the observed", loc="left", fontsize=9.5, pad=3)
        ax.xaxis.set_major_locator(mdates.DayLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b") if k == n - 1 else plt.NullFormatter())
        if k == 0:
            fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.05, 1 - 0.52 / (1.55 * n + 1.5)), ncol=3, frameon=False, fontsize=9.5, handlelength=1.8, columnspacing=1.6)
    bx = fig.add_subplot(gs[:, 1]); y = np.arange(n)[::-1]
    bx.axvline(1, color="0.3", lw=0.8); bx.plot(R.std_tide_hycom_over_observed, y, "o", color=HYCOM, ms=7, label="HYCOM"); bx.plot(R.std_tide_model_over_observed, y, "s", color=MODEL, ms=6.5, label="numerical model")
    for yy, r in zip(y, R.itertuples()):
        bx.plot([r.std_tide_hycom_over_observed, r.std_tide_model_over_observed], [yy, yy], color="0.6", lw=0.8, zorder=0)
    bx.set_yticks(y); bx.set_yticklabels([f"{nm.split(',')[0].split(' NW of')[0]}\n{-lo:.2f}°W" for nm, lo in zip(R.name, R.lon)], fontsize=8.5); bx.set_xlabel("Size of the tide, as a ratio to the observed\n(standard deviation after removing the 25 h mean,\nwithout the day before and after the landfall)", fontsize=9.5)
    bx.grid(axis="x", alpha=0.3, lw=0.4); bx.spines[["top", "right"]].set_visible(False); bx.legend(frameon=False, fontsize=9.5, loc="lower right"); bx.set_ylim(-0.6, n - 0.4); lo_, hi_ = min(R.std_tide_hycom_over_observed.min(), R.std_tide_model_over_observed.min()), max(R.std_tide_hycom_over_observed.max(), R.std_tide_model_over_observed.max()); bx.set_xlim(min(0.6, lo_ - 0.05), max(1.4, hi_ + 0.05))
    fig.suptitle("Hurricane Francine, five days before to five days after the landfall (dashed): water level at the gauges on the open coast, west to east;\neach series with its own mean of the ten days removed", x=0.012, ha="left", fontsize=11.5, y=0.995, linespacing=1.3)
    fig.savefig(a.out + ".png", dpi=170); print("->", a.out + ".csv", a.out + ".png")


if __name__ == "__main__":
    main()
