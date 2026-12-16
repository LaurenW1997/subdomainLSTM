"""Page of the three domains (Louisiana100m, Galveston100m, Texas100m): the data of the page. The maps and the forecasts are
read only; one new file is written (--out, JSON packed with gzip).

The flood maps of the three domains for the same forecast time (floodmap.nc of floodmap_cycle.py for Louisiana100m and of
floodmap_cycle_packed.py for the other two) are put on one lattice of blocks of about 400 m in latitude and longitude:
  lattice   the blocks of the first --domain (4 x 4 of its cells, as on the page of Louisiana100m), carried on to cover the others;
            the cells of the other domains go to the block their centre lies in (the grid of Galveston100m is stretched: 16 to
            64 of its cells per block; Texas100m about 17)
  land      depth of a block = the largest depth of its cells with a map (steps of 0.02 m)
  water     level of a block = the mean water level of its cells with one, 4 or more cells (cm)
  overlap   where two domains cover a block it takes the domain in which it lies farther from the edge of the grid (mean over
            the cells of the block of the distance to the nearest of the four edges of their grid; my choice for this page; the
            two maps are not blended). The domain of every block is kept, so the page can name it.
For every forecast time (--times) the gauges with a forecast are added: the level of the 12 h before (hourly mean over the
centred hour from the readings the forecast saved, levels.pkl, without the single readings more than 0.5 m from both
neighbours, which the forecast leaves out too), the last observation, the forecasts for 1 to
6 h with the lowest and the highest of the five models, and, when a later forecast under --forecasts has saved them, the level
observed in the 6 h after (the last of these hours holds its first half only). Levels of the gauges are in the datum of the
gauge as the forecast gives it. Control points of a mapping model are the gauges of inputs.csv next to the map.
Input : --domain NAME=DIR (DIR/<time>/floodmap.nc, inputs.csv; the first is the one the lattice follows), --land NAME=FILE (npz with
        land [y, x], or with dmax_no_storm: land where it is 0.1 m or less), --forecasts DIR (<time>/forecast.csv, levels.pkl),
        --times forecast times (the first is shown first)
Output: --out FILE.json.gz (new); a summary on standard output
Usage : python floodmap_three_domains_data.py --domain Louisiana100m=DIR --domain Galveston100m=DIR --domain Texas100m=DIR --land Louisiana100m=FILE ... --forecasts DIR --times 20261216T18 20261216T12 --out FILE.json.gz
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

STEP = 0.02; b64 = lambda x, t: base64.b64encode(np.ascontiguousarray(x, dtype=t).tobytes()).decode(); bits = lambda m: base64.b64encode(np.packbits(m).tobytes()).decode()
num = lambda v, k=3: None if v is None or not np.isfinite(v) else round(float(v), k)


def despike(s: pd.Series, min_jump: float = 0.5, max_gap: str = "1h") -> pd.Series:
    """The readings without the single ones that stand more than `min_jump` apart from both neighbours: the rule of forecast.py
    (despike_readings of scripts/data/common.py), so the page shows the readings the water-level model was given."""
    s = s[~s.index.duplicated(keep="first")].sort_index().dropna()
    if len(s) < 3:
        return s
    v = s.to_numpy(dtype=np.float64); t = s.index; up, down = v[1:-1] - v[:-2], v[1:-1] - v[2:]
    bad = (np.sign(up) == np.sign(down)) & (np.abs(up) > min_jump) & (np.abs(down) > min_jump) & (np.abs(v[:-2] - v[2:]) < 0.5 * np.minimum(np.abs(up), np.abs(down))) & np.asarray((t[2:] - t[:-2]) <= pd.Timedelta(max_gap))
    keep = np.ones(len(s), bool); keep[1:-1] = ~bad; return s[keep]


class Reduce:
    """The cells chosen, grouped by their block: largest and mean of a value per block."""

    def __init__(self, b):
        self.o = np.argsort(b, kind="stable"); bs = b[self.o]; self.st = np.flatnonzero(np.r_[True, bs[1:] != bs[:-1]]); self.ub = bs[self.st]

    def largest(self, v):
        return np.fmax.reduceat(v[self.o], self.st)

    def mean(self, v, least):
        w = v[self.o]; f = np.isfinite(w); s = np.add.reduceat(np.where(f, w, 0.0).astype(np.float64), self.st); k = np.add.reduceat(f.astype(np.int64), self.st); return np.where(k >= least, s / np.maximum(k, 1), np.nan)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--domain", action="append", required=True); ap.add_argument("--land", action="append", required=True); ap.add_argument("--forecasts", required=True)
    ap.add_argument("--times", nargs="+", required=True); ap.add_argument("--out", required=True); ap.add_argument("--least-water-cells", type=int, default=4); a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"
    dom = [d.split("=", 1) for d in a.domain]; names = [n for n, _ in dom]; land_file = dict(d.split("=", 1) for d in a.land); T0 = a.times[0]; ND = len(dom)
    ll = []
    for n, d in dom:
        with netCDF4.Dataset(Path(d) / T0 / "floodmap.nc") as o:
            la, lo = np.asarray(o["lat"][:], np.float64), np.asarray(o["lon"][:], np.float64)
        if la.ndim == 1:
            la, lo = np.repeat(la[:, None], len(lo), 1), np.repeat(lo[None, :], len(la), 0)
        ll.append((la, lo))
    la0, lo0 = ll[0]; dy, dx = float(la0[1, 0] - la0[0, 0]), float(lo0[0, 1] - lo0[0, 0]); assert np.abs(la0 - la0[:, :1]).max() < 1e-6 and np.abs(lo0 - lo0[:1, :]).max() < 1e-6, "the first domain must have a regular grid"
    DLAT, DLON = 4 * dy, 4 * dx; s0, w0 = float(la0[0, 0]) - dy / 2, float(lo0[0, 0]) - dx / 2; S = min(x.min() for x, _ in ll) - dy; Wd = min(x.min() for _, x in ll) - dx; N = max(x.max() for x, _ in ll) + dy; E = max(x.max() for _, x in ll) + dx
    LATE = s0 - np.ceil((s0 - S) / DLAT) * DLAT; LONE = w0 - np.ceil((w0 - Wd) / DLON) * DLON; NROW = int(np.ceil((N - LATE) / DLAT)); NCOL = int(np.ceil((E - LONE) / DLON)); NB = NROW * NCOL
    print(f"lattice: {NROW} x {NCOL} blocks of {DLAT:.6f} x {DLON:.6f} degrees ({DLAT * 111.2:.3f} x {DLON * 111.2 * np.cos(np.deg2rad(29.5)):.3f} km), south-west corner {LATE:.5f}, {LONE:.5f}", flush=True)
    bidx, edt, isw, outline = [], [], np.zeros((ND, NB), bool), []
    for k, (n, d) in enumerate(dom):
        la, lo = ll[k]; b = (np.floor((la - LATE) / DLAT).astype(np.int64) * NCOL + np.floor((lo - LONE) / DLON).astype(np.int64)).ravel(); bidx.append(b); cnt = np.bincount(b, minlength=NB)
        km = 111.2; ck = np.cos(np.deg2rad(la)); e = np.minimum(np.minimum(la - la[:1, :], la[-1:, :] - la) * km, np.minimum(lo - lo[:, :1], lo[:, -1:] - lo) * km * ck) + 0.05      # km from the cell to the nearest edge of its grid
        edt.append(np.bincount(b, e.ravel(), NB) / np.maximum(cnt, 1)); z = np.load(land_file[n]); land = z["land"] if "land" in z.files else z["dmax_no_storm"] <= 0.1; assert land.shape == la.shape, f"{n}: the land file is not on the grid of the map"
        isw[k] = np.bincount(b, (~land).ravel().astype(np.float64), NB) / np.maximum(cnt, 1) >= 0.5; ny, nx = la.shape; st = max(1, min(ny, nx) // 60)
        ring = [(j, 0) for j in range(0, ny, st)] + [(ny - 1, i) for i in range(0, nx, st)] + [(j, nx - 1) for j in range(ny - 1, -1, -st)] + [(0, i) for i in range(nx - 1, -1, -st)]; outline.append([[round(float(lo[j, i]), 4), round(float(la[j, i]), 4)] for j, i in ring])
        print(f"{n}: grid {la.shape}, covers {int((cnt > 0).sum())} blocks, cells per block {np.percentile(cnt[cnt > 0], [5, 50, 95]).round(0).tolist()}", flush=True)
    E_ = np.stack(edt); owner = np.where(E_.max(0) > 0, E_.argmax(0) + 1, 0).astype(np.uint8); water = np.zeros(NB, bool)
    for k in range(ND):
        m = owner == k + 1; water[m] = isw[k][m]; print(f"{names[k]}: owns {int(m.sum())} blocks; in two or more domains {int(((E_ > 0).sum(0) > 1)[E_[k] > 0].sum())}, of them kept {int((m & ((E_ > 0).sum(0) > 1)).sum())}")

    cases, Dall, Wall = {}, {}, {}
    for t in a.times:
        Dp = np.full((7, NB), np.nan, np.float32); Wl = np.full((7, NB), np.nan, np.float32); info = {}
        for k, (n, d) in enumerate(dom):
            own = owner == k + 1
            with netCDF4.Dataset(Path(d) / t / "floodmap.nc") as o:
                dep = np.ma.filled(o["depth"][:].astype(np.float32), np.nan).reshape(7, -1); lev = np.ma.filled(o["water_level"][:].astype(np.float32), np.nan).reshape(7, -1); issue = str(o.forecast_time_utc)
            c = np.flatnonzero(np.isfinite(dep).any(0)); r = Reduce(bidx[k][c]); u = own[r.ub]
            for L in range(7):
                Dp[L, r.ub[u]] = r.largest(dep[L, c])[u]
            c = np.flatnonzero(np.isfinite(lev).any(0)); r = Reduce(bidx[k][c]); u = own[r.ub]
            for L in range(7):
                Wl[L, r.ub[u]] = r.mean(lev[L, c], a.least_water_cells)[u]
            I = pd.read_csv(Path(d) / t / "inputs.csv", dtype={"station_id": str}); g6 = I[I.lead_h == 6]
            info[n] = {"control_points": int(len(g6)), "filled_from_the_others_6h": int(g6.filled_from_the_other_control_points.sum()), "controls": sorted({f"{s}|{i}" for s, i in zip(I.source, I.station_id)})}
            del dep, lev
        Dall[t], Wall[t] = Dp, Wl; cases[t] = {"issue_utc": pd.Timestamp(issue).strftime("%Y-%m-%d %H:%M"), "leads_h": list(range(7)), "domains": info}
        print(f"{t}: blocks with a depth {int(np.isfinite(Dp).any(0).sum())}, of them 0.1 m or more 6 h ahead {int((Dp[6] >= 0.1).sum())}; blocks with a water level {int(np.isfinite(Wl).any(0).sum())}", flush=True)
    landm = np.zeros(NB, bool); wset = np.zeros(NB, bool)
    for t in a.times:
        landm |= np.isfinite(Dall[t]).any(0); wset |= np.isfinite(Wall[t]).any(0)
    wi = np.flatnonzero(wset)
    for t in a.times:
        Dp, Wl = Dall[t], Wall[t]; wet = np.flatnonzero(np.nanmax(np.where(np.isfinite(Dp), Dp, 0), 0) >= 0.1); q = np.where(np.isfinite(Dp[:, wet]), np.minimum(np.round(Dp[:, wet] / STEP), 250), 255).T
        v = Wl[:, wi].astype(np.float64); f = np.isfinite(v); ref = np.where(f.any(0), np.round(100 * np.where(f, v, 0).sum(0) / np.maximum(f.sum(0), 1)), -32768); dl = np.where(f, np.clip(np.round((100 * v - ref[None, :]) / 2), -127, 127), -128).T
        cases[t]["land_wet"] = {"block": b64(wet, "<u4"), "depth": b64(q, np.uint8)}; cases[t]["water"] = {"ref_cm": b64(ref, "<i2"), "delta_2cm": b64(dl, np.int8)}
        back = np.where(dl == -128, np.nan, (ref[:, None] + 2 * dl) / 100); print(f"{t}: wet land blocks {len(wet)}; water level as packed against the mean of the block: largest difference {np.nanmax(np.abs(back - v.T)):.3f} m ({int((np.abs(back - v.T) > 0.011).sum())} values off by more than 0.011 m)")

    # gauges
    F = {t: pd.read_csv(Path(a.forecasts) / t / "forecast.csv", dtype={"station_id": str}) for t in a.times}; keep = {}
    for t in a.times:
        for r in F[t].itertuples():
            if r.status == "ok" and any(n in str(r.domains) for n in names):
                keep.setdefault((r.source, r.station_id), r)
    keys = sorted(keep); gauges = []
    for key in keys:
        r = keep[key]; b = int(np.floor((r.lat - LATE) / DLAT)) * NCOL + int(np.floor((r.lon - LONE) / DLON)); inside = 0 <= r.lat - LATE < NROW * DLAT and 0 <= r.lon - LONE < NCOL * DLON
        gauges.append({"source": key[0], "id": key[1], "name": str(r.name), "lat": round(float(r.lat), 5), "lon": round(float(r.lon), 5), "datum": str(r.datum), "domains": [n for n in names if n in str(r.domains)], "block": b if inside else -1,
                       "control": [n for n in names if any(f"{key[0]}|{key[1]}" in cases[t]["domains"][n]["controls"] for t in a.times)]})
    have = sorted(p.name for p in Path(a.forecasts).iterdir() if (p / "levels.pkl").exists())
    for t in a.times:
        f = F[t]; row = {(r.source, r.station_id): r for r in f.itertuples()}; issue = pd.Timestamp(f.cycle_utc.iloc[0]); RD = pd.read_pickle(Path(a.forecasts) / t / "levels.pkl"); later = [x for x in have if x > t]; RL = pd.read_pickle(Path(a.forecasts) / later[-1] / "levels.pkl") if later else None
        hb = pd.DatetimeIndex([issue + pd.Timedelta(hours=h) for h in range(-12, 1)]); ha = pd.DatetimeIndex([issue + pd.Timedelta(hours=h) for h in range(1, 7)]); G = []; nafter = 0

        def hourly(R, key, idx):
            if R is None or key not in R or len(R[key]) == 0:
                return np.full(len(idx), np.nan)
            s = despike(R[key]); s.index = s.index + pd.Timedelta(minutes=30); return np.array(s.resample("1h").mean().reindex(idx), np.float64)

        for key in keys:
            r = row.get(key)
            if r is None or r.status != "ok":
                G.append(None); continue
            ob = hourly(RD, key, hb)
            if pd.notna(r.last_obs_utc) and pd.Timestamp(r.last_obs_utc) == issue:
                ob[-1] = r.last_obs_m
            else:
                ob[-1] = np.nan
            oa = hourly(RL, key, ha); nafter += int(np.isfinite(oa).any())
            G.append({"before": [num(v) for v in ob], "fc": [num(getattr(r, f"fcst_{h}h_m")) for h in range(1, 7)], "lo": [num(getattr(r, f"member_min_{h}h_m")) for h in range(1, 7)], "hi": [num(getattr(r, f"member_max_{h}h_m")) for h in range(1, 7)],
                      "after": [num(v) for v in oa] if np.isfinite(oa).any() else None})
        cases[t]["gauges"] = G; cases[t]["observed_after_from"] = later[-1] if later and nafter else None
        e = np.array([[g["after"][h] - g["fc"][h] if g and g["after"] and g["after"][h] is not None and g["fc"][h] is not None else np.nan for h in range(6)] for g in G])
        print(f"{t}: gauges with a forecast {sum(g is not None for g in G)} of {len(keys)}; with a level observed afterwards {nafter}" + (f" (readings of {later[-1]}); forecast against it, RMSE over the gauges at 1 / 3 / 6 h: " + " / ".join(f"{np.sqrt(np.nanmean(e[:, h] ** 2)):.3f} m ({int(np.isfinite(e[:, h]).sum())})" for h in (0, 2, 5)) if nafter else ""))
        for n in names:
            cases[t]["domains"][n].pop("controls")
    data = {"grid": {"rows": NROW, "cols": NCOL, "lat_south_edge": LATE, "lon_west_edge": LONE, "dlat": DLAT, "dlon": DLON}, "depth_step_m": STEP, "domains": names, "outlines": outline, "owner": b64(owner, np.uint8), "water": bits(water), "land_with_a_map": bits(landm),
            "water_blocks": bits(wset), "gauges": gauges, "cases": cases}
    raw = json.dumps(data, separators=(",", ":")).encode(); out.write_bytes(gzip.compress(raw, 9, mtime=0)); print(f"gauges {len(gauges)}: " + ", ".join(f"{n} {sum(n in g['domains'] for g in gauges)} (control points {sum(n in g['control'] for g in gauges)})" for n in names))
    print("->", out, f"{len(raw) / 1e6:.1f} MB of JSON, {out.stat().st_size / 1e6:.1f} MB packed")


if __name__ == "__main__":
    main()
