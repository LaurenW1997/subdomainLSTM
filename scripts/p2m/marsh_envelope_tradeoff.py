"""Flood map trial, marsh half: does a table for every gauge tell more than one table for all gauges?

An upper level is the fitted level plus an excess taken from the storms left out of the fit, by class of the fitted level above
the normal level of the gauge (marsh_upper_estimate.py, marsh_envelope_by_gauge.py). The excess can come from one table for all
gauges or from a table for every gauge, and it can be a quantile of observed minus fitted level or the largest value. The more is
added, the more often the observed water stays under it, and the more dry land is shown wet. This script puts both kinds on the
same scale: for a range of quantiles, the depth added on average against what it buys, on the gauge's own surveyed surface (the
level alone, no ground of the map). Nine storms left out of the fit in turn (tables from the other eight) and Francine (tables
from all nine); observed inputs, coefficients used with the forecasts.
Input : --levels NPZ of marsh_left_out_storms.py --save-levels
Output: CSV on standard output (one row per kind of table and quantile)
Usage : python marsh_envelope_tradeoff.py --levels FILE > FILE.csv
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

EDG = np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.3]); NC = len(EDG) + 1
ALL = "one table for all gauges"; EACH = "a table for every gauge"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--levels", required=True); ap.add_argument("--wet", type=float, default=0.05); ap.add_argument("--core", type=float, default=1.2); ap.add_argument("--min-hours", type=float, default=0.6); a = ap.parse_args()
    z = np.load(a.levels); storms = [str(s) for s in z["storms"]]; ok = z["fitted"]; surf = z["marsh_surface"].astype(np.float64); norm = z["normal_level"].astype(np.float64); NG = len(ok); ag = np.arange(NG)
    left = [j for j, k in enumerate(storms) if "Francine" not in k]; FR = [j for j, k in enumerate(storms) if "Francine" in k][0]
    get = lambda j: (z[f"level_forecast_{j}"].astype(np.float64), z[f"observed_{j}"].astype(np.float64))

    def stacked(js):
        c, r = [], []
        for j in js:
            L, o = get(j); f = np.isfinite(L) & np.isfinite(o) & ok[None, :]; c.append(np.where(f, np.digitize(np.nan_to_num(L - norm[None, :]), EDG), -1)); r.append(np.where(f, o - L, np.nan))
        return np.concatenate(c), np.concatenate(r)

    def table(js, q, each):
        """[classes, gauges] excess: the q quantile (the largest for q = 1) of observed minus fitted level, per gauge or of all gauges; not below zero, not falling, empty classes from the class below."""
        c, r = stacked(js); T = np.full((NC, NG), np.nan)
        for k in range(NC):
            x = np.where(c == k, r, np.nan)
            with np.errstate(all="ignore"):
                if each:
                    T[k] = np.where(np.isfinite(x).any(0), np.nanmax(x, 0) if q >= 1 else np.nanquantile(x, q, axis=0), np.nan)
                elif np.isfinite(x).sum() >= 200:
                    T[k] = np.nanmax(x) if q >= 1 else np.nanquantile(x, q)
        F = np.maximum(T, 0)
        for k in range(1, NC):
            F[k] = np.where(np.isfinite(F[k]), np.fmax(F[k], F[k - 1]), F[k - 1])
        for k in range(NC - 2, -1, -1):
            F[k] = np.where(np.isfinite(F[k]), F[k], F[k + 1])
        return F

    rows = []
    for kind, qs in ((ALL, (0.8, 0.9, 0.95, 0.975, 0.99, 0.995)), (EACH, (0.8, 0.9, 0.95, 0.975, 0.99, 1.0))):
        for q in qs:
            S = {k: [] for k in ("under", "wet", "dry_wet", "dry_wet0", "dry", "added", "om", "pl", "pu")}; fr = None
            for j in range(len(storms)):
                F = table(left if j == FR else [x for x in left if x != j], q, kind == EACH); L, o = get(j); U = L + F[np.digitize(np.nan_to_num(L - norm[None, :]), EDG), ag[None, :]]
                f = np.isfinite(L) & np.isfinite(o) & ok[None, :]; use = f.mean(0) >= a.min_hours; f = f & use[None, :]; d = np.maximum(L - surf[None, :], 0); u = np.maximum(U - surf[None, :], 0); ob = np.maximum(o - surf[None, :], 0); wet = f & (ob > a.wet); dry = f & (ob <= a.wet)
                with np.errstate(all="ignore"):
                    om, pl, pu = (np.nanmax(np.where(f, x, np.nan), 0)[use] for x in (ob, d, u))
                r = {"under": (ob <= u)[wet].sum(), "wet": wet.sum(), "dry_wet": (u > a.wet)[dry].sum(), "dry_wet0": (d > a.wet)[dry].sum(), "dry": dry.sum(), "added": (u - d)[wet].sum(), "om": om, "pl": pl, "pu": pu}
                if j == FR:
                    fr = r
                else:
                    for k in S:
                        S[k].append(r[k])
            om, pl, pu = (np.concatenate(S[k]) for k in ("om", "pl", "pu")); hi = om > a.core; fh = fr["om"] > a.core
            rows.append({"table": kind, "quantile": q, "depth_added_with_water_m": sum(S["added"]) / sum(S["wet"]), "with_water_observed_under_upper": sum(S["under"]) / sum(S["wet"]), "dry_shown_wet_most_likely": sum(S["dry_wet0"]) / sum(S["dry"]), "dry_shown_wet_upper": sum(S["dry_wet"]) / sum(S["dry"]),
                         "core_gauge_storms": int(hi.sum()), "core_mean_error_most_likely_m": (pl - om)[hi].mean(), "core_mean_error_upper_m": (pu - om)[hi].mean(), "core_under_upper": (om <= pu)[hi].mean(), "core_more_than_0.5m_over_upper": (om - pu > 0.5)[hi].mean(), "core_more_than_0.5m_above_observed": (pu - om > 0.5)[hi].mean(),
                         "francine_depth_added_with_water_m": fr["added"] / fr["wet"], "francine_with_water_observed_under_upper": fr["under"] / fr["wet"], "francine_dry_shown_wet_upper": fr["dry_wet"] / fr["dry"], "francine_core_gauges": int(fh.sum()), "francine_core_mean_error_most_likely_m": (fr["pl"] - fr["om"])[fh].mean(),
                         "francine_core_mean_error_upper_m": (fr["pu"] - fr["om"])[fh].mean(), "francine_core_under_upper": (fr["om"] <= fr["pu"])[fh].mean(), "francine_core_more_than_0.5m_over_upper": (fr["om"] - fr["pu"] > 0.5)[fh].mean()})
    pd.DataFrame(rows).round(4).to_csv(sys.stdout, index=False, lineterminator="\n")


if __name__ == "__main__":
    main()
