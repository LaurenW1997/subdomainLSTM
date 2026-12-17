"""Flood map, a trial: the mapping model (P2M) trained on every combination of three storms; the tables that go with the maps.

Question of the advisor (17 December 2026): with three storms to train P2M (Hurricane Ida, Hurricane Francine, Tropical Storm
Bertha), what are the gains and losses of the different combinations of numerical simulations, and where do the uncertainties
come from? p2m_training_combinations_trial.py compares the trainings cell by cell and draws the maps (its table: one row per
case, input, training and group). This program reads that table and the fields of the comparisons and writes:
  matrix   RMSE of the peak (depth on land, level on water) against the numerical model, one row per training, one column per
           storm, for the entire area and for land, per kind of input (the levels of the run = the mapping model alone; observed
           levels; forecasts). Each value is marked 'in the fit' when the storm is among the training runs (for Ida: the eleven
           other runs of the storm; the hindcast itself is in no training), else 'not in the fit'.
  parts    where the error comes from, per storm, for one training (--product): the mapping model alone, plus the observed
           levels as inputs, plus the forecast instead of the observed level (difference of the squares of the RMSE)
  spread   how far the trainings differ from each other on the same storm: per cell the largest minus the smallest peak of the
           trainings of a set (the cells with a model in every training of the table); mean, median, area above 0.25 m
Input : --table CSV of p2m_training_combinations_trial.py; --trainings NAME=LABEL=storms (storms: letters of I, F, B in the fit);
        --cases TITLE=LETTER=DIR-prefix (DIR-prefix + '_trained_on_' + NAME holds fields.npz); --sets LABEL=NAME,NAME ...
Output: --out PREFIX -> PREFIX_matrix.csv, PREFIX_parts.csv, PREFIX_spread.csv, PREFIX_spread.npz (the spread per block, for a map)
Nothing is fitted, no numerical model is run.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

PER = 16; COMMON = "cells with a model in every training"; DRY = "all cells, no model = dry"; ENT = "entire area (land and water)"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--table", required=True); ap.add_argument("--trainings", nargs="+", required=True); ap.add_argument("--cases", nargs="+", required=True); ap.add_argument("--sets", nargs="+", default=[])
    ap.add_argument("--product", help="training of the table 'parts'"); ap.add_argument("--out", required=True); a = ap.parse_args()
    T = pd.read_csv(a.table); tr = [x.split("=") for x in a.trainings]; cs = [x.split("=") for x in a.cases]; lab = {n: l for n, l, _ in tr}; fit = {l: s for _, l, s in tr}; let = {t: c for t, c, _ in cs}
    assert set(T.training) == set(lab.values()), (sorted(set(T.training)), sorted(lab.values()))
    T["in_the_fit"] = [let[c] in fit[t] for c, t in zip(T.case, T.training)]
    M = T[T.group.isin([ENT, "land"])][["cells", "case", "input", "group", "training", "in_the_fit", "area_km2", "rmse_m", "mean_difference_m", "nse", "land_with_a_model_km2"]]
    M.to_csv(a.out + "_matrix.csv", index=False); pd.set_option("display.width", 320); pd.set_option("display.max_rows", 900)
    order = [l for _, l, _ in tr]
    for cells in (COMMON, DRY):
        for g in (ENT, "land"):
            q = M[(M.cells == cells) & (M.group == g)]; p = q.pivot_table(index="training", columns=["case", "input"], values="rmse_m", sort=False).reindex(order)
            print(f"\nRMSE of the peak (m) | {cells} | {g} | area {q.groupby('case').area_km2.first().round(0).to_dict()} km2"); print(p.round(3).to_string())
    print("\nland with a model (km2):"); print(T[T.group == "land"].groupby("training", sort=False).land_with_a_model_km2.first().reindex(order).to_string())

    rows = []
    if a.product:
        for (case, g), q in M[(M.cells == COMMON) & (M.training == a.product)].groupby(["case", "group"], sort=False):
            r = q.set_index("input").rmse_m; row = {"case": case, "group": g, "training": a.product, "mapping_model_alone_rmse_m": r.get("fed with the levels of the run"), "with_observed_levels_rmse_m": r.get("fed with observed levels")}
            for h in (1, 3, 6):
                row[f"with_the_forecast_{h}h_rmse_m"] = r.get(f"{h}-h", np.nan)
            m2, o2 = row["mapping_model_alone_rmse_m"] ** 2, row["with_observed_levels_rmse_m"] ** 2
            row["share_of_the_squared_error_with_observed_levels_that_the_mapping_model_alone_has"] = m2 / o2
            if np.isfinite(row["with_the_forecast_6h_rmse_m"]):
                f2 = row["with_the_forecast_6h_rmse_m"] ** 2; row.update({"of_the_squared_error_6h_mapping_model": m2 / f2, "of_the_squared_error_6h_observed_inputs": (o2 - m2) / f2, "of_the_squared_error_6h_forecast": (f2 - o2) / f2})
            rows.append(row)
        P = pd.DataFrame(rows); P.to_csv(a.out + "_parts.csv", index=False); print("\nwhere the error comes from, training:", a.product); print(P.round(3).to_string())

    rows, keep = [], {}
    for title, _, prefix in cs:
        Z = {n: np.load(Path(f"{prefix}_trained_on_{n}") / "fields.npz") for n, _, _ in tr}; z0 = next(iter(Z.values())); area = (z0["cell_share"] > 0) & (z0["area_share"] > 0); land = area & (z0["land_share"] > 0)
        names = [str(x) for x in z0["names"]]; common = np.logical_and.reduce([np.isfinite(z[f"difference | {names[0]}"]) for z in Z.values()]) & area
        for sset in a.sets:
            sl, members = sset.split("="); members = members.split(",")
            for name in names:
                D = np.stack([Z[n][f"difference | {name}"] for n in members]); s = np.where(common, D.max(0) - D.min(0), np.nan); keep[f"{title} | {name} | {sl}"] = s.astype(np.float32)
                for g, m in ((ENT, common), ("land", common & land)):
                    v = s[m].astype(np.float64); rows.append({"case": title, "input": name, "set": sl, "trainings": len(members), "group": g, "area_km2": int(m.sum()) * PER / 100, "mean_m": float(v.mean()), "median_m": float(np.median(v)),
                                                             "above_0.25m_km2": int((v > 0.25).sum()) * PER / 100, "above_0.5m_km2": int((v > 0.5).sum()) * PER / 100, "above_1m_km2": int((v > 1).sum()) * PER / 100})
        keep.setdefault("lon", z0["lon"]); keep.setdefault("lat", z0["lat"])
    if rows:
        S = pd.DataFrame(rows); S.to_csv(a.out + "_spread.csv", index=False); np.savez_compressed(a.out + "_spread.npz", **keep)
        print("\nlargest minus smallest peak of the trainings of a set (m)"); print(S[S.input.isin(["fed with the levels of the run", "fed with observed levels", "6-h"])].round(3).to_string())


if __name__ == "__main__":
    main()
