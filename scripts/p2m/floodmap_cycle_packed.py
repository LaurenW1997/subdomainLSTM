"""Flood map of one forecast time for a domain whose mapping model is kept in the packed layout (Galveston100m, Texas100m):
from the forecast of the water-level model (forecast.py) to maps for the last observation and for 1 to 6 h ahead.
First version for the demo of the three domains; nothing is sent anywhere, everything is written to --out/<forecast time>/.

Chain (the steps of floodmap_cycle.py of Louisiana100m that these domains have):
  1. levels at the control points: last observation and the forecasts for +1 .. +6 h of forecast.csv, + the conversion to
     NAVD88 and + the offset of the control point (to_navd88_add_m and best_bias_m of controls_used.csv: the mean of numerical
     model minus observed in the training storm), not below the bed level of the control point where one is given. These are
     the inputs as the mapping model was checked with (forecast_inputs_for_the_map.py);
  2. guard: a control point without a forecast or with a status other than ok counts as missing; it takes its expectation
     given the others (covariance of the numerical model at the control points in the runs of controls.npz, with the assumed
     error of the inputs of the mapping model); with fewer than --min-points control points no map is made for that lead;
  3. the mapping model after Bao et al. (2025) (galveston/fit_packed.py; every cell uses all control points):
       depth        water depth above the ground of the grid on the land cells that have a model (0 = dry)
       water_level  on the cells that are water without a storm: depth minus the depth of the bed. It is the level of the
                    numerical model the mapping model was trained on, NOT tied to the gauges and NOT moved to NAVD88
                    (step 1 moves the inputs to the level of the numerical model).
With --add and --water-tie the two steps of Louisiana100m that bring the map to NAVD88 (water_tie_packed.py makes the file and
checks them):
  --add M --add-at tide|every   a fixed level added back to the inputs (after step 2), at the NOAA tide gauges among the control
                                points or at all of them: the sea of the training run lies below the observed sea;
  --water-tie FILE              the water level gets the fixed amount of its 400 m block (4 x 4 cells), which ties it to the gauges;
                                a water cell in a block without an amount (fewer than four water cells) gets no level.
Not in this version (Louisiana100m has them): limits of a plausible level per control point, the jump check of the readings.
Input : --forecast forecast.csv of forecast.py, --controls DIR (controls_used.csv and controls.npz of the control points of the
        model, in its order), --model model.npz, --land land.npz, --grid grid.npz (h positive down, lon, lat), --domain NAME
Output: --out/<forecast time>/ floodmap.nc (depth and water_level [lead, lat, lon], m), inputs.csv (one row per control point and
        lead), summary.json, floodmap.png
The grid of Galveston100m is not regular in latitude and longitude (stretched cells): floodmap.nc then has the dimensions y, x and
lat, lon for every cell; for a regular grid (Texas100m) the dimensions are lat, lon as in the file of Louisiana100m.
Usage : python floodmap_cycle_packed.py --domain Texas100m --forecast DIR/20261216T12/forecast.csv --controls DIR --model FILE --land FILE --grid FILE --out DIR
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p2m_paper_v3 import predict  # noqa: E402

LEADS = list(range(7)); THR = (0.1, 0.3, 0.5, 1.0, 2.0)
DEPTH = ["#eaf2fb", "#c6dcf3", "#93bfe8", "#5b9ad9", "#2a78d6", "#1a56a6", "#0d3570"]; DEPTH_B = [0.1, 0.3, 0.5, 1.0, 1.5, 2.0, 3.0, 20]; DRY, WATER, INK = "#f5f4f0", "#dfe6ee", "#1a1a1a"
LEVEL = ["#eef7f4", "#d3ebe5", "#aedbd1", "#82c6b9", "#55ad9f", "#2f9082", "#177164", "#0b4f47"]; LEVEL_B = [-20, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.5, 200]


def expectation(C, xm, lam, x, have, s) -> float:
    """Expectation of control point s given the control points `have` of the vector x (covariance C, mean xm of the training runs)."""
    w = np.linalg.solve(C[np.ix_(have, have)] + lam * np.eye(int(have.sum())), C[have, s]); return float(xm[s] + (x[have] - xm[have]) @ w)


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("forecast", "controls", "model", "land", "grid", "domain", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--min-points", type=int, default=0, help="fewest control points with a value for a map (default: half of them)"); ap.add_argument("--chunk", type=int, default=200000)
    ap.add_argument("--add", type=float, default=0.0, help="m added back to the inputs of the mapping model"); ap.add_argument("--add-at", choices=["tide", "every"], default="tide", help="control points that get --add: the NOAA tide gauges, or all")
    ap.add_argument("--water-tie", default=None, help="added_to_the_water_blocks.npz of water_tie_packed.py: the water level tied to the gauges"); a = ap.parse_args(); t00 = time.time()
    U = pd.read_csv(Path(a.controls) / "controls_used.csv", dtype={"station_id": str}); cz = np.load(Path(a.controls) / "controls.npz"); P = len(U); keys = list(zip(U.source, U.station_id))
    assert [str(s) for s in cz["station_id"]] == list(U.station_id), "controls.npz and controls_used.csv differ"
    z = np.load(a.model, allow_pickle=True); model = {k: z[k] for k in z.files}; wet = float(model["wet"]); noise = float(model["noise"]); assert P == len(model["xmean"]) and bool(model["used"].all())
    if "control_station_id" in model:
        assert [str(s) for s in model["control_station_id"]] == list(U.station_id), "control points are not those of the model, or not in its order"
    Xt = np.concatenate([cz[k] for k in cz.files if k.startswith("model_")]).astype(np.float64); n = len(Xt); xm = Xt.mean(0); C = (Xt - xm).T @ (Xt - xm); lam = n * noise ** 2
    minp = a.min_points or (P + 1) // 2; off = (U.to_navd88_add_m.fillna(0) + U.best_bias_m).to_numpy(float); bed = U.bed_level_m.to_numpy(float) if "bed_level_m" in U else np.full(P, np.nan)

    f = pd.read_csv(a.forecast, dtype={"station_id": str}); row = {(r.source, r.station_id): r for r in f.itertuples()}; cycle = pd.Timestamp(f.cycle_utc.iloc[0]); lev = np.full((7, P), np.nan); status = ["not in the forecast"] * P
    for k, key in enumerate(keys):
        if key in row:
            r = row[key]; lev[0, k] = r.last_obs_m if pd.notna(r.last_obs_utc) and pd.Timestamp(r.last_obs_utc) == cycle else np.nan; lev[1:, k] = [getattr(r, f"fcst_{h}h_m") for h in range(1, 7)]; status[k] = str(r.status)
    tag = cycle.strftime("%Y%m%dT%H"); out = Path(a.out) / tag; assert not (out / "floodmap.nc").exists(), f"{out} holds a map already"; out.mkdir(parents=True, exist_ok=True)
    ok_st = np.array([s == "ok" for s in status]); x = lev + off[None, :]; x = np.where(np.isfinite(bed)[None, :], np.maximum(x, np.nan_to_num(bed, nan=-1e9)[None, :]), x); x[:, ~ok_st] = np.nan
    X = np.full((7, P), np.nan); made = np.zeros(7, bool); rows = []; addv = np.where((U.source == "NOAA_COOPS").to_numpy() | (a.add_at == "every"), a.add, 0.0)
    for L in LEADS:
        have = np.isfinite(x[L]); xf = x[L].copy()
        if have.sum() >= minp:
            for s in np.where(~have)[0]:
                xf[s] = expectation(C, xm, lam, x[L], have, s)
            X[L] = xf + addv; made[L] = True
        for s in range(P):
            rows.append({"lead_h": L, "valid_utc": cycle + pd.Timedelta(hours=L), "source": keys[s][0], "station_id": keys[s][1], "name": U.name[s], "lat": U.lat[s], "lon": U.lon[s], "status_in_the_forecast": status[s],
                         "level_station_datum_m": lev[L, s], "offset_to_the_numerical_model_m": off[s], "added_back_m": addv[s], "filled_from_the_other_control_points": bool(made[L] and not have[s]),
                         "input_of_the_mapping_model_m": X[L, s] if made[L] else np.nan, "input_minus_training_mean_m": (X[L, s] - float(model["xmean"][s])) if made[L] else np.nan})
    I = pd.DataFrame(rows); I.to_csv(out / "inputs.csv", index=False); npts = {int(L): int(np.isfinite(x[L]).sum()) for L in LEADS}
    print(f"{a.domain}, forecast time {cycle}: control points with a value per lead {npts} of {P}; maps made for leads {[L for L in LEADS if made[L]]}", flush=True)

    g = np.load(a.grid); h = g["h"]; NY, NX = h.shape; lat2, lon2 = g["lat"], g["lon"]; lat, lon = lat2[:, 0], lon2[0, :]
    regular = bool(np.abs(lat2 - lat[:, None]).max() < 1e-6 and np.abs(lon2 - lon[None, :]).max() < 1e-6)      # Galveston100m is not: its cells are stretched, latitude and longitude are kept for every cell
    land = np.load(a.land)["land"]; jj, ii = model["jj"].astype(np.int64), model["ii"].astype(np.int64); sel = np.where(model["model"] > 0)[0]; dep = np.full((7, len(sel)), np.nan, np.float32); Xin = np.where(made[:, None], X, 0.0)
    for s0 in range(0, len(sel), a.chunk):
        p = predict(model, Xin, sel[s0:s0 + a.chunk]); dep[:, s0:s0 + a.chunk] = np.where(p > wet, p, 0)
    dep[~made] = np.nan; js, is_ = jj[sel], ii[sel]; ld = land[js, is_]; G = np.full((7, NY, NX), np.nan, np.float32); W = np.full((7, NY, NX), np.nan, np.float32)
    G[:, js[ld], is_[ld]] = dep[:, ld]; wl = dep[:, ~ld] - h[js[~ld], is_[~ld]][None, :]; wl[dep[:, ~ld] <= 0] = np.nan; tie_km2 = None
    if a.water_tie:                                                       # the fixed amount of the 400 m block of every water cell
        wz = np.load(a.water_tie); assert str(wz["domain"]) == a.domain and abs(float(wz["add_m"]) - a.add) < 1e-9 and str(wz["add_at"]) == a.add_at, "the tie was made for another domain or another level added back"
        WBc = int(wz["cols"]); fld = np.full(int(wz["rows"]) * WBc, np.nan, np.float32); fld[wz["block"]] = wz["added_m"]; tied = fld[(js[~ld] // 4) * WBc + is_[~ld] // 4]; wl = wl + tied[None, :]; tie_km2 = int(np.isfinite(tied).sum()) / 100
    W[:, js[~ld], is_[~ld]] = wl
    print(f"mapping model applied: land cells with a model {int(ld.sum()) / 100:,.0f} km2, water cells with a model {int((~ld).sum()) / 100:,.0f} km2, {time.time() - t00:.0f} s", flush=True)

    warn = [f"{U.name[s]} ({keys[s][1]}): no value at lead {L} h (status {status[s]}), taken from the other control points" for L in LEADS for s in range(P) if made[L] and not np.isfinite(x[L, s])]
    warn += [f"no map for lead {L} h: {npts[L]} control points with a value, fewer than {minp}" for L in LEADS if not made[L]]
    far = I[(I.input_minus_training_mean_m.abs() > 5 * np.repeat(model["xstd"][None, :], 7, 0).ravel() + 1.0)]
    warn += [f"{r.name} ({r.station_id}): input {r.input_of_the_mapping_model_m:.2f} m at lead {r.lead_h} h is far from the training of the mapping model (mean {r.input_of_the_mapping_model_m - r.input_minus_training_mean_m:.2f} m)" for r in far.itertuples()]
    with netCDF4.Dataset(out / "floodmap.nc", "w") as o:
        o.title = f"Flood map of {a.domain} from the water-level forecast, for the demo of the three domains"; o.forecast_time_utc = str(cycle); o.mapping_model = str(a.model); o.control_points_with_a_value = json.dumps(npts)
        yx = ("lat", "lon") if regular else ("y", "x"); o.createDimension("lead", 7); o.createDimension(yx[0], NY); o.createDimension(yx[1], NX); o.grid = "regular in latitude and longitude" if regular else "not regular: latitude and longitude are given for every cell"
        v = o.createVariable("lead", "i4", ("lead",)); v.long_name = "0 = the last observation, 1 to 6 = forecast"; v.units = "h"; v[:] = LEADS
        v = o.createVariable("valid_time", "f8", ("lead",)); v.units = "hours since 1970-01-01 00:00:00"; v[:] = [(cycle + pd.Timedelta(hours=L) - pd.Timestamp("1970-01-01")) / pd.Timedelta(hours=1) for L in LEADS]
        v = o.createVariable("lat", "f8", yx[:1] if regular else yx, zlib=True); v.units = "degrees_north"; v[:] = lat if regular else lat2; v = o.createVariable("lon", "f8", yx[1:] if regular else yx, zlib=True); v.units = "degrees_east"; v[:] = lon if regular else lon2
        ck = (1, min(NY, 370), min(NX, 380)); d = o.createVariable("depth", "f4", ("lead",) + yx, zlib=True, complevel=4, shuffle=True, chunksizes=ck, least_significant_digit=2, fill_value=np.float32(np.nan)); d.units = "m"
        d.long_name = "water depth above the ground of the grid, land cells with a mapping model (0 = dry); missing elsewhere and where no map could be made"; d[:] = G
        w = o.createVariable("water_level", "f4", ("lead",) + yx, zlib=True, complevel=4, shuffle=True, chunksizes=ck, least_significant_digit=2, fill_value=np.float32(np.nan)); w.units = "m"
        w.long_name = "water level of the cells that are water without a storm and have a mapping model: depth of the mapping model minus the depth of the bed" + (", tied to the gauges by a fixed amount per 400 m block (NAVD88); missing in a block without an amount" if a.water_tie else ", at the level of the numerical model (not tied to the gauges, not moved to NAVD88)"); w[:] = W
        o.added_back_to_the_inputs_m = float(a.add); o.added_back_at = ("the NOAA tide gauges among the control points" if a.add_at == "tide" else "every control point") if a.add else "nowhere"; o.water_tie = str(a.water_tie or "none")
    S = {"domain": a.domain, "forecast_time_utc": str(cycle), "added_back_to_the_inputs_m": a.add, "added_back_at": (a.add_at if a.add else None), "water_tie": a.water_tie, "water_cells_with_a_tied_level_km2": tie_km2, "control_points": P, "control_points_with_a_value_per_lead": npts, "control_points_filled_from_the_others_per_lead": {int(L): int((~np.isfinite(x[L])).sum()) if made[L] else None for L in LEADS},
         "land_cells_with_a_model_km2": int(ld.sum()) / 100, "water_cells_with_a_model_km2": int((~ld).sum()) / 100,
         "water_level_lowest_and_highest_per_lead_m": {int(L): [round(float(np.nanmin(wl[L])), 2), round(float(np.nanmax(wl[L])), 2)] if made[L] else None for L in LEADS},
         "flooded_land_per_lead": {int(L): {f"above_{t}_m_km2": int((dep[L][ld] > t).sum()) / 100 for t in THR} if made[L] else None for L in LEADS}, "warnings": warn, "seconds": round(time.time() - t00, 1)}
    (out / "summary.json").write_text(json.dumps(S, indent=1), encoding="utf-8"); print(json.dumps({k: S[k] for k in ("control_points_filled_from_the_others_per_lead", "flooded_land_per_lead")}), flush=True)
    for w_ in warn:
        print("WARNING:", w_)

    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"], "font.size": 11})
    dla = 0.0036; dlo = dla / np.cos(np.deg2rad(float(lat2.mean()))); br = ((lat2 - lat2.min()) / dla).astype(np.int64); bc = ((lon2 - lon2.min()) / dlo).astype(np.int64); nr, nc = int(br.max()) + 1, int(bc.max()) + 1; bb = (br * nc + bc).ravel()      # blocks of about 400 m in latitude and longitude, for the picture only

    def bmax(A):
        m = np.isfinite(A).ravel(); o_ = np.full(nr * nc, -np.inf); np.maximum.at(o_, bb[m], A.ravel()[m]); o_[~np.isfinite(o_)] = np.nan; return o_.reshape(nr, nc)

    def bmean(A):
        m = np.isfinite(A).ravel(); s_ = np.bincount(bb[m], A.ravel()[m], nr * nc); n_ = np.bincount(bb[m], minlength=nr * nc); return np.where(n_ > 0, s_ / np.maximum(n_, 1), np.nan).reshape(nr, nc)

    Ls = [L for L in (0, 6) if made[L]]; ext = [float(lon2.min()), float(lon2.min()) + nc * dlo, float(lat2.min()), float(lat2.min()) + nr * dla]
    if Ls:
        fig, axs = plt.subplots(1, len(Ls), figsize=(6.6 * len(Ls), 6.6 * (ext[3] - ext[2]) / ((ext[1] - ext[0]) * np.cos(np.deg2rad(float(lat2.mean())))) + 1.3), squeeze=False, constrained_layout=True)
        if True:
            for ax, L in zip(axs[0], Ls):
                dm = bmax(G[L]); wm = bmean(W[L]); ax.set_facecolor(DRY)
                ax.imshow(np.where(np.isfinite(wm), wm, np.nan), origin="lower", extent=ext, cmap=ListedColormap(LEVEL), norm=BoundaryNorm(LEVEL_B, len(LEVEL)), interpolation="nearest", aspect="auto")
                im = ax.imshow(np.where(dm >= DEPTH_B[0], dm, np.nan), origin="lower", extent=ext, cmap=ListedColormap(DEPTH), norm=BoundaryNorm(DEPTH_B, len(DEPTH)), interpolation="nearest", aspect="auto")
                gk = I[I.lead_h == L]; real = ~gk.filled_from_the_other_control_points.to_numpy(); ax.scatter(gk.lon[real], gk.lat[real], s=14, color=INK, marker="^", zorder=5); ax.scatter(gk.lon[~real], gk.lat[~real], s=22, facecolor="none", edgecolor="#c2410c", marker="^", linewidth=1.0, zorder=5)
                ax.set_xlim(ext[0], ext[1]); ax.set_ylim(ext[2], ext[3]); ax.set_title(("Last observation" if L == 0 else f"{L} h ahead") + f" (valid {cycle + pd.Timedelta(hours=L):%d %b %Y %H} UTC)", fontsize=11); ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude")
        cb = fig.colorbar(im, ax=axs[0].tolist(), orientation="horizontal", fraction=0.04, pad=0.02, ticks=DEPTH_B[:-1]); cb.set_label("Water depth on land (m), largest of each 400 m block; water: water level of the mapping model (green, darker = higher); triangles: control points")
        fig.suptitle(f"{a.domain}: flood map from the water-level forecast of {cycle:%d %B %Y %H} UTC", fontsize=12); fig.savefig(out / "floodmap.png", dpi=140); plt.close(fig)
    print("->", out, f"{time.time() - t00:.0f} s")


if __name__ == "__main__":
    main()
