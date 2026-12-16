"""Can the water level of a river between two gauges be had from the gauges? Offline test on the hourly records since 2010
(Galveston100m and Texas100m; no numerical model, no mapping model).

Every USGS gauge with a known datum that has a gauge upstream and a gauge downstream on the same main stem (NHDPlus level
path, river distances from config/station_flowline_attrs.csv) is hidden in turn, and its level (NAVD88) is worked out from
the two neighbours:
  nearest gauge, level as it is       the level of the nearer neighbour carried flat (what is done on the marsh)
  straight line along the river       (1 - a) * upstream + a * downstream, a = share of the river distance from the upstream gauge
  the same less its fixed difference  the mean difference of the test years taken off: what is left when the low-water line of
                                      the river between the gauges is known from elsewhere (a finer terrain), the changing part
  fitted on the gauge's own record    least squares of the hidden gauge on the two neighbours (now and 12 h earlier), fitted on
                                      2010-2022 without the weeks of Harvey: possible only where a record exists, the ceiling
Scored on 2023-2026 (hours with the three gauges): RMSE over all hours and over the high water (hours above the 95th percentile
of the hidden gauge), and the peak of Harvey (24 August to 10 September 2017).
Inputs : data/p2m_three_domains_v1/river_bed_check_v1/{gauge_between_two_gauges.csv, river_gauges_with_network.csv,
         long_records_river_gauges.npz (rows of sv7 data/dataset_v6/values.npy)}
Outputs: <out>.csv, <out>_by_river.csv, <out>.png
Usage  : python scripts/p2m/river_between_gauges_test.py --out deliverables/35_floodmap/river_level_between_gauges_test
"""
import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
ap = argparse.ArgumentParser(); ap.add_argument("--dir", default="data/p2m_three_domains_v1/river_bed_check_v1"); ap.add_argument("--out", required=True); ap.add_argument("--examples", nargs="+", default=["08111850", "08066500", "08073600"]); a = ap.parse_args(); D = Path(a.dir)
for sfx in (".csv", "_by_river.csv", ".png"):
    assert not Path(a.out + sfx).exists(), f"{a.out + sfx} exists"
T = pd.read_csv(D / "gauge_between_two_gauges.csv", dtype={"up": str, "mid": str, "down": str}); G = pd.read_csv(D / "river_gauges_with_network.csv", dtype={"station_id": str}).set_index("station_id")
Z = np.load(D / "long_records_river_gauges.npz"); tt = pd.to_datetime(Z["time"]); ids = [str(s) for s in Z["station_id"]]; lev = {s: Z["values"][k].astype(float) + float(G.to_navd88_add_m.get(s, np.nan)) for k, s in enumerate(ids)}
test = np.asarray(tt >= pd.Timestamp("2023-01-01")); hv = np.asarray((tt >= pd.Timestamp("2017-08-24")) & (tt <= pd.Timestamp("2017-09-10"))); fit = ~test & ~np.asarray((tt >= pd.Timestamp("2017-08-15")) & (tt <= pd.Timestamp("2017-09-30")))
rmse = lambda e: float(np.sqrt(np.mean(e ** 2))) if len(e) else np.nan
rows, keep = [], {}
for _, r in T.iterrows():
    if r.km_up < 0.5 or r.km_down < 0.5 or any(s not in lev for s in (r.up, r.mid, r.down)):
        continue
    U, M, Dn = lev[r.up], lev[r.mid], lev[r.down]; ok = np.isfinite(U) & np.isfinite(M) & np.isfinite(Dn); w = r.km_up / (r.km_up + r.km_down)
    if (ok & test).sum() < 2000 or (ok & fit).sum() < 8760:
        continue
    near = U if r.km_up <= r.km_down else Dn; line = (1 - w) * U + w * Dn; s = ok & test; fixed = float(np.mean(line[s] - M[s]))
    X = lambda: np.column_stack([np.ones(len(U)), U, Dn, np.roll(U, 12), np.roll(Dn, 12)]); A = X(); okx = ok & np.isfinite(A).all(1); okx[:12] = False
    beta = np.linalg.lstsq(A[okx & fit], M[okx & fit], rcond=None)[0]; fitted = A @ beta
    hi = s & (M > np.nanpercentile(M[s], 95)); h = ok & hv; pk = lambda x: float(np.max(x[h]) - np.max(M[h])) if h.sum() >= 100 else np.nan
    rows.append(dict(river=r.river, station_id=r.mid, name=r.mid_name, domain=r.domain, km_to_the_upstream_gauge=r.km_up, km_to_the_downstream_gauge=r.km_down, lake_between_km2=np.nanmax([r.lake_up_km2, r.lake_down_km2, 0.0]),
                     hours_scored=int(s.sum()), fall_between_the_neighbours_m=float(np.mean(U[s] - Dn[s])), range_of_the_gauge_m=float(np.nanpercentile(M[s], 99.5) - np.nanpercentile(M[s], 0.5)),
                     rmse_nearest_flat_m=rmse(near[s] - M[s]), rmse_straight_line_m=rmse(line[s] - M[s]), fixed_difference_m=fixed, rmse_straight_line_less_fixed_m=rmse(line[s] - fixed - M[s]), rmse_fitted_own_record_m=rmse(fitted[s & okx] - M[s & okx]),
                     high_water_rmse_nearest_flat_m=rmse(near[hi] - M[hi]), high_water_rmse_straight_line_less_fixed_m=rmse(line[hi] - fixed - M[hi]), high_water_rmse_fitted_own_record_m=rmse(fitted[hi & okx] - M[hi & okx]),
                     harvey_peak_observed_m=float(np.max(M[h])) if h.sum() >= 100 else np.nan, harvey_peak_straight_line_less_fixed_m=pk(line - fixed), harvey_peak_fitted_own_record_m=pk(np.where(okx, fitted, -np.inf))))
    keep[r.mid] = (M, line - fixed, fitted, near, ok, r)
