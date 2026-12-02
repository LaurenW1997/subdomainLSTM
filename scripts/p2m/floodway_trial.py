"""Atchafalaya floodway: a trial of a water level taken from the gauges instead of the mapping model (offline, nothing of the product).

The Louisiana grid has no inflow on the Atchafalaya, so the numerical model and the mapping model fitted on it carry no river
stage inside the floodway (mapping_model_atchafalaya_check.py). The LSTM forecasts the gauges there well. Trial, in the way of
the marsh half (level from the gauges, depth = level minus ground):
  zone      the cells joined to the cell of Chicot Pass over ground below --ground m that are not in a leveed area, north of
            --south (the two outlets, Wax Lake Outlet at Calumet and Morgan City, lie on this line): the guide levees of the
            grid close it
  anchors   the gauges with a NAVD88 datum in the zone and at the two outlets (8); their level --lead hours ahead is the
            forecast of the LSTM at the gauge (where no forecast is stored for the replayed years: the level observed at the
            valid hour, said in the output)
  between   a cell takes the --k nearest anchors with a value, weight 1 / distance^2 (0.5 km at least); the default is all 8,
            which gives a surface without steps (with 3 or 5 the checks come out the same within 0.05 m)
  depth     level minus the ground of the grid (-h); where the bed lies below the level the level itself is the product
Checks  (a) every anchor inside the zone left out in turn, records since 2016 (the step in space alone), by stage at Baton Rouge
        (b) the three gauges of the zone without a known datum: rise and fall only
        (c) Chicot Pass and Bayou Darby left out, hourly forecasts of 2024 and 2025, leads 1, 3 and 6 h; at Chicot Pass against
            the level of the present map for the same hours
        (d) three replayed times: the depth of the present map against the trial inside the zone
Input : --box, --gauges, --present NPZ of floodway_trial_fetch.py
Output: --out DIR: floodway_trial_left_out_gauges.csv, floodway_trial_map.png, floodway_trial_chicot_pass.png (station_fig of
        versions_figs.py), text on standard output
Usage : python floodway_trial.py --box FILE --gauges FILE --present FILE --out deliverables/35_floodmap
"""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import ndimage as ndi  # noqa: E402

warnings.simplefilter("ignore")
ANCHORS = ["Lake Pelba", "Butte La Rose", "Bayou Darby", "Arm of Grand Lake", "Buffalo Cove", "Chicot Pass", "Wax Lake Outlet", "Morgan City"]; OUTLETS = ["Wax Lake Outlet", "Morgan City"]
UNKNOWN = ["Murphy Lake", "Middle Fork Bayou Long", "Little Bayou Long"]; BANDS = [(0, 3), (3, 6), (6, 9), (9, 14)]; KY = 111.2; KX = 111.2 * np.cos(np.deg2rad(30.0))
rmse = lambda e: float(np.sqrt(np.nanmean(np.square(e)))) if np.isfinite(e).any() else np.nan  # noqa: E731


def weights(d: np.ndarray, ok: np.ndarray, k: int) -> np.ndarray:
    """Weights [T, anchors]: the k nearest anchors with a value at that hour, 1 / distance^2."""
    w = 1.0 / np.maximum(d, 0.5) ** 2; W = np.zeros(ok.shape); cnt = np.zeros(len(ok), int)
    for j in np.argsort(d):
        take = ok[:, j] & (cnt < k); W[take, j] = w[j]; cnt += take
    return W


