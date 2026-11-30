"""Flood map of one forecast cycle: from the forecast of the water-level model (forecast.py) to maps of the depth on land for the
last observation and for 1 to 6 h ahead. Trial product; nothing is sent anywhere, everything is written to --out/<cycle>/.

Chain (as checked on Hurricane Francine, deliverables/35_floodmap.md):
  1. levels at the control points: last observation and the forecasts for +1 .. +6 h of forecast.csv, to NAVD88 (station table);
  2. guard: a control point without a forecast, with a status other than ok or with a level outside --bounds counts as missing;
     a missing control point takes its expectation given the others (covariance of the training runs); with fewer than
     --min-points control points no map is made;
  3. moved to the level of the numerical model with the offset of each station (observed_inputs.py), then --add m added back at
     every control point (the sea level the numerical model lacks in the training runs; 0.35 m);
  4. the mapping model after Bao et al. (2025) (p2m_paper.py): depth of every land cell that has a model.
For a test on a past time, --replay takes the forecasts from a file of forecast_inputs.py instead of forecast.csv.
What the map is and is not: checked against observations on the marsh only (deliverables/35_floodmap.md); where the surge is
highest it is too low; land that floods by rainfall is mapped from two storms and not checked.
Input : --forecast forecast.csv of forecast.py (or --replay NPZ --issue TIME), --sums DIR (controls_used.csv, xref.npy, sums_<run>.npz of
        the eleven Ida runs), --offsets stations.csv of observed_inputs.py, --table config/operational_stations_grid_datum.csv,
        --model model.npz of p2m_paper.py, --ida DIR (grid), --land eval_<run>.npz (dmax_no_storm)
Output: --out/<cycle>/ floodmap.nc (depth [lead, lat, lon], m), inputs.csv (one row per control point and lead), summary.json, floodmap.png
Usage : python floodmap_cycle.py --forecast DIR/20261114T15/forecast.csv --sums DIR --offsets FILE --table FILE --model FILE --ida DIR --land FILE --out DIR
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapping_fit import grid  # noqa: E402
from p2m_paper import predict  # noqa: E402

RUNS = ["Exp2_no_wind", "Exp3_no_precipitation", "Exp4_river_only", "Exp5_Ida_base", "Exp6_absolute_base", "Exp7_wind_base", "Exp8_precipitation_base", "drought_river_storm", "drought_river_no_storm", "flood_river_storm", "flood_river_no_storm"]
LEADS = list(range(7)); THR = (0.1, 0.3, 0.5, 1.0, 2.0)
DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0, 20]; DRY, WATER, INK = "#f5f4f0", "#dfe6ee", "#1a1a1a"


def expectation(C, xm, lam, x, have, s) -> float:
    """Expectation of control point s given the control points `have` of the vector x (covariance C, mean xm of the training runs)."""
    w = np.linalg.solve(C[np.ix_(have, have)] + lam * np.eye(int(have.sum())), C[have, s]); return float(xm[s] + (x[have] - xm[have]) @ w)


def read_forecast(a, keys):
    """Level [lead, control point] in the datum of the station, status per control point, cycle time."""
    L = np.full((7, len(keys)), np.nan); status = ["not in the forecast"] * len(keys)
    if a.replay:
        z = np.load(a.replay); t0 = pd.DatetimeIndex(z["t0"]); k = t0.get_indexer([pd.Timestamp(a.issue)])[0]; assert k >= 0, f"{a.issue} is not an issue time of {a.replay}"; col = {(s, i): n for n, (s, i) in enumerate(zip(z["source"], z["station_id"]))}
        v0 = pd.DatetimeIndex(z["valid"]).get_indexer([t0[k]])[0]
        for n, key in enumerate(keys):
            if key in col:
                L[0, n] = z["observed"][v0, col[key]]; L[1:, n] = z["forecast"][k, :, col[key]]; status[n] = "ok" if np.isfinite(L[1:, n]).all() else "no forecast"
        return L, status, t0[k]
    f = pd.read_csv(a.forecast, dtype={"station_id": str}); row = {(r.source, r.station_id): r for r in f.itertuples()}; cycle = pd.Timestamp(f.cycle_utc.iloc[0])
    for n, key in enumerate(keys):
        if key in row:
            r = row[key]; L[0, n] = r.last_obs_m if pd.notna(r.last_obs_utc) and pd.Timestamp(r.last_obs_utc) == cycle else np.nan; L[1:, n] = [getattr(r, f"fcst_{h}h_m") for h in range(1, 7)]; status[n] = str(r.status)
    return L, status, cycle


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("sums", "offsets", "table", "model", "ida", "land", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--forecast"); ap.add_argument("--replay"); ap.add_argument("--issue"); ap.add_argument("--add", type=float, default=0.35); ap.add_argument("--noise", type=float, default=0.12)
    ap.add_argument("--bounds", type=float, nargs=2, default=[-3.0, 8.0], help="a level (m, NAVD88) outside these counts as a bad reading"); ap.add_argument("--min-points", type=int, default=5); ap.add_argument("--warn-points", type=int, default=24); ap.add_argument("--chunk", type=int, default=400000)
    a = ap.parse_args(); assert bool(a.forecast) != bool(a.replay and a.issue), "give --forecast, or --replay with --issue"; t00 = time.time()
    sums = Path(a.sums); c = pd.read_csv(sums / "controls_used.csv", dtype={"station_id": str}); P = len(c); used = c.used.to_numpy(bool); xref = np.load(sums / "xref.npy"); keys = [(r.source, r.station_id) for r in c.itertuples()]
    tab = pd.read_csv(a.table, dtype=str, keep_default_na=False); tab = tab[tab.domain == "Louisiana100m_full"]; add = {(r.source, r.station_id): float(r.to_navd88_add_m) for r in tab.itertuples() if r.to_navd88_add_m != ""}
    of = pd.read_csv(a.offsets, dtype={"station_id": str}); off_of = {(r.source, r.station_id): float(r.offset_m) for r in of.itertuples()}; off = np.array([off_of.get(k, np.nan) for k in keys]); assert np.isfinite(off[used]).all()
    n = 0; Sx = np.zeros(P); Sxx = np.zeros((P, P))
    for r in RUNS:
        s_ = np.load(sums / f"sums_{r}.npz"); n += int(s_["n"]); Sx += s_["Sx"]; Sxx += s_["Sxx"]
    xm = Sx / n; C = Sxx - n * np.outer(xm, xm); lam = n * a.noise ** 2

    lev, status, cycle = read_forecast(a, keys); tag = cycle.strftime("%Y%m%dT%H"); out = Path(a.out) / tag; assert not (out / "floodmap.nc").exists(), f"{out} holds a map already"; out.mkdir(parents=True, exist_ok=True)
    nav = lev + np.array([add.get(k, 0.0) for k in keys])[None, :]; bad = np.isfinite(nav) & ((nav < a.bounds[0]) | (nav > a.bounds[1])); ok_st = np.array([s == "ok" for s in status])
    x = nav + off[None, :] - xref[None, :]; x[:, ~ok_st] = np.nan; x[bad] = np.nan; x[:, ~used] = np.nan; rows = []; X = np.full((7, P), np.nan); made = np.zeros(7, bool)
    for L in LEADS:
        have = np.isfinite(x[L]) & used; xf = x[L].copy()
        if have.sum() >= a.min_points:
            for s in np.where(used & ~have)[0]:
                xf[s] = expectation(C, xm, lam, x[L], have, s)
            xf[~used] = xm[~used]; X[L] = xf; X[L, used] += a.add; made[L] = True
        for s in np.where(used)[0]:
            rows.append({"lead_h": L, "valid_utc": cycle + pd.Timedelta(hours=L), "source": keys[s][0], "station_id": keys[s][1], "name": c.name[s], "lat": c.lat[s], "lon": c.lon[s], "status_in_the_forecast": status[s],
                         "level_station_datum_m": lev[L, s], "level_navd88_m": nav[L, s], "outside_bounds": bool(bad[L, s]), "filled_from_the_other_control_points": bool(made[L] and not have[s]),
                         "input_of_the_mapping_model_m": X[L, s] if made[L] else np.nan, "input_minus_training_mean_m": (X[L, s] - a.add - xm[s]) if made[L] else np.nan})
    I = pd.DataFrame(rows); I.to_csv(out / "inputs.csv", index=False); npts = I.groupby("lead_h").apply(lambda g: int((~g.filled_from_the_other_control_points & g.level_navd88_m.notna() & ~g.outside_bounds & (g.status_in_the_forecast == "ok")).sum()))
    print(f"cycle {cycle}: control points with a value per lead {npts.to_dict()} of {int(used.sum())}; maps made for leads {[L for L in LEADS if made[L]]}", flush=True)

    m = np.load(a.model); model = {k: m[k] for k in m.files}; jj, ii = model["jj"], model["ii"]; h, roms, lat, lon = grid(Path(a.ida)); NY, NX = h.shape; land = np.load(a.land)["dmax_no_storm"] <= 0.1; wet = float(model["wet"])
    sel = np.where((model["model"] > 0) & land[jj, ii])[0]; dep = np.full((7, len(sel)), np.nan, np.float32); Xin = np.where(made[:, None], X, 0.0)[:, model["used"]]
    for s0 in range(0, len(sel), a.chunk):
        p = predict(model, Xin, sel[s0:s0 + a.chunk]); dep[:, s0:s0 + a.chunk] = np.where(p > wet, p, 0)
    dep[~made] = np.nan; cell_km2 = 0.01; areas = {int(L): {f"above_{t}_m_km2": float((dep[L] > t).sum() * cell_km2) if made[L] else None for t in THR} for L in LEADS}

    o = netCDF4.Dataset(out / "floodmap.nc", "w", format="NETCDF4"); o.createDimension("lead", 7); o.createDimension("lat", NY); o.createDimension("lon", NX)
    v = o.createVariable("lead", "i4", ("lead",)); v.units = "hours after the forecast time"; v.long_name = "0 = the last observation, 1 to 6 = forecast"; v[:] = LEADS
    v = o.createVariable("valid_time", "f8", ("lead",)); v.units = "hours since 1970-01-01 00:00:00"; v.calendar = "gregorian"; v[:] = [(cycle + pd.Timedelta(hours=L) - pd.Timestamp("1970-01-01")) / pd.Timedelta("1h") for L in LEADS]
    for name, arr, u in (("lat", lat, "degrees_north"), ("lon", lon, "degrees_east")):
        v = o.createVariable(name, "f8", (name,)); v.units = u; v[:] = arr
    d = o.createVariable("depth", "f4", ("lead", "lat", "lon"), zlib=True, complevel=4, shuffle=True, chunksizes=(1, 335, 551), least_significant_digit=2, fill_value=np.float32(np.nan)); d.units = "m"; d.long_name = "water depth above the ground of the grid, land cells with a mapping model; missing elsewhere and where no map could be made"
    buf = np.full((NY, NX), np.nan, np.float32)
    for L in LEADS:
        buf[:] = np.nan; buf[jj[sel], ii[sel]] = dep[L]; d[L] = buf
    o.title = "Flood map from the water-level forecast, Louisiana100m grid - trial product, not for operational use"; o.forecast_time_utc = str(cycle); o.source = ("replay of " + str(a.replay)) if a.replay else str(a.forecast); o.mapping_model = str(a.model); o.added_to_the_inputs_m = a.add
    o.limits = "checked against observations on the marsh only; too low where the surge is highest; land that floods by rainfall is not checked"; o.control_points_with_a_value = json.dumps({int(k): int(v_) for k, v_ in npts.items()}); o.close()
    warn = [f"lead {L} h: only {int(npts[L])} of {int(used.sum())} control points have a value" for L in LEADS if npts[L] < a.warn_points] + [f"lead {L} h: no map (fewer than {a.min_points} control points)" for L in LEADS if not made[L]]
    warn += [f"{r.name}: level outside {a.bounds} m at lead {r.lead_h} h, not used" for r in I[I.outside_bounds].itertuples()]
    S = {"forecast_time_utc": str(cycle), "trial_product": True, "added_to_the_inputs_m": a.add, "control_points_used": int(used.sum()), "control_points_with_a_value_per_lead": {int(k): int(v_) for k, v_ in npts.items()},
         "land_cells_with_a_model_km2": float(len(sel) * cell_km2), "flooded_area_per_lead": areas, "warnings": warn, "seconds": round(time.time() - t00, 1)}; (out / "summary.json").write_text(json.dumps(S, indent=1))

    plt.rcParams.update({"font.family": ["Times New Roman", "Nimbus Roman", "STIXGeneral"], "font.size": 10.5, "mathtext.fontset": "stix"}); st = 4; ny, nx = NY // st, NX // st; blk = lambda q, fn: fn(fn(q[:ny * st, :nx * st].reshape(ny, st, nx, st), 3), 1)
    water = blk((~land).astype(np.float32), np.mean) >= 0.5; ext = [lon[0], lon[nx * st - 1], lat[0], lat[ny * st - 1]]; dcm = ListedColormap(DEPTH); dn = BoundaryNorm(DEPTH_B, dcm.N); bcm = ListedColormap([DRY, WATER]); cols = [1, 3, 6]
    fig, axs = plt.subplots(1, 3, figsize=(17.0, 4.3))
    for ax, L in zip(axs, cols):
        ax.imshow(np.where(water, 1.0, 0.0), extent=ext, origin="lower", cmap=bcm, vmin=0, vmax=1, aspect="auto", interpolation="nearest")
        if made[L]:
            buf[:] = 0; buf[jj[sel], ii[sel]] = dep[L]; f = blk(buf, np.max); im = ax.imshow(np.where(~water & (f > DEPTH_B[0]), f, np.nan), extent=ext, origin="lower", cmap=dcm, norm=dn, aspect="auto", interpolation="nearest")
        g = I[I.lead_h == L]; real = ~g.filled_from_the_other_control_points; ax.scatter(g.lon[real], g.lat[real], s=14, color="#111111", marker="^", zorder=5, label="control point with a forecast"); ax.scatter(g.lon[~real], g.lat[~real], s=22, facecolor="none", edgecolor="#c2410c", marker="^", linewidth=1.0, zorder=5, label="control point filled from the others")
        ax.set_xlim(-94.1, -88.4); ax.set_ylim(28.85, 30.75); ax.set_aspect(1 / np.cos(np.deg2rad(29.7))); ax.tick_params(labelsize=8.5, length=2.5); ax.xaxis.set_major_formatter(lambda q, p: f"{-q:.0f}°W"); ax.yaxis.set_major_formatter(lambda q, p: f"{q:.1f}°N")
        a3 = areas[L]["above_0.3_m_km2"]; ax.set_title(f"{L} h ahead, valid {cycle + pd.Timedelta(hours=L):%d %b %Y %H:%M} UTC" + ("" if made[L] else "  -  no map") + (f"\ndeeper than 0.3 m: {a3:,.0f} km$^2$; control points with a forecast: {int(npts[L])} of {int(used.sum())}" if made[L] else ""), loc="left", fontsize=10.5, linespacing=1.25)
    axs[0].legend(frameon=False, fontsize=8.5, loc="lower left", handletextpad=0.2); fig.subplots_adjust(left=0.035, right=0.995, top=0.78, bottom=0.2, wspace=0.12)
    if made[cols].any():
        cax = fig.add_axes([0.37, 0.085, 0.26, 0.025]); cb = fig.colorbar(im, cax=cax, ticks=DEPTH_B[:-1], spacing="uniform", orientation="horizontal"); cb.ax.tick_params(labelsize=8.5, length=2); cb.outline.set_linewidth(0.5); cb.set_label("depth on land (m), largest of each 400 m block", fontsize=9, labelpad=2)
    fig.suptitle(f"Flood map from the water-level forecast issued {cycle:%d %b %Y %H:%M} UTC - trial product" + "\n" + f"Mapping model after Bao et al. (2025), {a.add} m added back to the inputs. Checked on the marsh only; too low where the surge is highest; rain-flooded land not checked",
                 x=0.012, ha="left", fontsize=11.5, y=0.985, linespacing=1.3); fig.savefig(out / "floodmap.png", dpi=150); plt.close(fig)
    print(json.dumps({k: S[k] for k in ("flooded_area_per_lead", "warnings", "seconds")}, indent=1)); print("->", out)


if __name__ == "__main__":
    main()