R = pd.DataFrame(rows); R.round(3).to_csv(a.out + ".csv", index=False); COLS = ["rmse_nearest_flat_m", "rmse_straight_line_m", "rmse_straight_line_less_fixed_m", "rmse_fitted_own_record_m"]
print(f"{len(R)} hidden gauges on {R.river.nunique()} rivers, scored on 2023-2026; RMSE per gauge, mean / median")
def line_of(q, label):
    print(f"  {label:44s} ({len(q):2d})  nearest gauge flat {q.rmse_nearest_flat_m.mean():.2f} / {q.rmse_nearest_flat_m.median():.2f} m   straight line {q.rmse_straight_line_m.mean():.2f} / {q.rmse_straight_line_m.median():.2f} m   "
          f"less the fixed difference {q.rmse_straight_line_less_fixed_m.mean():.2f} / {q.rmse_straight_line_less_fixed_m.median():.2f} m   fitted on its own record {q.rmse_fitted_own_record_m.mean():.2f} / {q.rmse_fitted_own_record_m.median():.2f} m")
line_of(R, "all"); line_of(R[R.lake_between_km2 < 1], "no lake between the gauges"); line_of(R[R.lake_between_km2 >= 1], "a lake between the gauges")
q = R[R.lake_between_km2 < 1]; print(f"  high water (above the 95th percentile), no lake: nearest flat {q.high_water_rmse_nearest_flat_m.mean():.2f} / {q.high_water_rmse_nearest_flat_m.median():.2f} m   straight line less fixed {q.high_water_rmse_straight_line_less_fixed_m.mean():.2f} / {q.high_water_rmse_straight_line_less_fixed_m.median():.2f} m   "
      f"fitted {q.high_water_rmse_fitted_own_record_m.mean():.2f} / {q.high_water_rmse_fitted_own_record_m.median():.2f} m")
hq = q[np.isfinite(q.harvey_peak_straight_line_less_fixed_m)]; print(f"  peak of Harvey, no lake ({len(hq)} gauges): straight line less fixed minus observed mean {hq.harvey_peak_straight_line_less_fixed_m.mean():+.2f} m, mean / median of the size {hq.harvey_peak_straight_line_less_fixed_m.abs().mean():.2f} / {hq.harvey_peak_straight_line_less_fixed_m.abs().median():.2f} m; "
      f"fitted {hq.harvey_peak_fitted_own_record_m.mean():+.2f} m, {hq.harvey_peak_fitted_own_record_m.abs().mean():.2f} / {hq.harvey_peak_fitted_own_record_m.abs().median():.2f} m")
print(f"  fixed difference of the straight line (line minus observed): {R.fixed_difference_m.min():+.1f} to {R.fixed_difference_m.max():+.1f} m, mean / median of the size {R.fixed_difference_m.abs().mean():.2f} / {R.fixed_difference_m.abs().median():.2f} m")
B = R.groupby("river").agg(gauges=("station_id", "count"), km_between_neighbours_mean=("km_to_the_upstream_gauge", lambda x: float((x + R.loc[x.index, "km_to_the_downstream_gauge"]).mean())), fall_between_the_neighbours_m=("fall_between_the_neighbours_m", "mean"),
                           **{c + "_mean": (c, "mean") for c in COLS}, **{c + "_median": (c, "median") for c in COLS}, high_water_less_fixed_mean=("high_water_rmse_straight_line_less_fixed_m", "mean"), harvey_peak_size_mean=("harvey_peak_straight_line_less_fixed_m", lambda x: x.abs().mean())).sort_values("gauges", ascending=False)
