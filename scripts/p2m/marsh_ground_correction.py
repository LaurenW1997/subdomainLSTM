"""Flood map trial, marsh half: can the ground of the grid near the marsh gauges be corrected with the surveyed marsh surface?

The marsh half of the map is the fitted level minus the ground of the grid; at the gauges that ground differs from the surveyed
marsh surface gauge by gauge (marsh_ground_at_gauges.py). Ways to correct the ground of a cell from the gauges around it (its
nearest marsh gauges and their weights, as for the level), with g the ground of the grid at the cell, G and M the ground of the
grid and the surveyed marsh surface at those gauges (weighted means):
  ground of the grid                              g                       (as in use)
  shifted by the difference at the gauges         g - (G - M)             (the detail of the grid on the level of the survey)
  half of the detail of the grid                  M + 0.5 (g - G)
  surface between the surveyed gauges             M                       (the grid not used)
  surveyed surface where the grid is marsh-like   M where |g - M| <= --marsh-like m, g elsewhere (ridges, banks and other ground
                                                  that is clearly not marsh keep the ground of the grid)
  the same without a step at the limit            g + k (M - g), k = 1 where |g - M| <= LO, falling to 0 at HI: between LO and HI
                                                  the ground passes from the surface to the grid, so two cells that are alike in
                                                  the grid stay alike. Optionally k also falls to 0 from D0 to D1 km from the
                                                  nearest gauge, so the ground is the grid's at the outer edge of the marsh half.
For these and the ground of the grid, on all cells as the product would make them (a gauge corrects its own cells too): the
steps of the ground between neighbouring cells, and how much the ground changes at the outer edge of the marsh half (steps.csv).
The test never lets a gauge correct itself: the cells around a gauge are corrected from the other gauges only, and scored at
that gauge. So the scores say what the correction does between the gauges, which is where the map is used. For comparison the
depth on the gauge's own surveyed surface (what a perfect ground would give). Gauges whose grid ground is more than --wall m
off the survey (a levee crest in the grid) are not used as a source.
Scored: the ten storms (nine left out of the fit in turn and Francine, observed inputs; levels of marsh_left_out_storms.py
--save-levels), the most likely depth and the depth that could be reached (marsh_upper_estimate.py, margin from the other
storms); and the replayed forecast times of the product (forecast inputs), 6 h ahead.
Input : --levels NPZ, --cells cells.npz (with the ground of the grid), --grid a floodmap.nc of the product, --replays DIR [DIR ...], --dataset DIR,
        --in-use cells.npz of marsh_ground_cells.py (optional: the largest difference between its ground and each ground made here
        for all cells, which shows which of them it is)
Output: --out DIR: storms.csv, replays.csv, steps.csv, summary.txt
Usage : python marsh_ground_correction.py --levels FILE --cells FILE --grid FILE --replays DIR [DIR ...] --dataset DIR --out DIR
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from marsh_upper_estimate import margin_table  # noqa: E402

WAYS = {"ground of the grid (as in use)": None, "shifted by the difference at the gauges around": 1.0, "half of the detail of the grid": 0.5, "surface between the surveyed gauges around": 0.0, "surveyed surface where the grid is within reach of it, the grid elsewhere": "cap",
        "surveyed surface within 0.4 m of it, passing to the grid by 0.6 m": ("pass", 0.4, 0.6, None), "surveyed surface within 0.3 m of it, passing to the grid by 0.7 m": ("pass", 0.3, 0.7, None),
        "surveyed surface within 0.2 m of it, passing to the grid by 0.8 m": ("pass", 0.2, 0.8, None), "surveyed surface within 0.3 m of it, passing to the grid by 0.7 m and from 8 to 10 km from the nearest gauge": ("pass", 0.3, 0.7, (8.0, 10.0)),
        "the gauge's own surveyed surface (perfect ground)": "own"}


def passing(g, M, has, lo, hi, far=None, d=None):
    """Ground that is the surface M where the grid g is within lo of it and the grid from hi on; optionally the grid from far[1] km from the nearest gauge on."""
    k = np.clip((hi - np.abs(g - M)) / (hi - lo), 0, 1)
    if far is not None:
        k = k * np.clip((far[1] - d) / (far[1] - far[0]), 0, 1)
    return np.where(has, g + k * (M - g), g)


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("levels", "cells", "grid", "dataset", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--replays", nargs="+", required=True); ap.add_argument("--in-use", default=None)
    ap.add_argument("--radius", type=int, default=3); ap.add_argument("--wall", type=float, default=1.0); ap.add_argument("--wet", type=float, default=0.05); ap.add_argument("--core", type=float, default=1.2); ap.add_argument("--min-hours", type=float, default=0.6)
    ap.add_argument("--quantile", type=float, default=0.9); ap.add_argument("--marsh-like", type=float, default=0.5, help="a cell counts as marsh if the ground of the grid is within this of the surface between the surveyed gauges (m)"); a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "summary.txt").exists(), f"{out} has results already"; t00 = time.time()
    z = np.load(a.levels); storms = [str(s) for s in z["storms"]]; site = [str(s) for s in z["site"]]; ok = z["fitted"]; surf = z["marsh_surface"].astype(np.float64); norm = z["normal_level"]; lat, lon = z["lat"], z["lon"]
    left = [j for j, k in enumerate(storms) if "Francine" not in k]; FRJ = [j for j, k in enumerate(storms) if "Francine" in k][0]
    cz = np.load(a.cells); pos = {s_: k for k, s_ in enumerate(site)}; col = np.array([pos[s_] for s_ in cz["site"]]); cj, ci, nb, wt, gr = cz["jj"], cz["ii"], col[cz["neighbour"]], cz["weight"].astype(np.float64), cz["ground"].astype(np.float64)
    nc = netCDF4.Dataset(a.grid); glat, glon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); nc.close(); NY, NX = len(glat), len(glon); idx = np.full((NY, NX), -1, np.int64); idx[cj, ci] = np.arange(len(cj))
    R = a.radius; oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); kk = np.hypot(oj, oi) <= R + 0.5; oj, oi = oj[kk], oi[kk]
    cells = [(lambda c: c[c >= 0])(idx[np.clip(int(np.abs(glat - y_).argmin()) + oj, 0, NY - 1), np.clip(int(np.abs(glon - x_).argmin()) + oi, 0, NX - 1)]) for y_, x_ in zip(lat, lon)]
    G = np.array([np.median(gr[c]) if len(c) else np.nan for c in cells]); src = ok & np.isfinite(G) & np.isfinite(surf) & (np.abs(G - surf) <= a.wall)                    # gauges that may correct others
    lines = [f"{int(np.isfinite(G).sum())} gauges with map cells; {int(src.sum())} of them a source of the correction (grid ground within {a.wall} m of the survey)"]

    dkm = lambda c: np.hypot((glat[cj[c]][:, None] - lat[nb[c]]) * 111.19, (glon[ci[c]][:, None] - lon[nb[c]]) * 111.19 * np.cos(np.radians(glat[cj[c]]))[:, None])      # [cells, neighbours] km from the cell to its nearest gauges
    ground = {}                                                           # per way and gauge: the ground of its cells, corrected from the other gauges
    for way, beta in WAYS.items():
        for s, c in enumerate(cells):
            if not len(c):
                continue
            if beta is None:
                ground[(way, s)] = gr[c]; continue
            if beta == "own":
                ground[(way, s)] = np.full(len(c), surf[s]); continue
            oth = src[nb[c]] & (nb[c] != s); w = wt[c] * oth; tot = w.sum(1); has = tot > 0; w = w / np.where(has, tot, 1)[:, None]
            Gn = (w * np.nan_to_num(G[nb[c]])).sum(1); Mn = (w * np.nan_to_num(surf[nb[c]])).sum(1)
            if isinstance(beta, tuple):
                ground[(way, s)] = passing(gr[c], Mn, has, beta[1], beta[2], beta[3], np.where(oth, dkm(c), np.inf).min(1)); continue
            ground[(way, s)] =np.where(has & (np.abs(gr[c] - Mn) <= a.marsh_like), Mn, gr[c]) if beta == "cap" else np.where(has, Mn + beta * (gr[c] - Gn), gr[c])

    w = wt * src[nb]; tot = w.sum(1); has = tot > 0; Mc = (w * np.nan_to_num(surf[nb])).sum(1) / np.where(has, tot, 1); dg = (gr - Mc)[has]          # every cell of the marsh half: the grid against the surface between the surveyed gauges
    lines += [f"all {len(gr):,} cells of the marsh half ({len(gr) * 0.01:,.0f} km2): ground of the grid minus the surface between the surveyed gauges around (m), 5/25/50/75/95th percentile {np.round(np.percentile(dg, [5, 25, 50, 75, 95]), 2)}; "
              f"within 0.25 m {100 * (np.abs(dg) <= 0.25).mean():.0f}%, within 0.5 m {100 * (np.abs(dg) <= 0.5).mean():.0f}%, more than 0.5 m higher {100 * (dg > 0.5).mean():.0f}%, more than 1 m higher {100 * (dg > 1).mean():.0f}%, more than 0.5 m lower {100 * (dg < -0.5).mean():.0f}%"]

    # all cells, as the product would make the ground (every gauge with a surveyed surface, its own cells too): steps between neighbouring cells
    w = wt * np.isfinite(surf)[nb]; tot = w.sum(1); hasp = tot > 0; Mp = (w * np.nan_to_num(surf[nb])).sum(1) / np.where(hasp, tot, 1); every = np.arange(len(gr)); dnear = np.concatenate([dkm(every[k:k + 200000]).min(1) for k in range(0, len(gr), 200000)])
    pa, pb = [], []; edge = np.zeros(len(gr), bool)
    for dj_, di_ in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        n_ = idx[np.clip(cj + dj_, 0, NY - 1), np.clip(ci + di_, 0, NX - 1)]; edge |= n_ < 0
        if dj_ + di_ > 0:
            pa.append(every[(n_ >= 0) & (n_ != every)]); pb.append(n_[(n_ >= 0) & (n_ != every)])
    pa, pb = np.concatenate(pa), np.concatenate(pb); s0 = np.abs(gr[pa] - gr[pb]); sm = []
    lines += [f"all cells: farthest from its nearest gauge {dnear.max():.2f} km (radius of the marsh half {float(cz['radius_km']):.0f} km); {len(pa):,} pairs of neighbouring cells; {int(edge.sum()):,} cells on the outer edge"]
    for way, beta in WAYS.items():
        if beta is None:
            g_ = gr
        elif isinstance(beta, tuple):
            g_ = passing(gr, Mp, hasp, beta[1], beta[2], beta[3], dnear)
        elif beta == "cap":
            g_ = np.where(hasp & (np.abs(gr - Mp) <= a.marsh_like), Mp, gr)
        else:
            continue
        if a.in_use:
            lines += [f"check: the ground of {a.in_use} against the one made here for '{way}': largest difference {np.abs(g_ - np.load(a.in_use)['ground']).max():.5f} m"]
        s1 = np.abs(g_[pa] - g_[pb]); ch = g_ - gr
        sm.append({"ground": way, "changed_km2": float((np.abs(ch) > 0.005).sum() * 0.01), "mean_change_m": float(ch.mean()), "lowered_by_more_than_0.3m_km2": float((ch < -0.3).sum() * 0.01), "step_median_m": float(np.median(s1)), "step_99th_percentile_m": float(np.quantile(s1, 0.99)),
                   "edges_with_step_above_0.3m_km": float((s1 > 0.3).sum() * 0.1), "edges_with_step_0.2m_larger_than_in_grid_km": float((s1 > s0 + 0.2).sum() * 0.1), "largest_growth_of_a_step_m": float((s1 - s0).max()),
                   "outer_edge_change_median_abs_m": float(np.median(np.abs(ch[edge]))), "outer_edge_change_95th_abs_m": float(np.quantile(np.abs(ch[edge]), 0.95))})
    st = pd.DataFrame(sm); st.to_csv(out / "steps.csv", index=False); pd.set_option("display.width", 280); pd.set_option("display.max_colwidth", 110); lines += ["", "steps of the ground between neighbouring cells, all cells of the marsh half", st.round(3).to_string(index=False)]

    def at_gauges(L, way):
        o = np.full(L.shape, np.nan)
        for s, c in enumerate(cells):
            if len(c):
                d = np.maximum((L[:, nb[c]] * wt[c][None]).sum(2) - ground[(way, s)][None, :], 0); o[:, s] = np.median(d, 1) if np.isfinite(d).all() else np.nanmedian(np.where(np.isfinite(d).all(0)[None, :], d, np.nan), 1)
        return o

    def pairs(js):
        an, res = [], []
        for j in js:
            L = z[f"level_forecast_{j}"].astype(np.float64); o = z[f"observed_{j}"].astype(np.float64); f = np.isfinite(L) & np.isfinite(o) & ok[None, :] & np.isfinite(norm)[None, :]; an.append((L - norm[None, :])[f]); res.append((o - L)[f])
        return np.concatenate(an), np.concatenate(res)

    up = lambda L, t: L + np.interp(L - (norm[None, :] if L.ndim == 2 else norm), t.centre_m.to_numpy(), t.margin_m.to_numpy()); Mall = margin_table(*pairs(left), a.quantile)

    def score(name, o, d, u):                                             # o, d, u: [hours, gauges] observed, most likely and upper depth
        f = np.isfinite(o); wet = f & (o > a.wet); dry = f & (o <= a.wet); e = (d - o)[f]; om = np.nanmax(o, 0); pl = np.nanmax(np.where(f, d, np.nan), 0); pu = np.nanmax(np.where(f, u, np.nan), 0); hi = om > a.core
        return {**name, "marsh_gauges": o.shape[1], "hourly_rmse_m": float(np.sqrt((e ** 2).mean())), "hourly_mean_error_m": float(e.mean()), "observed_share_with_water": float(wet.sum() / f.sum()), "map_share_with_water": float((d > a.wet)[f].mean()),
                "dry_shown_wet": float((d > a.wet)[dry].mean()) if dry.any() else np.nan, "with_water_observed_under_most_likely": float((o <= d)[wet].mean()) if wet.any() else np.nan, "with_water_observed_under_upper": float((o <= u)[wet].mean()) if wet.any() else np.nan, "dry_shown_wet_upper": float((u > a.wet)[dry].mean()) if dry.any() else np.nan,
                "largest_depth_rmse_m": float(np.sqrt(((pl - om) ** 2).mean())), "largest_depth_mean_error_m": float((pl - om).mean()), "core_gauges": int(hi.sum()), "core_mean_error_m": float((pl - om)[hi].mean()) if hi.any() else np.nan,
                "core_mean_error_upper_m": float((pu - om)[hi].mean()) if hi.any() else np.nan, "core_under_most_likely": float((om <= pl)[hi].mean()) if hi.any() else np.nan, "core_under_upper": float((om <= pu)[hi].mean()) if hi.any() else np.nan,
                "core_more_than_0.5m_over_most_likely": float((om - pl > 0.5)[hi].mean()) if hi.any() else np.nan, "core_more_than_0.5m_over_upper": float((om - pu > 0.5)[hi].mean()) if hi.any() else np.nan}, f, (d - o), (pl - om), hi, (pu - om)

    rows, pool = [], {}
    for j, k in enumerate(storms):
        L = z[f"level_forecast_{j}"].astype(np.float64); U = up(L, Mall if j == FRJ else margin_table(*pairs([x for x in left if x != j]), a.quantile)); obs = np.maximum(z[f"observed_{j}"].astype(np.float64) - surf[None, :], 0); use = None
        for way in WAYS:
            with np.errstate(all="ignore"):
                d, u = at_gauges(L, way), at_gauges(U, way)
            if use is None:
                use = ok & (np.isfinite(obs).mean(0) >= a.min_hours) & np.isfinite(d).all(0)
            r, f, e, pe, hi, pue = score({"storm": k, "ground": way}, obs[:, use], d[:, use], u[:, use]); rows.append(r)
            if j != FRJ:
                p = pool.setdefault(way, {"sse": 0.0, "n": 0, "pe": [], "hi": [], "pue": []}); p["sse"] += float((e[f] ** 2).sum()); p["n"] += int(f.sum()); p["pe"].append(pe); p["hi"].append(hi); p["pue"].append(pue)
    t = pd.DataFrame(rows); t.to_csv(out / "storms.csv", index=False); pd.set_option("display.width", 400); pd.set_option("display.max_colwidth", 110); w9 = t[~t.storm.str.startswith("Francine")]
    pr = []
    for way, p in pool.items():
        pe = np.concatenate(p["pe"]); hi = np.concatenate(p["hi"]); pue = np.concatenate(p["pue"]); g = w9[w9.ground == way]; wsum = lambda c: float((g[c] * g.marsh_gauges).sum() / g.marsh_gauges.sum())
        pr.append({"ground": way, "gauge_storms": len(pe), "hourly_rmse_m": np.sqrt(p["sse"] / p["n"]), "observed_share_with_water": wsum("observed_share_with_water"), "map_share_with_water": wsum("map_share_with_water"), "dry_shown_wet": wsum("dry_shown_wet"),
                   "with_water_observed_under_most_likely": wsum("with_water_observed_under_most_likely"), "with_water_observed_under_upper": wsum("with_water_observed_under_upper"), "dry_shown_wet_upper": wsum("dry_shown_wet_upper"), "largest_depth_rmse_m": np.sqrt((pe ** 2).mean()), "largest_depth_mean_error_m": pe.mean(),
                   "core_gauge_storms": int(hi.sum()), "core_mean_error_m": pe[hi].mean(), "core_mean_error_upper_m": pue[hi].mean(), "core_under_most_likely": (pe[hi] >= 0).mean(), "core_under_upper": (pue[hi] >= 0).mean(), "core_more_than_0.5m_over_most_likely": (pe[hi] < -0.5).mean(), "core_more_than_0.5m_over_upper": (pue[hi] < -0.5).mean()})
    lines += ["", "nine storms left out of the fit in turn, together (observed inputs; coefficients used with the forecasts)", pd.DataFrame(pr).round(3).to_string(index=False), "", "Francine (after the training years)",
              t[t.storm.str.startswith("Francine")].drop(columns=["storm"]).round(3).to_string(index=False)]
    print(chr(10).join(lines), flush=True); n0 = len(lines)

    ds = Path(a.dataset); sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s_, i) in enumerate(zip(sd.source, sd.station_id)) if s_ == "CRMS"}; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); rs = np.array([row[i] for i in site]); rr = []
    for d_ in sorted((p for r_ in a.replays for p in Path(r_).iterdir() if (p / "marsh_sites.csv").exists()), key=lambda p: p.name):
        ms = pd.read_csv(d_ / "marsh_sites.csv"); ms = ms[ms.lead_h == 6]; cycle = pd.Timestamp(ms.valid_utc.iloc[0]) - pd.Timedelta(hours=6); g = ms.set_index("site").level_m; L = np.array([g.get(s_, np.nan) for s_ in site])[None, :]; U = up(L, Mall)
        obs = np.maximum(np.asarray(vals[rs, tm.get_indexer([cycle + pd.Timedelta(hours=6)])[0]], np.float64) - surf, 0)[None, :]; use = None
        for way in WAYS:
            with np.errstate(all="ignore"):
                d, u = at_gauges(L, way), at_gauges(U, way)
            if use is None:
                use = ok & np.isfinite(obs[0]) & np.isfinite(d[0])
            r = score({"forecast_time_utc": cycle, "ground": way}, obs[:, use], d[:, use], u[:, use])[0]; rr.append({k: v for k, v in r.items() if not k.startswith("largest")})
    rp = pd.DataFrame(rr); rp.to_csv(out / "replays.csv", index=False); lines += ["", "replayed forecast times of the product (forecast inputs), 6 h ahead, marsh half at the gauges"]
    for way in WAYS:
        lines += ["", way, rp[rp.ground == way].drop(columns=["ground"]).round(2).to_string(index=False)]
    (out / "summary.txt").write_text(chr(10).join(lines), encoding="utf-8"); print(chr(10).join(lines[n0:])); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