def blend(X: np.ndarray, d: np.ndarray, k: int) -> np.ndarray:
    ok = np.isfinite(X); W = weights(d, ok, k); s = W.sum(1); return np.where(s > 0, (np.where(ok, X, 0.0) * W).sum(1) / np.where(s > 0, s, 1.0), np.nan)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--box", required=True); ap.add_argument("--gauges", required=True); ap.add_argument("--present", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--ground", type=float, default=6.0); ap.add_argument("--south", type=float, default=29.70); ap.add_argument("--k", type=int, default=8); ap.add_argument("--lead", type=int, default=6); a = ap.parse_args()
    out = Path(a.out); b = np.load(a.box); z = np.load(a.gauges, allow_pickle=True); pz = np.load(a.present); lat, lon = b["lat"], b["lon"]; ground = -b["h"].astype(float); lev = b["leveed"] > 0
    nm = [str(x) for x in z["names"]]; t = pd.DatetimeIndex(z["time"]); V = pd.DataFrame(z["observed"].astype(float), index=t, columns=nm); gla = dict(zip(nm, z["lat"])); glo = dict(zip(nm, z["lon"])); br = V["Baton Rouge"]
    jc = lambda v: int(np.argmin(np.abs(lat - v))); ic = lambda v: int(np.argmin(np.abs(lon - v))); dist = lambda p, q: float(np.hypot((gla[p] - gla[q]) * KY, (glo[p] - glo[q]) * KX))  # noqa: E731

    # the zone
    lab, _ = ndi.label((ground < a.ground) & ~lev & (lat[:, None] > a.south)); fw = lab == lab[jc(gla["Chicot Pass"]), ic(glo["Chicot Pass"])]; src = b["source_20250607T05"]
    print(f"zone: {fw.sum() / 100:.0f} km2 inside the box (north edge of the box {lat[-1]:.2f} N), {(fw & (b['model'] > 0)).sum() / 100:.0f} km2 with a mapping model; in the present map: marsh half {(fw & (src == 1)).sum() / 100:.0f} km2, mapping model {(fw & (src == 2)).sum() / 100:.0f} km2, "
          f"no depth (water, or no model) {(fw & (src == 0)).sum() / 100:.0f} km2; ground of the zone: median {np.median(ground[fw]):.2f} m, 10th to 90th percentile {np.percentile(ground[fw], 10):.2f} to {np.percentile(ground[fw], 90):.2f} m")
    print("gauges inside the zone:", [n for n in nm if fw[jc(gla[n]), ic(glo[n])]])

    # (a) every anchor left out, records since 2016
    rows = []
    for g in [x for x in ANCHORS if x not in OUTLETS]:
        oth = [x for x in ANCHORS if x != g]; p = blend(V[oth].to_numpy(), np.array([dist(g, x) for x in oth]), a.k); e = p - V[g].to_numpy(); near = [oth[j] for j in np.argsort([dist(g, x) for x in oth])[:a.k]]
        r = {"gauge": g, "datum": "NAVD88", "what_is_compared": "level, the gauge left out", "nearest_anchors": ", ".join(near), "hours": int(np.isfinite(e).sum()), "rmse_m": round(rmse(e), 2), "mean_error_m": round(float(np.nanmean(e)), 2)}
        for lo_, hi_ in BANDS:
            f = (br >= lo_) & (br < hi_); r[f"rmse_baton_rouge_{lo_}_{hi_}_m"] = round(rmse(e[f]), 2); r[f"mean_baton_rouge_{lo_}_{hi_}_m"] = round(float(np.nanmean(e[f])), 2)
        rows.append(r)
    # (b) the gauges without a known datum: rise and fall only (both series minus their mean over the common hours)
    for g in UNKNOWN:
        p = blend(V[ANCHORS].to_numpy(), np.array([dist(g, x) for x in ANCHORS]), a.k); y = V[g].to_numpy(); f = np.isfinite(p) & np.isfinite(y); e = np.full(len(y), np.nan); e[f] = (p[f] - p[f].mean()) - (y[f] - y[f].mean())
        r = {"gauge": g, "datum": "not known", "what_is_compared": "rise and fall only (both minus their mean)", "nearest_anchors": ", ".join(ANCHORS[j] for j in np.argsort([dist(g, x) for x in ANCHORS])[:a.k]), "hours": int(f.sum()), "rmse_m": round(rmse(e), 2),
             "mean_error_m": "", "trial_rises_per_m_observed": round(float(np.polyfit(y[f], p[f], 1)[0]), 2)}
        for lo_, hi_ in BANDS:
            r[f"rmse_baton_rouge_{lo_}_{hi_}_m"] = round(rmse(e[(br >= lo_) & (br < hi_)]), 2)
        rows.append(r)
    T = pd.DataFrame(rows); T.to_csv(out / "floodway_trial_left_out_gauges.csv", index=False, lineterminator="\n"); pd.set_option("display.width", 250)
    print("\n(a), (b) records since 2016, the step in space alone:"); print(T[["gauge", "datum", "nearest_anchors", "hours", "rmse_m", "mean_error_m"] + [f"rmse_baton_rouge_{lo_}_{hi_}_m" for lo_, hi_ in BANDS]].to_string(index=False))

    # (c) hourly forecasts of 2024 and 2025
    fn = [str(x) for x in z["fc_names"]]; t0 = pd.DatetimeIndex(z["t0"]); F = z["forecast"].astype(float); O = z["fc_observed_at_valid"].astype(float); pt0 = pd.DatetimeIndex(pz["t0"]); assert (pt0 == t0).all(); present = pz["level"].astype(float)
    def anchors_at(names, L):                                             # level of the anchors L hours after every issue time: the stored forecast, else the observed at the valid hour
        valid = t0 + pd.Timedelta(hours=L); return np.stack([F[:, L - 1, fn.index(x)] if x in fn else V[x].reindex(valid).to_numpy() for x in names], 1)
    fc_rows = []
    for g in ("Chicot Pass", "Bayou Darby"):
        oth = [x for x in ANCHORS if x != g]; d = np.array([dist(g, x) for x in oth]); print(f"\n(c) {g} left out, 2024 and 2025: forecasts stored at {[x for x in oth if x in fn]}, observed at the valid hour at {[x for x in oth if x not in fn]}")
        for L in (1, 3, 6):
            p = blend(anchors_at(oth, L), d, a.k); o = O[:, L - 1, fn.index(g)]; e = p - o; own = F[:, L - 1, fn.index(g)] - o; valid = t0 + pd.Timedelta(hours=L); bb = br.reindex(valid).to_numpy(); line = f"  {L} h ahead: trial RMSE {rmse(e):.2f} m (mean {np.nanmean(e):+.2f}, {int(np.isfinite(e).sum())} h); the forecast of the LSTM at the gauge itself {rmse(own):.3f} m"
            if g == "Chicot Pass":
                ep = present[:, L - 1] - o; both = np.isfinite(e) & np.isfinite(ep); line += f"; present map {rmse(ep):.2f} m (mean {np.nanmean(ep):+.2f}); same hours ({int(both.sum())}): trial {rmse(e[both]):.2f}, present map {rmse(ep[both]):.2f}"
                fc_rows.append(pd.DataFrame({"origin": t0, "valid": valid, "lead": L, "trial": p, "present": present[:, L - 1], "obs": o}))
            print(line)
            if L == a.lead:
                print("     by stage at Baton Rouge: " + "; ".join(f"{lo_}-{hi_} m: trial {rmse(e[(bb >= lo_) & (bb < hi_)]):.2f}" + (f", present map {rmse((present[:, L - 1] - o)[(bb >= lo_) & (bb < hi_)]):.2f}" if g == "Chicot Pass" else "") for lo_, hi_ in BANDS))

    # (d) three replayed times: the present map against the trial inside the zone
    LA, LO = np.meshgrid(lat, lon, indexing="ij"); cj, ci = np.where(fw); D = np.stack([np.hypot((LA[cj, ci] - gla[x]) * KY, (LO[cj, ci] - glo[x]) * KX) for x in ANCHORS], 1); maps = {}
    print(f"\n(d) inside the zone, {a.lead} h ahead (depth above 0.3 m counted; the present map has no depth where it shows water or has no model):")
    for tt, label in (("20250607T05", "river high (Baton Rouge at 10.0 m), 7 June 2025"), ("20240828T05", "river low (Baton Rouge at 2.2 m), 28 August 2024"), ("20240911T18", "Hurricane Francine, 11 September 2024")):
        k0 = t0.get_indexer([pd.Timestamp(tt)])[0]; x = np.array([F[k0, a.lead - 1, fn.index(n)] if n in fn else V[n].get(pd.Timestamp(tt) + pd.Timedelta(hours=a.lead), np.nan) for n in ANCHORS]); ok = np.isfinite(x)
        w = 1.0 / np.maximum(D[:, ok], 0.5) ** 2; part = np.argpartition(-w, min(a.k, w.shape[1]) - 1, axis=1)[:, :a.k]; ww = np.take_along_axis(w, part, 1); lv_ = (ww * x[ok][part]).sum(1) / ww.sum(1)
        level = np.full(fw.shape, np.nan); level[cj, ci] = lv_; depth = np.where(fw, np.maximum(level - ground, 0.0), np.nan); now = np.where(fw, b[f"depth_{tt}"], np.nan); maps[tt] = (label, level, depth, now, dict(zip(ANCHORS, x)))
        land_ = fw & (ground > 0); print(f"  {label}: anchors " + ", ".join(f"{n} {v:.2f}" for n, v in zip(ANCHORS, x)) + f" m; land of the zone (ground above 0 m, {land_.sum() / 100:.0f} km2) deeper than 0.3 m: present map {(land_ & (now > 0.3)).sum() / 100:.0f} km2, trial {(land_ & (depth > 0.3)).sum() / 100:.0f} km2; "
              f"deeper than 1 m: present {(land_ & (now > 1)).sum() / 100:.0f}, trial {(land_ & (depth > 1)).sum() / 100:.0f} km2; median depth of the land: present {np.nanmedian(np.where(land_, np.nan_to_num(now), np.nan)):.2f}, trial {np.nanmedian(depth[land_]):.2f} m")

    # figure of the maps
    plt.rcParams.update({"font.family": "Times New Roman", "font.size": 9}); ext = [lon[0], lon[-1], lat[0], lat[-1]]; fig, ax = plt.subplots(2, 3, figsize=(12.0, 9.4), layout="constrained"); asp = 1 / np.cos(np.deg2rad(30.0)); short = {"Middle Fork Bayou Long": "M. Fork Bayou Long", "Little Bayou Long": "L. Bayou Long"}
    def panel(x, field, title, cmap, vmin, vmax, label):
        x.imshow(np.where(lev, 1.0, np.nan), origin="lower", extent=ext, cmap="Greys", vmin=0, vmax=3, aspect=asp, interpolation="nearest"); im = x.imshow(field, origin="lower", extent=ext, cmap=cmap, vmin=vmin, vmax=vmax, aspect=asp, interpolation="nearest")
        x.contour(lon, lat, fw.astype(float), [0.5], colors="k", linewidths=0.6)
        for n in ANCHORS + UNKNOWN:
            x.plot(glo[n], gla[n], "^" if n in ANCHORS else "o", ms=4.5, mfc="w" if n in UNKNOWN else "k", mec="k", mew=0.6, zorder=5)
        x.set_xlim(-91.82, -91.12); x.set_ylim(29.62, 30.40); x.set_title(title, loc="left", fontsize=9); x.tick_params(labelsize=7.5); fig.colorbar(im, ax=x, shrink=0.55, pad=0.02).set_label(label, fontsize=8)
    land_ = fw & (ground > 0); hi_, lo_ = maps["20250607T05"], maps["20240828T05"]
    panel(ax[0, 0], np.where(fw, ground, np.nan), "(a) The zone and its gauges", "terrain", -3, 6, "ground of the grid (m NAVD88)")
    for n in ANCHORS + UNKNOWN:
        east = n in UNKNOWN; below = n in OUTLETS; ax[0, 0].text(glo[n] + (0 if below else -0.012 if east else 0.012), gla[n] - (0.028 if below else 0), short.get(n, n), fontsize=6.8, va="center", ha="center" if below else "right" if east else "left", bbox=dict(fc="w", ec="none", alpha=0.75, pad=0.4), zorder=6)
    panel(ax[0, 1], np.where(land_, np.nan_to_num(hi_[3]), np.nan), "(b) River high, 7 June 2025: map now", "Blues", 0, 3, "depth on land (m)"); panel(ax[0, 2], np.where(land_, hi_[2], np.nan), "(c) River high, 7 June 2025: trial", "Blues", 0, 3, "depth on land (m)")
    panel(ax[1, 0], hi_[1], "(d) River high, 7 June 2025: level of the trial", "viridis", 0, 5, "water level (m NAVD88)")
    panel(ax[1, 1], np.where(land_, np.nan_to_num(lo_[3]), np.nan), "(e) River low, 28 August 2024: map now", "Blues", 0, 3, "depth on land (m)"); panel(ax[1, 2], np.where(land_, lo_[2], np.nan), "(f) River low, 28 August 2024: trial", "Blues", 0, 3, "depth on land (m)")
    fig.suptitle("Atchafalaya floodway, 6 h ahead. Black line: the zone; grey: leveed areas (no map); triangles: gauges with a NAVD88 datum (anchors); circles: gauges without a known datum", x=0.012, ha="left", fontsize=9.5)
    fig.savefig(out / "floodway_trial_map.png", dpi=170, bbox_inches="tight"); plt.close(fig)

    # station figure in the style of the forecast figures: Chicot Pass, the present map against the trial with the gauge left out
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "report")); import versions_figs as vf
    fc = pd.concat(fc_rows); wins = {"High river (Baton Rouge at 10 m)": ("2025-06-05", "2025-06-09"), "hurricane Francine": ("2024-09-10", "2024-09-14")}; dd = out / "floodway_trial_data"; dd.mkdir(exist_ok=True); ob = []; ff = []
    for w, (s, e_) in wins.items():
        o = V["Chicot Pass"][s:e_].iloc[:-1].dropna(); ob.append(pd.DataFrame({"time": o.index, "obs": o.values, "window": w})); g = fc[(fc.valid >= s) & (fc.valid < e_)].copy(); g["window"] = w; ff.append(g)
    pd.concat(ob).to_csv(dd / "073815450_obs.csv", index=False); pd.concat(ff)[["origin", "valid", "lead", "window", "present", "trial"]].to_csv(dd / "073815450_fc.csv", index=False)
    e6 = fc[fc.lead == 6]; both = e6.present.notna() & e6.trial.notna() & e6.obs.notna(); whole = {"present": 100 * rmse((e6.present - e6.obs)[both]), "trial": 100 * rmse((e6.trial - e6.obs)[both])}
    vers = [("present", "", "Map of the product now (mapping model, tied to the gauges)", ""), ("trial", "", "Trial: from the forecasts at the gauges around, Chicot Pass left out", "")]
    vf.station_fig("073815450", "Chicot Pass near Myette Point (USGS 073815450), Atchafalaya floodway: water level, m NAVD88", whole=whole, vers=vers, figsize=(10.5, 5.6), out=out / "floodway_trial_chicot_pass.png", data_dir=dd)
    print("\nfigures written; whole two years, 6 h, same hours (cm):", {k: round(v, 1) for k, v in whole.items()})


if __name__ == "__main__":
    main()
