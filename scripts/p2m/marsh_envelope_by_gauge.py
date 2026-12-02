"""Flood map trial, marsh half: an envelope for every gauge - how deep the water can get there in this kind of storm.

The depth that could be reached of marsh_upper_estimate.py adds one margin for all gauges: the 0.9 quantile of observed minus
fitted level, by how far the fitted level stands above the normal level of the gauge. The envelope asked for here is of another
kind: every point has its own, and it is the most the water has done, not a quantile. Without runs of the numerical model the
kind of storm can only be told from the water-level forecast, so it is the same class of the fitted level above normal, and
    envelope level of a gauge = fitted level + the largest observed minus fitted level this gauge has had in the hours of the
                                other storms in which its fitted level was in this class or a lower one
(not below zero; a class the gauge has not been in takes the value of the class below, the lowest classes that of the first
class it has been in; a gauge without any hour takes the margin of all gauges). Three upper levels are scored side by side:
    margin of all gauges      one table, 0.9 quantile (marsh_upper_estimate.py, as tested before)
    envelope of the gauge     its own table, largest excess
    the higher of the two
Tests as in marsh_ground_correction.py: the nine storms left out of the fit in turn (tables from the other eight) and Francine
(tables from all nine), observed inputs; the replayed forecast times of the product 6 h ahead (forecast inputs, tables from all
nine). Depth at a gauge on three grounds: the ground of the grid, the ground corrected from the other surveyed gauges (surface
within --lo m, passing to the grid by --hi m; the gauge never corrects its own cells) and the gauge's own surveyed surface.
For the replays also the area of the marsh half above 0.3 and 1 m on the ground in use (--cells-in-use, stored maps).
Input : --levels NPZ (marsh_left_out_storms.py --save-levels), --cells cells.npz with the ground of the grid, --cells-in-use cells.npz of the product,
        --grid a floodmap.nc of the product, --replays DIR with <forecast time>/floodmap.nc and marsh_sites.csv, --dataset DIR
Output: --out DIR: tables.csv (the envelope by class), storms.csv, gauge_storms.csv, replays.csv, fields.npz (--show replays in 400 m blocks), summary.txt
Usage : python marsh_envelope_by_gauge.py --levels FILE --cells FILE --cells-in-use FILE --grid FILE --replays DIR --dataset DIR --out DIR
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
from marsh_upper_estimate import EDGES, margin_table  # noqa: E402

EDG = np.array(EDGES[1:-1]); NC = len(EDGES) - 1
GRID = "ground of the grid"; BETWEEN = "ground corrected from the other surveyed gauges"; OWN = "the gauge's own surveyed surface (perfect ground)"
MARGIN = "margin of all gauges (0.9 quantile)"; ENV = "envelope of the gauge (largest excess in its own record)"; BOTH = "the higher of the two"


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("levels", "cells", "cells-in-use", "grid", "replays", "dataset", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--radius", type=int, default=3); ap.add_argument("--wall", type=float, default=1.0); ap.add_argument("--wet", type=float, default=0.05); ap.add_argument("--core", type=float, default=1.2); ap.add_argument("--min-hours", type=float, default=0.6)
    ap.add_argument("--quantile", type=float, default=0.9); ap.add_argument("--lo", type=float, default=0.3); ap.add_argument("--hi", type=float, default=0.7); ap.add_argument("--show", nargs="*", default=["20240911T18", "20240620T12", "20240828T05"])
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "summary.txt").exists(), f"{out} has results already"; t00 = time.time()
    z = np.load(a.levels); storms = [str(s) for s in z["storms"]]; site = [str(s) for s in z["site"]]; ok = z["fitted"]; surf = z["marsh_surface"].astype(np.float64); norm = z["normal_level"].astype(np.float64); lat, lon = z["lat"], z["lon"]; NG = len(site); ag = np.arange(NG)
    left = [j for j, k in enumerate(storms) if "Francine" not in k]; FRJ = [j for j, k in enumerate(storms) if "Francine" in k][0]
    pos = {s_: k for k, s_ in enumerate(site)}

    def read_cells(p):
        cz = np.load(p); return cz["jj"], cz["ii"], np.array([pos[s_] for s_ in cz["site"]])[cz["neighbour"]], cz["weight"].astype(np.float64), cz["ground"].astype(np.float64)

    cj, ci, nb, wt, gr = read_cells(a.cells); nc = netCDF4.Dataset(a.grid); glat, glon = np.array(nc["lat"][:]), np.array(nc["lon"][:]); nc.close(); NY, NX = len(glat), len(glon); idx = np.full((NY, NX), -1, np.int64); idx[cj, ci] = np.arange(len(cj))
    R = a.radius; oj, oi = np.meshgrid(np.arange(-R, R + 1), np.arange(-R, R + 1), indexing="ij"); kk = np.hypot(oj, oi) <= R + 0.5; oj, oi = oj[kk], oi[kk]
    cells = [(lambda c: c[c >= 0])(idx[np.clip(int(np.abs(glat - y_).argmin()) + oj, 0, NY - 1), np.clip(int(np.abs(glon - x_).argmin()) + oi, 0, NX - 1)]) for y_, x_ in zip(lat, lon)]
    G = np.array([np.median(gr[c]) if len(c) else np.nan for c in cells]); src = ok & np.isfinite(G) & np.isfinite(surf) & (np.abs(G - surf) <= a.wall)
    ground = {}
    for s, c in enumerate(cells):
        if not len(c):
            continue
        oth = src[nb[c]] & (nb[c] != s); w = wt[c] * oth; tot = w.sum(1); has = tot > 0; w = w / np.where(has, tot, 1)[:, None]; Mn = (w * np.nan_to_num(surf[nb[c]])).sum(1)
        ground[(GRID, s)] = gr[c]; ground[(OWN, s)] = np.full(len(c), surf[s]); ground[(BETWEEN, s)] = np.where(has, gr[c] + np.clip((a.hi - np.abs(gr[c] - Mn)) / (a.hi - a.lo), 0, 1) * (Mn - gr[c]), gr[c])

    def at_gauges(L, way):
        o = np.full(L.shape, np.nan)
        for s, c in enumerate(cells):
            if len(c):
                d = np.maximum((L[:, nb[c]] * wt[c][None]).sum(2) - ground[(way, s)][None, :], 0); o[:, s] = np.median(d, 1) if np.isfinite(d).all() else np.nanmedian(np.where(np.isfinite(d).all(0)[None, :], d, np.nan), 1)
        return o

    def pairs(js):
        an, res = [], []
        for j in js:
            L = z[f"level_forecast_{j}"].astype(np.float64); o = z[f"observed_{j}"].astype(np.float64); f = np.isfinite(L) & np.isfinite(o) & ok[None, :]; an.append((L - norm[None, :])[f]); res.append((o - L)[f])
        return np.concatenate(an), np.concatenate(res)

    def own_table(js):
        """[classes, gauges]: the largest observed minus fitted level of each gauge in each class of the fitted level, storms js; nan where the gauge had no hour in the class."""
        T = np.full((NC, NG), np.nan)
        for j in js:
            L = z[f"level_forecast_{j}"].astype(np.float64); o = z[f"observed_{j}"].astype(np.float64); f = np.isfinite(L) & np.isfinite(o) & ok[None, :]; c = np.digitize(L - norm[None, :], EDG); r = np.where(f, o - L, np.nan)
            for q in range(NC):
                hit = (c == q) & f
                T[q] = np.fmax(T[q], np.where(hit.any(0), np.max(np.where(hit, r, -np.inf), 0), np.nan))
        return T

    def filled(T):
        """Not below zero and not falling as the level rises; a class the gauge has not seen takes the class below, the lowest ones the first class seen."""
        F = np.maximum(T, 0)
        for q in range(1, NC):
            F[q] = np.where(np.isfinite(F[q]), np.fmax(F[q], F[q - 1]), F[q - 1])
        for q in range(NC - 2, -1, -1):
            F[q] = np.where(np.isfinite(F[q]), F[q], F[q + 1])
        return F

    def uppers(L, t, F):                                                   # L [hours, gauges] -> the three upper levels
        A = L + np.interp(L - norm[None, :], t.centre_m.to_numpy(), t.margin_m.to_numpy()); c = np.digitize(np.nan_to_num(L - norm[None, :]), EDG); m = F[c, ag[None, :]]; B = np.where(np.isfinite(m), L + m, A)
        return {MARGIN: A, ENV: B, BOTH: np.fmax(A, B)}

    def score(name, o, d, u):
        f = np.isfinite(o); wet = f & (o > a.wet); dry = f & (o <= a.wet); om = np.nanmax(o, 0); pl = np.nanmax(np.where(f, d, np.nan), 0); pu = np.nanmax(np.where(f, u, np.nan), 0); hi = om > a.core
        return {**name, "marsh_gauges": o.shape[1], "with_water_observed_under_most_likely": float((o <= d)[wet].mean()) if wet.any() else np.nan, "with_water_observed_under_upper": float((o <= u)[wet].mean()) if wet.any() else np.nan,
                "dry_shown_wet": float((d > a.wet)[dry].mean()) if dry.any() else np.nan, "dry_shown_wet_upper": float((u > a.wet)[dry].mean()) if dry.any() else np.nan, "mean_raise_with_water_m": float((u - d)[wet].mean()) if wet.any() else np.nan,
                "largest_depth_under_upper": float((om <= pu).mean()), "core_gauges": int(hi.sum()), "core_mean_error_m": float((pl - om)[hi].mean()) if hi.any() else np.nan, "core_mean_error_upper_m": float((pu - om)[hi].mean()) if hi.any() else np.nan,
                "core_under_upper": float((om <= pu)[hi].mean()) if hi.any() else np.nan, "core_more_than_0.5m_over_upper": float((om - pu > 0.5)[hi].mean()) if hi.any() else np.nan, "core_more_than_0.5m_above_observed": float((pu - om > 0.5)[hi].mean()) if hi.any() else np.nan}, wet, dry, om, pl, pu, hi

    Mall = margin_table(*pairs(left), a.quantile); Tall = own_table(left); Fall = filled(Tall.copy()); lines = []; tb = []
    for q in range(NC):
        v = Tall[q][np.isfinite(Tall[q])]; fv = Fall[q][np.isfinite(Fall[q])]
        tb.append({"fitted_level_above_normal_from_m": EDGES[q], "to_m": EDGES[q + 1], "gauges_that_have_been_in_the_class": len(v), "largest_excess_median_m": float(np.median(v)) if len(v) else np.nan, "largest_excess_90th_percentile_m": float(np.quantile(v, 0.9)) if len(v) else np.nan,
                   "largest_excess_highest_m": float(v.max()) if len(v) else np.nan, "envelope_median_m": float(np.median(fv)), "envelope_90th_percentile_m": float(np.quantile(fv, 0.9)), "margin_of_all_gauges_m": float(np.interp(np.clip(0.5 * (EDGES[q] + EDGES[q + 1]), -0.1, 1.5), Mall.centre_m, Mall.margin_m))})
    tb = pd.DataFrame(tb); tb.to_csv(out / "tables.csv", index=False); pd.set_option("display.width", 400); pd.set_option("display.max_colwidth", 70)
    lines += [f"{NG} gauges, {int(np.isfinite(Fall).all(0).sum())} with an envelope of their own; nine storms. By class of the fitted level above the normal level of the gauge:", tb.round(3).to_string(index=False)]

    rows, gs, pool = [], [], {}
    for j, k in enumerate(storms):
        js = left if j == FRJ else [x for x in left if x != j]; T = own_table(js); L = z[f"level_forecast_{j}"].astype(np.float64); U = uppers(L, Mall if j == FRJ else margin_table(*pairs(js), a.quantile), filled(T.copy()))
        obs = np.maximum(z[f"observed_{j}"].astype(np.float64) - surf[None, :], 0); use = None; seen_top = np.where(np.isfinite(T).any(0), NC - 1 - np.argmax(np.isfinite(T)[::-1], 0), -1)
        for way in (GRID, BETWEEN, OWN):
            with np.errstate(all="ignore"):
                d = at_gauges(L, way)
                if use is None:
                    use = ok & (np.isfinite(obs).mean(0) >= a.min_hours) & np.isfinite(d).all(0)
                for name, Lu in U.items():
                    u = at_gauges(Lu, way); r, wet, dry, om, pl, pu, hi = score({"storm": k, "ground": way, "upper": name}, obs[:, use], d[:, use], u[:, use]); rows.append(r)
                    if j != FRJ:
                        p = pool.setdefault((way, name), {x: [] for x in ("n", "wet_under", "wet_n", "dry_wet", "dry_wet_u", "dry_n", "om", "pl", "pu", "raise")}); p["wet_under"].append((obs[:, use] <= u[:, use])[wet].sum()); p["wet_n"].append(wet.sum()); p["dry_wet"].append((d[:, use] > a.wet)[dry].sum())
                        p["dry_wet_u"].append((u[:, use] > a.wet)[dry].sum()); p["dry_n"].append(dry.sum()); p["om"].append(om); p["pl"].append(pl); p["pu"].append(pu); p["raise"].append((u[:, use] - d[:, use])[wet].sum())
                    if name == ENV and way != GRID:
                        f = np.isfinite(obs[:, use]); top = np.where(f & np.isfinite(L[:, use]), np.digitize(np.nan_to_num(L[:, use] - norm[None, use]), EDG), -1).max(0); A_ = np.nanmax(np.where(f, at_gauges(U[MARGIN], way)[:, use], np.nan), 0)
                        gs.append(pd.DataFrame({"storm": k, "ground": way, "site": np.array(site)[use], "lat": lat[use], "lon": lon[use], "largest_depth_observed_m": om, "largest_depth_most_likely_m": pl, "largest_depth_margin_of_all_gauges_m": A_, "largest_depth_envelope_of_the_gauge_m": pu,
                                                "highest_class_of_the_fitted_level": top, "highest_class_the_gauge_had_been_in": seen_top[use], "envelope_from_a_lower_class": top > seen_top[use]}))
    st = pd.DataFrame(rows); st.to_csv(out / "storms.csv", index=False); gs = pd.concat(gs); gs.to_csv(out / "gauge_storms.csv", index=False); pr = []
    for (way, name), p in pool.items():
        om, pl, pu = (np.concatenate(p[x]) for x in ("om", "pl", "pu")); hi = om > a.core
        pr.append({"ground": way, "upper": name, "gauge_storms": len(om), "with_water_observed_under_upper": sum(p["wet_under"]) / sum(p["wet_n"]), "dry_shown_wet": sum(p["dry_wet"]) / sum(p["dry_n"]), "dry_shown_wet_upper": sum(p["dry_wet_u"]) / sum(p["dry_n"]), "mean_raise_with_water_m": sum(p["raise"]) / sum(p["wet_n"]),
                   "largest_depth_under_upper": (om <= pu).mean(), "core_gauge_storms": int(hi.sum()), "core_mean_error_m": (pl - om)[hi].mean(), "core_mean_error_upper_m": (pu - om)[hi].mean(), "core_under_upper": (om <= pu)[hi].mean(), "core_more_than_0.5m_over_upper": (om - pu > 0.5)[hi].mean(), "core_more_than_0.5m_above_observed": (pu - om > 0.5)[hi].mean()})
    pr = pd.DataFrame(pr); pr.to_csv(out / "storms_together.csv", index=False)
    lines += ["", "nine storms left out of the fit in turn, together (tables from the other eight storms)", pr.round(3).to_string(index=False)]
    for way in (GRID, BETWEEN, OWN):
        g = st[st.ground == way].pivot(index="storm", columns="upper", values="with_water_observed_under_upper").reindex(storms); g.index = [x[:14] for x in g.index]; lines += ["", f"gauge-hours with water in which the observed depth is not above the upper depth | {way}", g.round(2).to_string()]
    lines += ["", "Francine (tables from all nine storms)", st[st.storm.str.startswith("Francine")].drop(columns=["storm"]).round(3).to_string(index=False)]
    c9 = gs[(gs.largest_depth_observed_m > a.core) & ~gs.storm.str.startswith("Francine")]
    for way in (BETWEEN, OWN):
        g = c9[c9.ground == way]; lines += ["", f"gauge-storms with more than {a.core} m observed, nine storms | {way} | by whether the gauge had been in so high a class of the fitted level in the other storms"]
        for lab, m in (("had been", ~g.envelope_from_a_lower_class), ("had not (envelope carried up from a lower class)", g.envelope_from_a_lower_class)):
            x = g[m]; lines += [f"  {lab}: {len(x)} | observed under the envelope {100 * (x.largest_depth_observed_m <= x.largest_depth_envelope_of_the_gauge_m).mean():.0f}%, mean error of the envelope {(x.largest_depth_envelope_of_the_gauge_m - x.largest_depth_observed_m).mean():+.2f} m, of the margin of all gauges {(x.largest_depth_margin_of_all_gauges_m - x.largest_depth_observed_m).mean():+.2f} m"]
    print(chr(10).join(lines), flush=True); n0 = len(lines)

    # the replayed forecast times of the product, 6 h ahead: between the gauges, and the area on the ground in use
    ds = Path(a.dataset); sd = pd.read_csv(ds / "stations.csv", dtype={"station_id": str}); row = {i: k for k, (s_, i) in enumerate(zip(sd.source, sd.station_id)) if s_ == "CRMS"}; tm = pd.DatetimeIndex(np.load(ds / "time.npy")); vals = np.load(ds / "values.npy", mmap_mode="r"); rs = np.array([row[i] for i in site])
    cj6, ci6, nb6, wt6, gr6 = read_cells(a.cells_in_use); rr, keep = [], {"site_lat": lat, "site_lon": lon}

    def blocks(f):
        ny, nx = NY // 4 * 4, NX // 4 * 4
        with np.errstate(all="ignore"):
            return np.nanmax(f[:ny, :nx].reshape(ny // 4, 4, nx // 4, 4), (1, 3)).astype(np.float32)

    for d_ in sorted((p for p in Path(a.replays).iterdir() if (p / "marsh_sites.csv").exists() and (p / "floodmap.nc").exists()), key=lambda p: p.name):
        ms = pd.read_csv(d_ / "marsh_sites.csv"); ms = ms[ms.lead_h == 6]; cycle = pd.Timestamp(ms.valid_utc.iloc[0]) - pd.Timedelta(hours=6); g = ms.set_index("site").level_m; L = np.array([g.get(s_, np.nan) for s_ in site])[None, :]; U = uppers(L, Mall, Fall)
        obs = np.maximum(np.asarray(vals[rs, tm.get_indexer([cycle + pd.Timedelta(hours=6)])[0]], np.float64) - surf, 0)[None, :]; use = None
        nc = netCDF4.Dataset(d_ / "floodmap.nc"); F = np.ma.filled(nc["depth"][6], np.nan).astype(np.float64); nc.close(); mh = np.isfinite(F[cj6, ci6]); base = np.maximum((L[0][nb6] * wt6).sum(1) - gr6, 0); area = {}
        for name, Lu in U.items():
            FU = F.copy(); FU[cj6, ci6] = F[cj6, ci6] + np.nan_to_num(np.maximum((Lu[0][nb6] * wt6).sum(1) - gr6, 0) - base); area[name] = (float((FU[cj6, ci6][mh] > 0.3).sum() * 0.01), float((FU[cj6, ci6][mh] > 1.0).sum() * 0.01))
            if d_.name in a.show:
                keep[f"{d_.name}_{name}"] = blocks(FU)
        if d_.name in a.show:
            keep[f"{d_.name}_most likely"] = blocks(F); keep[f"{d_.name}_observed"] = obs[0]
        for way in (GRID, BETWEEN, OWN):
            with np.errstate(all="ignore"):
                d = at_gauges(L, way)
                if use is None:
                    use = ok & np.isfinite(obs[0]) & np.isfinite(d[0])
                for name, Lu in U.items():
                    u = at_gauges(Lu, way); r = score({"forecast_time_utc": cycle, "ground": way, "upper": name}, obs[:, use], d[:, use], u[:, use])[0]; o_ = obs[0, use]; hi = o_ > a.core
                    rr.append({**{k_: v for k_, v in r.items() if not k_.startswith(("largest", "core"))}, "observed_share_with_water": float((o_ > a.wet).mean()), "gauges_observed_above_core": int(hi.sum()), "core_mean_error_m": float((d[0, use] - o_)[hi].mean()) if hi.any() else np.nan,
                               "core_mean_error_upper_m": float((u[0, use] - o_)[hi].mean()) if hi.any() else np.nan, "marsh_half_km2_above_0.3m_most_likely": float((F[cj6, ci6][mh] > 0.3).sum() * 0.01), "marsh_half_km2_above_0.3m_upper": area[name][0],
                               "marsh_half_km2_above_1m_most_likely": float((F[cj6, ci6][mh] > 1.0).sum() * 0.01), "marsh_half_km2_above_1m_upper": area[name][1]})
    keep["lat"] = glat[:NY // 4 * 4].reshape(-1, 4).mean(1); keep["lon"] = glon[:NX // 4 * 4].reshape(-1, 4).mean(1); np.savez_compressed(out / "fields.npz", **keep)
    rp = pd.DataFrame(rr); rp.to_csv(out / "replays.csv", index=False); lines += ["", "replayed forecast times of the product (forecast inputs), 6 h ahead; area on the ground in use (the same in the three grounds)"]
    for name in (MARGIN, ENV, BOTH):
        g = rp[(rp.ground == BETWEEN) & (rp.upper == name)].drop(columns=["ground", "upper"]); lines += ["", f"{name} | {BETWEEN}", g.round(2).to_string(index=False)]
    (out / "summary.txt").write_text(chr(10).join(lines), encoding="utf-8"); print(chr(10).join(lines[n0:])); print(f"-> {out}, {time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