B.round(2).to_csv(a.out + "_by_river.csv"); pd.set_option("display.width", 250); print(B[["gauges", "km_between_neighbours_mean", "fall_between_the_neighbours_m"] + [c + "_mean" for c in COLS] + ["high_water_less_fixed_mean", "harvey_peak_size_mean"]].round(2).to_string())

INK = "#111111"; C = {"rmse_nearest_flat_m": "#9a9a9a", "rmse_straight_line_m": "#ee9468", "rmse_straight_line_less_fixed_m": "#d6450c", "rmse_fitted_own_record_m": "#2a6fb0"}
LAB = {"rmse_nearest_flat_m": "level of the nearest gauge, carried flat", "rmse_straight_line_m": "straight line along the river between the two neighbours", "rmse_straight_line_less_fixed_m": "the same less its fixed difference", "rmse_fitted_own_record_m": "fitted on the gauge's own record (only where a record exists)"}
n = len(a.examples); fig = plt.figure(figsize=(13.2, 8.6)); gs = fig.add_gridspec(n, 2, width_ratios=[1.0, 1.05], wspace=0.16, hspace=0.42); x = fig.add_subplot(gs[:, 0]); Rs = R.sort_values(["river", "km_to_the_upstream_gauge"]).reset_index(drop=True); y = np.arange(len(Rs))[::-1]
for c in COLS:
    x.scatter(np.clip(Rs[c], 0.02, 30), y, s=20, color=C[c], zorder=3, label=LAB[c], edgecolor="white", lw=0.4)
x.set_xscale("log"); x.set_xlim(0.02, 30); x.set_yticks(y); x.set_yticklabels([f"{nm.split(',')[0][:38]}{' *' if lk >= 1 else ''}" for nm, lk in zip(Rs.name, Rs.lake_between_km2)], fontsize=6.8); x.set_ylim(-1, len(Rs))
x.set_xticks([0.03, 0.1, 0.3, 1, 3, 10]); x.set_xticklabels(["0.03", "0.1", "0.3", "1", "3", "10"]); x.set_xlabel("RMSE of the level worked out for the hidden gauge, 2023-2026 (m, log scale)", fontsize=9.5); x.grid(axis="x", color="#e3e3df", lw=0.5); x.set_axisbelow(True)
x.legend(loc="lower center", bbox_to_anchor=(0.36, 1.035), fontsize=8.6, frameon=False, ncol=1); x.set_title("(a) every hidden gauge (* a lake between the gauges)", fontsize=10.5, loc="right", y=1.0)
for i, sid in enumerate(a.examples):
    z = fig.add_subplot(gs[i, 1]); M, ln, ft, near, ok, r = keep[sid]; wz = np.asarray((tt >= pd.Timestamp("2017-08-22")) & (tt <= pd.Timestamp("2017-09-12")))
    z.plot(tt[wz], near[wz], color=C["rmse_nearest_flat_m"], lw=1.0, label="nearest gauge, flat"); z.plot(tt[wz], ln[wz], color=C["rmse_straight_line_less_fixed_m"], lw=1.2, label="straight line less the fixed difference"); z.plot(tt[wz], ft[wz], color=C["rmse_fitted_own_record_m"], lw=1.0, label="fitted on its own record (Harvey left out)")
    z.plot(tt[wz], M[wz], color=INK, lw=1.2, label="observed"); z.set_title(f"{r.mid_name.split(',')[0]} (USGS {sid}): {r.km_up:.0f} km below and {r.km_down:.0f} km above its neighbours", fontsize=9.5, loc="left")
    z.xaxis.set_major_locator(mdates.DayLocator(interval=4)); z.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); z.set_ylabel("Water level (m, NAVD88)", fontsize=8.8); z.grid(axis="y", color="#e3e3df", lw=0.5); z.tick_params(labelsize=8.5)
    if i == 0:
        z.legend(fontsize=7.8, frameon=False, loc="upper right"); z.text(0.0, 1.22, "(b) Harvey 2017 at three hidden gauges", transform=z.transAxes, fontsize=10.5)
for z in fig.axes:
    for s in ("top", "right"):
        z.spines[s].set_visible(False)
x.tick_params(axis="x", labelsize=8.8); fig.suptitle("Galveston100m and Texas100m: the level of a river gauge worked out from the gauge upstream and the gauge downstream (hourly records, NAVD88)", fontsize=12, y=0.99)
fig.subplots_adjust(left=0.20, right=0.985, top=0.84, bottom=0.06); fig.savefig(a.out + ".png", dpi=170); plt.close(fig); print("->", a.out + ".png")
