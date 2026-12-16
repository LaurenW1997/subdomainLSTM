"""One figure and one table that sum up the error of the water-level forecast in use (scaling + gap filling + HRRR rainfall,
trained with missing hours, mean of 5 models): by lead time and domain, by kind of gauge and kind of time, the spread over the
stations, and how much of the error is the rainfall forecast. Nothing is trained or forecast here; it reads the per-station
table of the test period 2024-2025 (runs/protocol_hrrr_total/protocol_station.csv, scripts/report/eval_protocol.py) and the
table of the rainfall test (deliverables/25_rain_split.csv).

  python scripts/report/forecast_error_summary.py --out deliverables/41_forecast_error_analysis
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--stations", default="runs/protocol_hrrr_total/protocol_station.csv"); ap.add_argument("--model", default="mean"); ap.add_argument("--min-n", type=int, default=720, help="stations with fewer 6 h forecasts are left out, as in protocol_summary.py")
ap.add_argument("--rain", default="deliverables/25_rain_split.csv"); ap.add_argument("--behaviour", default="config/station_behaviour.csv")
ap.add_argument("--out", default="deliverables/41_forecast_error_analysis")
a = ap.parse_args()
for s in (".png", "_by_domain.csv", "_by_kind_of_gauge.csv", "_largest_errors.csv"):
    assert not Path(a.out + s).exists(), a.out + s + " exists"
plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"

P = pd.read_csv(a.stations, dtype={"station_id": str}); P = P[(P.model == a.model) & (P.n_6h >= a.min_n)]
P = P.merge(pd.read_csv(a.behaviour, dtype={"station_id": str})[["source", "station_id", "name"]], on=["source", "station_id"], how="left")
DOM = ["Louisiana100m", "Galveston100m", "Texas100m"]; KIND = ["tide gauge", "lake", "estuary / tidal channel", "river / canal", "urban creek (Houston)"]
mm = lambda s: (round(float(s.dropna().mean()), 1), round(float(s.dropna().median()), 1), int(s.notna().sum()))

# tables: mean and median of the RMSE of the stations
rows = []
for d in ["all stations"] + DOM:
    q = P if d == "all stations" else P[P.domains.fillna("").str.contains(d)]
    r = dict(domain=d, stations=len(q))
    for h in range(1, 7):
        r[f"rmse_{h}h_mean_cm"], r[f"rmse_{h}h_median_cm"], _ = mm(q[f"rmse_{h}h_cm"])
    r["largest_1pct_of_changes_6h_mean_cm"], r["largest_1pct_of_changes_6h_median_cm"], _ = mm(q.rmse_event_6h_cm)
    r["hurricane_6h_mean_cm"], r["hurricane_6h_median_cm"], r["hurricane_stations"] = mm(q.rmse_storm_6h_cm); rows.append(r)
BD = pd.DataFrame(rows); BD.to_csv(a.out + "_by_domain.csv", index=False)
rows = []
for k in KIND + ["marsh"]:
    q = P[P.type == k]; r = dict(kind_of_gauge=k, stations=len(q))
    for name, c in (("all_forecasts_6h", "rmse_6h_cm"), ("largest_1pct_of_changes_6h", "rmse_event_6h_cm"), ("rises_among_them_6h", "rmse_rise_6h_cm"), ("falls_among_them_6h", "rmse_fall_6h_cm"),
                    ("hurricane_6h", "rmse_storm_6h_cm"), ("bias_in_rises_6h", "bias_rise_6h_cm"), ("lag_of_the_rise_h", "lag_h")):
        r[name + "_mean"], r[name + "_median"], _ = mm(q[c])
    r["share_of_the_observed_rise_forecast"] = round(float(q.rise_fc_cm.sum() / q.rise_obs_cm.sum()), 2); rows.append(r)
BK = pd.DataFrame(rows); BK.to_csv(a.out + "_by_kind_of_gauge.csv", index=False)
P.sort_values("rmse_6h_cm", ascending=False).head(30)[["source", "station_id", "name", "type", "domains", "rmse_6h_cm", "rmse_event_6h_cm", "rmse_storm_6h_cm", "bias_rise_6h_cm", "lag_h"]].round(1).to_csv(a.out + "_largest_errors.csv", index=False)
se = (P.rmse_6h_cm ** 2 * P.n_6h).sort_values(ascending=False); share = lambda f: se.head(int(round(len(se) * f))).sum() / se.sum()
print(BD.to_string(index=False)); print(BK.to_string(index=False))
print(f"{len(P)} stations; share of the squared error of all 6 h forecasts from the 5% / 10% / 20% of stations with the largest: {share(.05):.0%} / {share(.1):.0%} / {share(.2):.0%}")
print("stations by 6 h RMSE: under 5 cm", int((P.rmse_6h_cm < 5).sum()), ", 5-10", int(((P.rmse_6h_cm >= 5) & (P.rmse_6h_cm < 10)).sum()), ", 10-20", int(((P.rmse_6h_cm >= 10) & (P.rmse_6h_cm < 20)).sum()), ", 20 and more", int((P.rmse_6h_cm >= 20).sum()))
print(f"rises among the largest 1% of changes: forecast below observed at {(P.bias_rise_6h_cm < 0).mean():.0%} of the stations; share of the observed rise that is forecast {P.rise_fc_cm.sum() / P.rise_obs_cm.sum():.2f}")

R = pd.read_csv(a.rain).set_index(["group", "quantity"]).mean_of_members
RG = [("HRRR both parts", "HRRR forecast\nhours 1-2 and 3-6"), ("hours 1-2 observed, hours 3-6 HRRR", "observed rain\nhours 1-2"), ("hours 1-2 HRRR, hours 3-6 observed", "observed rain\nhours 3-6"), ("observed both parts", "observed rain\nall 6 h")]
RG = [(g, l) for g, l in RG if (g, "all_6h") in R.index]; assert len(RG) == 4, sorted(set(R.index.get_level_values(0)))

C = {"Louisiana100m": "#2a6f97", "Galveston100m": "#c8553d", "Texas100m": "#6a994e"}; INK = "#222222"; GREY = "#8d8d8d"
f, ax = plt.subplots(2, 2, figsize=(13.6, 9.4)); f.subplots_adjust(left=0.065, right=0.985, top=0.9, bottom=0.135, hspace=0.42, wspace=0.2)
z = ax[0, 0]; H = np.arange(1, 7)
for d in DOM:
    r = BD[BD.domain == d].iloc[0]; z.plot(H, [r[f"rmse_{h}h_mean_cm"] for h in H], "-o", color=C[d], lw=2, ms=5, label=f"{d} ({int(r.stations)} stations)"); z.plot(H, [r[f"rmse_{h}h_median_cm"] for h in H], "--", color=C[d], lw=1.3)
z.plot([], [], "-", color=GREY, lw=2, label="mean of the stations"); z.plot([], [], "--", color=GREY, lw=1.3, label="median of the stations")
z.set_xlabel("Lead time (h)"); z.set_ylabel("RMSE (cm)"); z.set_title("(a) by lead time and domain, all forecasts of 2024-2025", loc="left", fontsize=12); z.legend(frameon=False, fontsize=9.5); z.set_ylim(0, None)

z = ax[0, 1]; x = np.arange(len(KIND)); w = 0.26; S = [("all_forecasts_6h", "all forecasts", "#9fb8cc"), ("largest_1pct_of_changes_6h", "largest 1% of the 6 h changes", "#2a6f97"), ("hurricane_6h", "hurricanes (Beryl, Francine)", "#c8553d")]
for i, (c, lab, col) in enumerate(S):
    v = [BK[BK.kind_of_gauge == k][c + "_mean"].iloc[0] for k in KIND]; md = [BK[BK.kind_of_gauge == k][c + "_median"].iloc[0] for k in KIND]
    z.bar(x + (i - 1) * w, v, w * 0.92, color=col, label=lab); z.plot(x + (i - 1) * w, md, "_", color=INK, ms=11, mew=1.6, label="median of the stations" if i == 2 else None)
    for xx, vv, mv in zip(x + (i - 1) * w, v, md):
        z.text(xx, max(vv, mv) + 1.6, f"{vv:.0f}", ha="center", fontsize=8.5, color=INK)
z.set_xticks(x); z.set_xticklabels([k.replace(" / ", " /\n").replace(" (", "\n(") + f"\n{int(BK[BK.kind_of_gauge == k].stations.iloc[0])}" for k in KIND], fontsize=9.5); z.set_ylabel("RMSE 6 h ahead, mean of the stations (cm)")
z.set_title("(b) by kind of gauge and kind of time, 6 h ahead", loc="left", fontsize=12); z.legend(frameon=False, fontsize=9.5, loc="upper left")

z = ax[1, 0]; b = np.arange(0, 34, 2); z.hist(np.clip(P.rmse_6h_cm, 0, 33.9), bins=b, color="#9fb8cc", edgecolor="white")
z.axvline(P.rmse_6h_cm.mean(), color=INK, lw=1.4); z.axvline(P.rmse_6h_cm.median(), color=INK, lw=1.4, ls="--")
z.text(0.97, 0.95, f"{len(P)} stations\nmean {P.rmse_6h_cm.mean():.1f} cm (solid), median {P.rmse_6h_cm.median():.1f} cm (dashed)\n\nthe 10% of stations with the largest error\ncarry {share(.1):.0%} of the squared error of all forecasts,\nthe 5% carry {share(.05):.0%}", transform=z.transAxes, ha="right", va="top", fontsize=10)
z.set_xlabel("RMSE of a station 6 h ahead (cm)"); z.set_ylabel("Stations"); z.set_title("(c) how the error is spread over the stations", loc="left", fontsize=12)

z = ax[1, 1]; x = np.arange(4); w = 0.38
for i, (q, lab, col) in enumerate((("event_6h", "largest 1% of the 6 h changes", "#2a6f97"), ("storm_6h", "hurricanes (Beryl, Francine)", "#c8553d"))):
    v = [R[(g, q)] for g, _ in RG]; z.bar(x + (i - 0.5) * w, v, w * 0.92, color=col, label=lab)
    for xx, vv in zip(x + (i - 0.5) * w, v):
        z.text(xx, vv + 0.8, f"{vv:.1f}", ha="center", fontsize=9, color=INK)
for xx, (g, _) in zip(x, RG):
    z.text(xx, -0.2, f"all forecasts {R[(g, 'all_6h')]:.2f} cm\nlag of the rise {R[(g, 'lag_h')]:.2f} h", ha="center", va="top", fontsize=9, color=INK, transform=z.get_xaxis_transform())
z.set_xticks(x); z.set_xticklabels([l for _, l in RG], fontsize=9.5); z.set_ylabel("RMSE 6 h ahead, all forecasts together (cm)"); z.set_title("(d) the rainfall of the next 6 h: forecast against observed (upper limit)", loc="left", fontsize=12); z.legend(frameon=False, fontsize=9.5)
for z in ax.ravel():
    z.spines[["top", "right"]].set_visible(False); z.grid(axis="y", color="#e6e6e6", lw=0.7); z.set_axisbelow(True)
f.suptitle("Error of the 1 to 6 h water-level forecast (LSTM, mean of 5 models), test period 2024-2025, stations with real-time data", fontsize=13.5)
f.savefig(a.out + ".png", dpi=170); print("->", a.out + ".png")
