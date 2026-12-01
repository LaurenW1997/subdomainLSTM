"""Figure of marsh_upper_estimate.py: the most likely depth and the depth that could be reached, side by side, for one replayed forecast time.

Input : --fields fields.npz of marsh_upper_estimate.py, --replay the forecast time (name of the replay), --title-time text for the titles
Output: --out PNG (written beside the other figures of the flood map)
Usage : python marsh_upper_estimate_fig.py --fields FILE --replay 20240911T18 --title-time "11 September 2024 18 UTC" --out FILE
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "report"))
import floodmap_trial_figs as F  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("fields", "replay", "title-time", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); z = np.load(a.fields); c = np.load(F.DATA / "map_v3_map_coarse.npz"); assert z[f"{a.replay}_most_likely"].shape == c["water_frac"].shape and np.abs(z["lat"] - c["lat"]).max() < 1e-3, "the fields are not on the grid of the figures"
    o = z[f"{a.replay}_observed"]; k = np.isfinite(o); out = Path(a.out); F.O = out.parent
    F.maps([(f"Most likely depth: forecast of {a.title_time}, 6 h ahead", z[f"{a.replay}_most_likely"]), ("Depth that could be reached (raised near the marsh gauges only)", z[f"{a.replay}_upper"])], out.name,
           dots=(z["site_lon"][k], z["site_lat"][k], o[k]), width=12.6); print("->", out)


if __name__ == "__main__":
    main()
