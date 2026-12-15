"""Members of the 6 h ensemble from four atmospheric forecast products: where in space the products differ.

For the forecasts issued from --before hours before the landfall to --after hours after it, per station and product: the mean
difference of the 6 h water-level forecast from the mean of the four products, next to the same difference of what was fed (rain
total of the six target hours, mean wind speed of the six target hours). Also the 6 h RMSE of every product against the
observations in that window.
  <out>_<storm>_maps.png      stations as dots, one column per product: forecast, rain fed, wind fed (difference from the mean of the products)
  <out>_by_band.csv           by band of longitude relative to the landfall (west to east) and product
  <out>_by_type.csv           by type of station and product
  <out>_links.csv             per storm and type: correlation over the stations between the difference of the forecast and the
                              difference of the rain fed, and of the wind fed (all products together)
Input : --dir DIR of ensemble_products.py (forecasts.npz, stations.csv), --products-dir DIR of forecast_products.py (<product>_<storm>.npz)
Usage : python ensemble_products_space.py --dir data/ensemble_v1/members_four_products_v1 --products-dir data/ensemble_v1/forecast_products_v1 --out deliverables/39_ensemble/four_products_space
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["font.family"] = "Times New Roman"; plt.rcParams["mathtext.fontset"] = "stix"
PRODUCTS = ["HRRR", "RAP", "NAM", "GFS"]
STORM = {"Beryl": ("2024-07-08 09:00", -96.0, "Hurricane Beryl", [-99.2, -93.9, 25.7, 31.3]), "Francine": ("2024-09-11 22:00", -91.3, "Hurricane Francine", [-94.2, -88.3, 28.7, 31.25])}
BANDS = [(-99, -1, "more than 1 degree west of the landfall"), (-1, 0, "0 to 1 degree west"), (0, 1, "0 to 1 degree east"), (1, 99, "more than 1 degree east")]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); ap.add_argument("--products-dir", required=True); ap.add_argument("--out", required=True); ap.add_argument("--before", type=int, default=12); ap.add_argument("--after", type=int, default=12)
    a = ap.parse_args(); D = Path(a.dir); z = np.load(D / "forecasts.npz", allow_pickle=True); st = pd.read_csv(D / "stations.csv", dtype={"station_id": str}).set_index("row"); mem = [str(x) for x in z["members"]]; pk = [mem.index(p) for p in PRODUCTS]
    org = pd.to_datetime(z["origin"]); rows_b, rows_t, rows_l = [], [], []; pc = ccrs.PlateCarree()
    for storm, (lf, lf_lon, title, ex) in STORM.items():
        lf = pd.Timestamp(lf); w = (z["storm"] == storm) & (org >= lf - pd.Timedelta(hours=a.before)) & (org <= lf + pd.Timedelta(hours=a.after)); S = z["station"][w]; O = org[w]; F = z["forecast"][pk][:, w, 5]; ob = z["observed"][w, 5]
        P = {p: np.load(Path(a.products_dir) / f"{p}_{storm}.npz") for p in PRODUCTS}; po = pd.to_datetime(P["HRRR"]["origin"]); ko = po.get_indexer(O); assert (ko >= 0).all()
        rain = np.stack([P[p]["rain_6h_mm"][ko, S] for p in PRODUCTS]); wind = np.stack([np.hypot(P[p]["u"][ko, S], P[p]["v"][ko, S]).mean(1) for p in PRODUCTS])
        dF, dR, dW = 100 * (F - F.mean(0)), rain - rain.mean(0), wind - wind.mean(0); ids = np.unique(S); g = pd.DataFrame({"row": ids}).join(st, on="row")
        for k, p in enumerate(PRODUCTS):
            for name, v in (("forecast_cm", dF[k]), ("rain_mm", dR[k]), ("wind_m_s", dW[k]), ("error_cm", 100 * (F[k] - ob)), ("rain_fed_mm", rain[k]), ("wind_fed_m_s", wind[k])):
                g[f"{name} | {p}"] = pd.Series(v).groupby(S).mean().reindex(ids).to_numpy()
            g[f"rmse_cm | {p}"] = np.sqrt(pd.Series((100 * (F[k] - ob)) ** 2).groupby(S).mean().reindex(ids).to_numpy()); g[f"rms_difference_cm | {p}"] = np.sqrt(pd.Series(dF[k] ** 2).groupby(S).mean().reindex(ids).to_numpy())
        g["band"] = [next(n for lo, hi, n in BANDS if lo <= x - lf_lon < hi) for x in g.lon]

        def table(key, order):
            out = []
            for name in order:
                q = g[g[key] == name]
                if len(q) == 0:
                    continue
                for p in PRODUCTS:
                    out.append({"storm": storm, key: name, "stations": len(q), "product": p, "mean difference of the 6 h forecast from the mean of the products (cm)": q[f"forecast_cm | {p}"].mean(), "largest station (cm)": q[f"forecast_cm | {p}"].abs().max(), "RMS difference from the mean of the products (cm), median of the stations": q[f"rms_difference_cm | {p}"].median(),
                                "6 h RMSE against observations (cm), median of the stations": q[f"rmse_cm | {p}"].median(), "mean error (cm)": q[f"error_cm | {p}"].mean(), "rain fed, 6 h total (mm)": q[f"rain_fed_mm | {p}"].mean(), "wind fed (m/s)": q[f"wind_fed_m_s | {p}"].mean()})
            return out
        rows_b += table("band", [n for _, _, n in BANDS]); rows_t += table("type", sorted(g.type.unique()))
        for t in ["all stations"] + sorted(g.type.unique()):
            q = g if t == "all stations" else g[g.type == t]
            if len(q) < 5:
                continue
            f_ = np.concatenate([q[f"forecast_cm | {p}"] for p in PRODUCTS]); r_ = np.concatenate([q[f"rain_mm | {p}"] for p in PRODUCTS]); w_ = np.concatenate([q[f"wind_m_s | {p}"] for p in PRODUCTS])
            rows_l.append({"storm": storm, "type": t, "stations": len(q), "correlation of the forecast difference with the rain difference": float(np.corrcoef(f_, r_)[0, 1]), "with the wind difference": float(np.corrcoef(f_, w_)[0, 1]), "largest difference of the forecast (cm)": float(np.abs(f_).max()), "largest difference of the rain fed (mm)": float(np.abs(r_).max()), "largest difference of the wind fed (m/s)": float(np.abs(w_).max())})
        lim = [float(np.ceil(np.nanpercentile(np.abs(np.concatenate([g[f"{n} | {p}"] for p in PRODUCTS])), 97))) for n in ("forecast_cm", "rain_mm", "wind_m_s")]
        fig = plt.figure(figsize=(18, 3 * 18 / 4 * (ex[3] - ex[2]) / (ex[1] - ex[0]) / np.cos(np.deg2rad(28.5)) + 2.2))
        for r, (n, lab, cm) in enumerate((("forecast_cm", "6 h water-level forecast (cm)", "RdBu_r"), ("rain_mm", "rain fed, total of the six target hours (mm)", "BrBG"), ("wind_m_s", "wind speed fed, mean of the six target hours (m/s)", "PuOr_r"))):
            for k, p in enumerate(PRODUCTS):
                ax = fig.add_subplot(3, 4, 4 * r + k + 1, projection=pc); ax.set_extent(ex, crs=pc)
                ax.add_feature(cf.NaturalEarthFeature("physical", "land", "10m"), facecolor="#f4f4f1", edgecolor="none", zorder=0); ax.add_feature(cf.NaturalEarthFeature("physical", "coastline", "10m"), facecolor="none", edgecolor="#7a7a74", linewidth=0.4, zorder=1); ax.add_feature(cf.STATES, linewidth=0.3, edgecolor="#a3a39c", zorder=1)
                v = g[f"{n} | {p}"].to_numpy(); o = np.argsort(np.abs(v)); sc = ax.scatter(g.lon.to_numpy()[o], g.lat.to_numpy()[o], c=v[o], s=24, cmap=cm, vmin=-lim[r], vmax=lim[r], edgecolor="#555555", linewidth=0.3, transform=pc, zorder=3)
                ax.axvline(lf_lon, color="black", lw=0.7, ls=":", zorder=2); ax.set_title(f"{p}: {lab}" if k == 0 else p, fontsize=11.5, loc="left")
            cax = fig.add_axes([0.925, 0.69 - 0.295 * r, 0.008, 0.2]); cb = fig.colorbar(sc, cax=cax, extend="both"); cb.ax.tick_params(labelsize=9)
        fig.suptitle(f"{title}: each product minus the mean of the four products, mean over the forecasts issued from {a.before} h before to {a.after} h after the landfall ({len(g)} stations)\n"
                     f"Top: 6 h water-level forecast. Middle and bottom: the rain and the wind that were fed for the six target hours. Dotted line: longitude of the landfall.", fontsize=13, y=0.975)
        fig.subplots_adjust(left=0.02, right=0.915, top=0.9, bottom=0.03, wspace=0.05, hspace=0.12); f = f"{a.out}_{storm.lower()}_maps.png"; fig.savefig(f, dpi=150); plt.close(fig); print("->", f)
    pd.set_option("display.width", 280); pd.set_option("display.max_rows", 200)
    for name, rows in (("by_band", rows_b), ("by_type", rows_t), ("links", rows_l)):
        T = pd.DataFrame(rows); T.to_csv(f"{a.out}_{name}.csv", index=False); print(name); print(T.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
