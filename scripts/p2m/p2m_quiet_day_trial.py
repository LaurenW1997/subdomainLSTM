"""Flood map trial (4 December 2026): why the mapping model of the whole grid shows water on land on a day without a storm,
and what removes it. Nothing here is in any product.

For every mapping model given (--models, --names) the depth of the land cells of the mapping model (the cells with source 2
in --cells-of, a floodmap.nc of floodmap_cycle.py for the whole grid) is made for the inputs of a set of cases, in variants:
  as it is            the inputs as the product gives them to the mapping model (with --add m added)
  nothing added       the same inputs without --add
  held in the range   every control point held within the lowest and highest value it has in the training hours (before
                      --add is added): the mapping model is then never asked about a level it has not seen
  one control point at its training mean   (--mean-of, by position among the control points used) to see what one input does
Cases:
  quiet days   --inputs-csv inputs.csv of floodmap_cycle.py (one or more forecast times; lead --lead)
  a storm      --storm-inputs NPZ:key with --storm-times NPZ:key and --storm-run RUN: the hours --storm-hours of the run
               (hours from its first hour); the numerical model of that run is the reference there (nothing is added, the
               numerical model has no added level either)
               The run on sv7 of 4 December 2026 (results_v2/storm_hours.csv) was made before the depth of the numerical
               model was taken the right way on the cells of the land model: that file is wrong, see hourly_check_v2.py.
Output: --out DIR/quiet_days.csv, storm_hours.csv, inputs_against_training.csv, fields_400m.npz (largest depth of every
400 m block for the first quiet case and every variant), summary.txt
Usage : see run_quiet_day_trial_1.sh on sv7 (p2m/quiet_day_trial_v1)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--models", nargs="+", required=True); ap.add_argument("--names", nargs="+", required=True); ap.add_argument("--code", required=True, help="folder with p2m_paper.py")
    ap.add_argument("--cells-of", required=True); ap.add_argument("--hull", required=True); ap.add_argument("--sums", required=True); ap.add_argument("--hours", required=True); ap.add_argument("--runs", required=True)
    ap.add_argument("--inputs-csv", nargs="+", required=True); ap.add_argument("--lead", type=int, default=6); ap.add_argument("--add", type=float, default=0.35); ap.add_argument("--mean-of", type=int, nargs="*", default=[])
    ap.add_argument("--storm-inputs"); ap.add_argument("--storm-times"); ap.add_argument("--storm-run"); ap.add_argument("--storm-first", default="2024-09-06T22"); ap.add_argument("--storm-hours", type=int, nargs="*", default=[])
    ap.add_argument("--chunk", type=int, default=400000); ap.add_argument("--out", required=True); a = ap.parse_args()
    sys.path.insert(0, a.code); from p2m_paper import predict  # noqa: E402
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); assert not (out / "summary.txt").exists(), f"{out} has results already"; L = []

    def say(s):
        print(s, flush=True); L.append(s)
    B = netCDF4.Dataset(a.cells_of); src = np.ma.filled(B["source"][:], -1); lat = B["lat"][:].data; NY, NX = src.shape; hull = np.load(a.hull)["area"].astype(bool); north = np.broadcast_to(lat[:, None] > 30.3, (NY, NX))
    G_ = netCDF4.Dataset(f"{a.runs}/grid_lower_mississippi_100m.nc"); h = np.ma.filled(G_["h"][:], np.nan); roms = np.asarray(G_["domain_mask"][:]) == 1
    M = []
    for f in a.models:
        z = np.load(f, allow_pickle=True); M.append({k: z[k] for k in z.files})
    used = M[0]["used"]; tr = [str(x) for x in M[0]["train_runs"]]; wet = float(M[0]["wet"]); assert all((m["used"] == used).all() for m in M)
    X = []
    for r in tr:                                                                      # the control-point levels of the training hours
        x = np.load(f"{a.sums}/sums_{r}.npz")["X"][:, used]; hf = Path(a.hours) / f"hours_{r}.npy"; X.append(x[np.load(hf)] if hf.exists() else x)
    X = np.concatenate(X); X = X[np.isfinite(X).all(1)]; lo, hi, mean = X.min(0), X.max(0), X.mean(0); say(f"training: {len(tr)} runs, {len(X):,} hours with all {X.shape[1]} control points")
    sel = []
    for m in M:
        s = np.where((m["model"] > 0) & (src[m["jj"], m["ii"]] == 2))[0]; sel.append(s[np.argsort(m["jj"][s].astype(np.int64) * NX + m["ii"][s], kind="stable")])      # the same order of the cells in every model
    jj, ii = M[0]["jj"][sel[0]], M[0]["ii"][sel[0]]; assert all(len(s) == len(jj) and (m["jj"][s] == jj).all() and (m["ii"][s] == ii).all() for m, s in zip(M, sel)), "the models do not hold the same cells in the same order"
    inh = hull[jj, ii]; nor = north[jj, ii] & ~inh; say(f"land cells of the mapping model: {len(jj) / 100:,.0f} km2, inside the area the control points surround {inh.sum() / 100:,.0f}, outside {(~inh).sum() / 100:,.0f} (north of 30.3N {nor.sum() / 100:,.0f})")

    def depth(m, s, x):
        d = np.zeros(len(s), np.float32)
        for s0 in range(0, len(s), a.chunk):
            p = predict(m, x[None, :], s[s0:s0 + a.chunk])[0]; d[s0:s0 + a.chunk] = np.where(p > wet, p, 0)
        return d

    def variants(x0):                                                                 # x0: inputs without the added amount
        v = {"as it is": x0 + a.add, "nothing added": x0, "held in the range": np.clip(x0, lo, hi) + a.add, "held in the range, nothing added": np.clip(x0, lo, hi)}
        for k in a.mean_of:
            y = x0.copy(); y[k] = mean[k]; v[f"control point {k} at its training mean"] = y + a.add
        return v
    rows = []; rin = []; F = {}; st = 4; ny, nx = NY // st, NX // st
    for n, f in enumerate(a.inputs_csv):
        I = pd.read_csv(f); g = I[I.lead_h == a.lead].reset_index(drop=True); assert len(g) == int(used.sum()), f"{f}: {len(g)} control points"; x0 = g.input_of_the_mapping_model_m.to_numpy(float) - a.add; case = str(g.valid_utc.iloc[0])
        assert np.isfinite(x0).all(), f"{f}: a control point has no value"
        for k in range(len(x0)):
            rin.append({"valid_utc": case, "control_point": k, "station_id": g.station_id[k], "name": g["name"][k], "input_without_the_added_amount_m": x0[k], "training_lowest_m": lo[k], "training_mean_m": mean[k], "training_highest_m": hi[k],
                        "below_the_training_range_m": max(lo[k] - x0[k], 0), "above_the_training_range_with_the_added_amount_m": max(x0[k] + a.add - hi[k], 0)})
        for vn, x in variants(x0).items():
            for m, s, nm in zip(M, sel, a.names):
                d = depth(m, s, x); r = {"valid_utc": case, "inputs": vn, "mapping_model": nm}
                for t in (0.1, 0.3, 0.5, 1.0):
                    r[f"inside_deeper_than_{t}_m_km2"] = float((d[inh] > t).sum() / 100); r[f"outside_deeper_than_{t}_m_km2"] = float((d[~inh] > t).sum() / 100); r[f"outside_north_of_30.3N_deeper_than_{t}_m_km2"] = float((d[nor] > t).sum() / 100)
                r["largest_depth_m"] = float(d.max()); rows.append(r)
                if n == 0:
                    G = np.full((NY, NX), np.nan, np.float32); G[jj, ii] = d; F[f"{nm} | {vn}"] = np.nanmax(G[:ny * st, :nx * st].reshape(ny, st, nx, st), (1, 3))
    Q = pd.DataFrame(rows); Q.to_csv(out / "quiet_days.csv", index=False); R = pd.DataFrame(rin); R.to_csv(out / "inputs_against_training.csv", index=False)
    np.savez_compressed(out / "fields_400m.npz", names=np.array(list(F)), fields=np.stack(list(F.values())), lat=lat[:ny * st].reshape(ny, st).mean(1), lon=B["lon"][:].data[:nx * st].reshape(nx, st).mean(1), hull=hull[:ny * st, :nx * st].reshape(ny, st, nx, st).mean((1, 3)))
    say("quiet days, land outside the area the control points surround deeper than 0.3 m (km2): median over the cases [lowest, highest]")
    for (nm, vn), g in Q.groupby(["mapping_model", "inputs"], sort=False):
        o, i_ = g["outside_deeper_than_0.3_m_km2"], g["inside_deeper_than_0.3_m_km2"]; say(f"  {nm:>40s} | {vn:<45s} outside {o.median():7,.0f} [{o.min():,.0f}, {o.max():,.0f}]   inside {i_.median():6,.0f} [{i_.min():,.0f}, {i_.max():,.0f}]")
    w = R[(R.below_the_training_range_m > 0) | (R.above_the_training_range_with_the_added_amount_m > 0)].groupby(["control_point", "name"]).agg(cases=("valid_utc", "count"), below=("below_the_training_range_m", "max"), above=("above_the_training_range_with_the_added_amount_m", "max"))
    say(f"control points outside the range of the training hours in any of the {len(a.inputs_csv)} cases (largest amount, m):"); say(w.to_string())

    if a.storm_inputs:                                                                # a storm, against the numerical model of the run
        f, _, key = a.storm_inputs.partition(":"); Xs = np.load(f, allow_pickle=True)[key][:, used]; tf, _, tk = a.storm_times.partition(":"); T = pd.to_datetime(np.load(tf, allow_pickle=True)[tk]); t0 = pd.Timestamp(a.storm_first)
        D = netCDF4.Dataset(f"{a.runs}/water_level_{a.storm_run}.nc"); rs = []
        for hr in a.storm_hours:
            t = t0 + pd.Timedelta(hours=hr); k = np.where(T == t)[0]
            if len(k) != 1 or not np.isfinite(Xs[k[0]]).all():
                say(f"  {t}: no complete inputs, left out"); continue
            x0 = Xs[k[0]]
            w = np.ma.filled(D["water_level"][hr], np.nan)[jj, ii]; nmd = np.nan_to_num(np.maximum(np.where(roms[jj, ii], w + h[jj, ii], w), 0), nan=0.0); nmd = np.where(nmd > wet, nmd, 0)      # depth as in mapping_fit.py: level + h on the ocean model, the value itself on the land model
            for vn, x in (("fed with observed levels", x0), ("fed with observed levels, held in the range", np.clip(x0, lo, hi))):
                for m, s, nm in zip(M, sel, a.names):
                    d = depth(m, s, x); r = {"time_utc": str(t), "hours_from_the_first": hr, "inputs": vn, "mapping_model": nm}
                    for q, msk in (("inside", inh), ("outside", ~inh)):
                        e = d[msk] - nmd[msk]; r[f"{q}_rmse_m"] = float(np.sqrt((e ** 2).mean())); r[f"{q}_bias_m"] = float(e.mean()); r[f"{q}_numerical_model_deeper_than_0.3_m_km2"] = float((nmd[msk] > 0.3).sum() / 100); r[f"{q}_mapping_model_deeper_than_0.3_m_km2"] = float((d[msk] > 0.3).sum() / 100)
                        r[f"{q}_mapping_model_wet_where_the_numerical_model_is_dry_km2"] = float(((d[msk] > 0.3) & (nmd[msk] <= wet)).sum() / 100)
                    r["control_points_outside_the_training_range"] = int(((x0 < lo) | (x0 > hi)).sum()); rs.append(r)
        S = pd.DataFrame(rs); S.to_csv(out / "storm_hours.csv", index=False); say(f"{a.storm_run}, against the numerical model at the same hour (land cells of the mapping model; nothing added):")
        for r in S.itertuples():
            say(f"  {r.time_utc} | {r.mapping_model:>40s} | {r.inputs:<45s} outside: RMSE {r.outside_rmse_m:.3f} m; inside: RMSE {r.inside_rmse_m:.3f} m; control points outside the range {r.control_points_outside_the_training_range}")
        say(S[["time_utc", "inputs", "mapping_model", "outside_numerical_model_deeper_than_0.3_m_km2", "outside_mapping_model_deeper_than_0.3_m_km2", "outside_mapping_model_wet_where_the_numerical_model_is_dry_km2", "inside_numerical_model_deeper_than_0.3_m_km2", "inside_mapping_model_deeper_than_0.3_m_km2"]].to_string(index=False))
    (out / "summary.txt").write_text(chr(10).join(L), encoding="utf-8"); print("->", out)


if __name__ == "__main__":
    main()
