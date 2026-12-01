"""Flood map trial, marsh half: beside the most likely depth, the depth that could be reached.

Where the surge is highest the map is low, and that is mostly scatter: the fit cannot tell which gauges get the highest water
(marsh_more_inputs_storms.py). For a warning the map should also say how high the water could be. Here:
    upper level = fitted level + margin(fitted level - normal level of the gauge)
The margin is the --quantile (default 0.9) of observed minus fitted level in the hours of the storms left out of the fit, in
classes of how far the fitted level stands above the normal level of the gauge (median of the training years); it is not
allowed to fall as the level rises, and it is interpolated between the classes. So by construction the observed level stays
under the upper level in about nine gauge-hours of ten in storms the fit has not seen.
Tests: (1) each of the nine left-out storms with the margin taken from the other eight; (2) Francine, after the training years,
with the margin of all nine; both with the observed levels of the real-time gauges as inputs (levels of marsh_left_out_storms.py
--save-levels); (3) the replayed forecast times of the product (floodmap_cycle.py --replay), whose inputs are the forecasts of
the water-level model: the marsh half of each stored map is raised by the depth the upper level adds, and scored against the
observed depth as in floodmap_replay_score.py. The part of the map from the mapping model is left as it is (no observations
there to take a margin from).
Input : --levels NPZ, --cells cells.npz, --grid a floodmap.nc of the product, --replays DIR with <forecast time>/floodmap.nc and marsh_sites.csv, --dataset DIR
Output: --out DIR: margin.csv, storms.csv, replays.csv, fields.npz (most likely and upper depth of --show replays in 400 m blocks, for figures), summary.txt
Usage : python marsh_upper_estimate.py --levels FILE --cells FILE --grid FILE --replays DIR --dataset DIR --out DIR [--ground-label TEXT]
With a cells file whose ground was corrected from the surveyed gauges (marsh_ground_cells.py) a gauge corrects its own cells, so the
scores at the gauges are flattered; the scores between the gauges are those of marsh_ground_correction.py (upper columns).
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

EDGES = [-9.0, 0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.3, 9.0]
SETS = {"observed": "coefficients used with the readings of the forecast time (lead 0)", "forecast": "coefficients used with the forecasts (leads 1 to 6)"}
KINDS = {"own": "fitted level of the gauge itself on its surveyed marsh surface", "map": "map: level of the 4 nearest marsh gauges minus the ground of the grid"}


def margin_table(an, res, q, least=200):
    """Classes of the fitted level above normal: centre, number, quantile of observed minus fitted (not falling, not below zero)."""
    rows = []
    for lo, hi in zip(EDGES[:-1], EDGES[1:]):
        k = (an >= lo) & (an < hi)
        if k.sum() >= least:
            rows.append((lo, hi, float(an[k].mean()), int(k.sum()), float(np.quantile(res[k], q)), float(np.quantile(res[k], 0.5))))
    t = pd.DataFrame(rows, columns=["from_m", "to_m", "centre_m", "gauge_hours", "quantile_m", "median_m"]); t["margin_m"] = np.maximum.accumulate(np.maximum(t.quantile_m.to_numpy(), 0)); return t


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("levels", "cells", "grid", "replays", "dataset", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--quantile", type=float, default=0.9); ap.add_argument("--radius", type=int, default=3); ap.add_argument("--wet", type=float, default=0.05); ap.add_argument("--core", type=float, default=1.2); ap.add_argument("--min-hours", type=float, default=0.6)
    ap.add_argument("--leads", type=int, nargs="+", default=[0, 1, 3, 6]); ap.add_argument("--show", nargs="*", default=["20240911T18", "20241130T12"], help="replays whose 6 h maps are saved in 400 m blocks"); ap.add_argument("--ground-label", default="the ground of the grid", help="what the ground of --cells is, for the tables"); a = ap.parse_args()
    KINDS["map"] = f"map: level of the 4 nearest marsh gauges minus {a.ground_label}"
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "summary.txt").exists(), f"{out} has results already"; t00 = time.time()
    z = np.load(a.levels); storms = [str(s) for s in z["storms"]]; site = [str(s) for s in z["site"]]; ok = z["fitted"]; surf = z["marsh_surface"]; norm = z["normal_level"]; lat, lon = z["lat"], z["lon"]
    left = [j for j, k in enumerate(storms) if "Francine" not in k]; FRJ = [j for j, k in enumerate(storms) if "Francine" in k][0]; q = a.quantile; lines = []

    def pairs(v, js):                                                     # fitted level above normal, observed minus fitted: the gauge-hours of the storms js
        an, res = [], []
        for j in js:
            L = z[f"level_{v}_{j}"].astype(np.float64); o = z[f"observed_{j}"].astype(np.float64); f = np.isfinite(L) & np.isfinite(o) & ok[None, :] & np.isfinite(norm)[None, :]; an.append((L - norm[None, :])[f]); res.append((o - L)[f])
        return np.concatenate(an), np.concatenate(res)

    def upper(L, t):
        return L + np.interp(L - norm[None, :] if L.ndim == 2 else L - norm, t.centre_m.to_numpy(), t.margin_m.to_numpy())

    M = {v: margin_table(*pairs(v, left), q) for v in SETS}; mt = pd.concat([t.assign(coefficients=SETS[v]) for v, t in M.items()]); mt.to_csv(out / "margin.csv", index=False)
    lines += [f"margin: the {q:.2f} quantile of observed minus fitted level in the hours of the nine storms left out of the fit, by the fitted level above the normal level of the gauge", mt.round(3).to_string(index=False)]

    # the grid step of the product at the cells around every gauge
    cz = np.load(a.cells); pos = {s_: k for k, s_ in enumerate(site)}; col = np.array([pos[s_] for s_ in cz["site"]]); cj, ci, nb, wt, gr = cz["jj"], cz["ii"], col[cz["neighbour"]], cz["weight"].astype(np.float64), cz["ground"].astype(np.float64)
    nc = netCDF4.Dataset(a.grid); glat, glon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); nc.close(); NY, NX = len(glat), len(glon); idx = np.full((NY, NX), -1, np.int64); idx[cj, ci] = np.arange(len(cj))
    R = a.radius; oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); kk = np.hypot(oj, oi) <= R + 0.5; oj, oi = oj[kk], oi[kk]
    near = [(np.clip(int(np.abs(glat - y_).argmin()) + oj, 0, NY - 1), np.clip(int(np.abs(glon - x_).argmin()) + oi, 0, NX - 1)) for y_, x_ in zip(lat, lon)]; cells = [idx[j, i][idx[j, i] >= 0] for j, i in near]

    def at_gauges(L):
        o = np.full(L.shape, np.nan)
        for s, c in enumerate(cells):
            if len(c):
                d = np.maximum((L[:, nb[c]] * wt[c][None]).sum(2) - gr[c][None, :], 0); o[:, s] = np.median(d, 1) if np.isfinite(d).all() else np.nanmedian(np.where(np.isfinite(d).all(0)[None, :], d, np.nan), 1)
        return o

    rows = []
    for v in SETS:
        for j, k in enumerate(storms):
            t = M[v] if j == FRJ else margin_table(*pairs(v, [x for x in left if x != j]), q); L = z[f"level_{v}_{j}"].astype(np.float64); U = upper(L, t); obs = np.maximum(z[f"observed_{j}"].astype(np.float64) - surf[None, :], 0)
            with np.errstate(all="ignore"):
                D = {"own": (np.maximum(L - surf[None, :], 0), np.maximum(U - surf[None, :], 0)), "map": (at_gauges(L), at_gauges(U))}
            use = ok & (np.isfinite(obs).mean(0) >= a.min_hours) & np.isfinite(D["map"][0]).all(0) & np.isfinite(D["own"][0]).all(0); o = obs[:, use]; f = np.isfinite(o); om = np.nanmax(o, 0); hi = om > a.core; wet = f & (o > a.wet); dry = f & (o <= a.wet)
            for kind, name in KINDS.items():
                d, u = D[kind][0][:, use], D[kind][1][:, use]; pl = np.nanmax(np.where(f, d, np.nan), 0); pu = np.nanmax(np.where(f, u, np.nan), 0)
                rows.append({"storm": k, "margin_from": "all nine left-out storms" if j == FRJ else "the other eight storms", "coefficients": SETS[v], "depth_from": name, "marsh_gauges": int(use.sum()),
                             "hours_with_water_observed_under_most_likely": float((o <= d)[wet].mean()), "hours_with_water_observed_under_upper": float((o <= u)[wet].mean()), "all_hours_observed_under_upper": float((o <= u)[f].mean()),
                             "dry_hours_shown_wet_most_likely": float((d > a.wet)[dry].mean()) if dry.any() else np.nan, "dry_hours_shown_wet_upper": float((u > a.wet)[dry].mean()) if dry.any() else np.nan,
                             "largest_depth_under_most_likely": float((om <= pl).mean()), "largest_depth_under_upper": float((om <= pu).mean()), "largest_depth_mean_raise_m": float((pu - pl).mean()),
                             "core_gauges": int(hi.sum()), "core_under_most_likely": float((om <= pl)[hi].mean()) if hi.any() else np.nan, "core_under_upper": float((om <= pu)[hi].mean()) if hi.any() else np.nan,
                             "core_mean_error_most_likely_m": float((pl - om)[hi].mean()) if hi.any() else np.nan, "core_mean_error_upper_m": float((pu - om)[hi].mean()) if hi.any() else np.nan,
                             "core_more_than_0.5m_over_upper": float((om - pu > 0.5)[hi].mean()) if hi.any() else np.nan, "core_more_than_0.5m_over_most_likely": float((om - pl > 0.5)[hi].mean()) if hi.any() else np.nan})
    st_ = pd.DataFrame(rows); st_.to_csv(out / "storms.csv", index=False); pd.set_option("display.width", 280); pd.set_option("display.max_colwidth", 50)
    for v in SETS.values():
        g = st_[(st_.coefficients == v) & st_.depth_from.str.startswith("map")].drop(columns=["coefficients", "depth_from", "margin_from"]); g = g.assign(storm=g.storm.str[:14]); lines += ["", f"storms, observed inputs | {v} | depth through the grid step", g.round(2).to_string(index=False)]
    print(chr(10).join(lines), flush=True); n0 = len(lines)

    # the replayed forecast times of the product: its stored maps, the marsh half raised by what the upper level adds
    ds = Path(a.dataset); sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s_, i) in enumerate(zip(sd.source, sd.station_id)) if s_ == "CRMS"}; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); rs = np.array([row[i] for i in site])
    rr, keep = [], {"site_lat": lat, "site_lon": lon}

    def blocks(f):
        ny, nx = NY // 4 * 4, NX // 4 * 4
        with np.errstate(all="ignore"):
            return np.nanmax(f[:ny, :nx].reshape(ny // 4, 4, nx // 4, 4), (1, 3)).astype(np.float32)

    for d in sorted(p for p in Path(a.replays).iterdir() if (p / "floodmap.nc").exists()):
        nc = netCDF4.Dataset(d / "floodmap.nc"); cycle = pd.Timestamp(nc.forecast_time_utc); ms = pd.read_csv(d / "marsh_sites.csv")
        for Ld in a.leads:
            ti = tm.get_indexer([cycle + pd.Timedelta(hours=Ld)])[0]; g = ms[ms.lead_h == Ld].set_index("site").level_m; L = np.array([g.get(s_, np.nan) for s_ in site]); U = upper(L, M["observed" if Ld == 0 else "forecast"])
            F = np.ma.filled(nc["depth"][Ld], np.nan).astype(np.float64); raise_ = np.maximum((U[nb] * wt).sum(1) - gr, 0) - np.maximum((L[nb] * wt).sum(1) - gr, 0); FU = F.copy(); FU[cj, ci] = F[cj, ci] + np.nan_to_num(raise_)
            obs = np.maximum(np.asarray(vals[rs, ti], np.float64) - surf, 0)
            with np.errstate(all="ignore"):
                pl = np.array([np.nanmedian(F[j, i]) if np.isfinite(F[j, i]).any() else np.nan for j, i in near]); pu = np.array([np.nanmedian(FU[j, i]) if np.isfinite(FU[j, i]).any() else np.nan for j, i in near])
            k = np.isfinite(obs) & np.isfinite(pl) & np.isfinite(pu) & np.isfinite(L); o, wet = obs[k], obs[k] > a.wet; hi = obs[k] > a.core; mh = np.isfinite(F[cj, ci])
            rr.append({"forecast_time_utc": cycle, "lead_h": Ld, "marsh_gauges": int(k.sum()), "observed_share_with_water": float(wet.mean()), "most_likely_share_with_water": float((pl[k] > a.wet).mean()), "upper_share_with_water": float((pu[k] > a.wet).mean()),
                       "observed_under_most_likely": float((o <= pl[k]).mean()), "observed_under_upper": float((o <= pu[k]).mean()), "with_water_observed_under_upper": float((o <= pu[k])[wet].mean()) if wet.any() else np.nan,
                       "rmse_most_likely_m": float(np.sqrt(((pl[k] - o) ** 2).mean())), "mean_error_most_likely_m": float((pl[k] - o).mean()), "mean_error_upper_m": float((pu[k] - o).mean()), "mean_raise_at_gauges_m": float((pu[k] - pl[k]).mean()),
                       "gauges_observed_above_core": int(hi.sum()), "core_under_upper": float((o <= pu[k])[hi].mean()) if hi.any() else np.nan, "core_mean_error_most_likely_m": float((pl[k] - o)[hi].mean()) if hi.any() else np.nan, "core_mean_error_upper_m": float((pu[k] - o)[hi].mean()) if hi.any() else np.nan,
                       "marsh_half_km2_above_0.3m_most_likely": float((F[cj, ci][mh] > 0.3).sum() * 0.01), "marsh_half_km2_above_0.3m_upper": float((FU[cj, ci][mh] > 0.3).sum() * 0.01),
                       "marsh_half_km2_above_1m_most_likely": float((F[cj, ci][mh] > 1.0).sum() * 0.01), "marsh_half_km2_above_1m_upper": float((FU[cj, ci][mh] > 1.0).sum() * 0.01)})
            if Ld == 6 and d.name in a.show:
                keep[f"{d.name}_most_likely"] = blocks(F); keep[f"{d.name}_upper"] = blocks(FU); keep[f"{d.name}_observed"] = np.where(k, obs, np.nan)
        nc.close()
    keep["lat"] = glat[:NY // 4 * 4].reshape(-1, 4).mean(1); keep["lon"] = glon[:NX // 4 * 4].reshape(-1, 4).mean(1); np.savez_compressed(out / "fields.npz", **keep)
    rp = pd.DataFrame(rr); rp.to_csv(out / "replays.csv", index=False); lines += ["", "replayed forecast times of the product (inputs: forecasts of the water-level model), 6 h ahead", rp[rp.lead_h == 6].drop(columns=["lead_h"]).round(2).to_string(index=False)]
    (out / "summary.txt").write_text(chr(10).join(lines), encoding="utf-8"); print(chr(10).join(lines[n0:])); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
