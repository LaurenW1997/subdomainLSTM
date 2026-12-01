"""Figure: one replayed forecast time of the product before and after the ground of the marsh half was corrected with the
surveyed marsh surface (marsh_ground_cells.py), 6 h ahead, with the depth observed at the marsh gauges.

Input : --fields NPZ with <replay>_grid and <replay>_survey (depth in 400 m blocks), --observed CSV (site, lat, lon, 'observed_depth_m <valid time>')
Output: --out PNG
Usage : python marsh_ground_before_after_fig.py --fields FILE --observed FILE --replay 20240620T12 --valid "2024-06-20 18:00" --title-time "20 June 2024 12 UTC" --out FILE
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "report"))
import floodmap_trial_figs as F  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("fields", "observed", "replay", "valid", "title-time", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); z = np.load(a.fields); c = np.load(F.DATA / "map_v3_map_coarse.npz"); assert z[f"{a.replay}_grid"].shape == c["water_frac"].shape, "the fields are not on the grid of the figures"
    o = pd.read_csv(a.observed).dropna(subset=[f"observed_depth_m {a.valid}"]); o = o[(o.lon >= -92.5) & (o.lon <= -88.4)]; out = Path(a.out); F.O = out.parent
    F.maps([(f"Ground of the grid: forecast of {a.title_time}, 6 h ahead", z[f"{a.replay}_grid"]), ("Ground of the marsh from the surveyed gauges", z[f"{a.replay}_survey"])], out.name,
           dots=(o.lon.to_numpy(), o.lat.to_numpy(), o[f"observed_depth_m {a.valid}"].to_numpy()), width=12.6); print("->", out)


if __name__ == "__main__":
    main()
