"""Marsh half: what the gauge-storms with more than 1.2 m observed that the map misses have in common (prints tables).
Input : DIR with missed_core.csv (output of marsh_core_features.py), deliverables/35_floodmap/marsh_left_out_storms_sites.csv
Output: DIR/missed_core_joined.csv (kept as deliverables/35_floodmap/marsh_core_gauge_storms_features.csv)
Usage : python marsh_core_missed_look.py DIR
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60); pd.set_option("display.max_rows", 200)
SP = Path(sys.argv[1]); c = pd.read_csv(SP / "missed_core.csv"); s = pd.read_csv("deliverables/35_floodmap/marsh_left_out_storms_sites.csv"); s = s[s.coefficients.str.contains("leads 1 to 6")]
mp = s[s.depth_from.str.startswith("map")].set_index(["storm", "site"]); own = s[s.depth_from.str.startswith("fitted")].set_index(["storm", "site"])
c = c.set_index(["storm", "site"]).join(mp[["observed_largest_depth_m", "largest_depth_m"]].rename(columns={"observed_largest_depth_m": "obs_table", "largest_depth_m": "map_largest_depth_m"}), how="inner").join(own[["largest_depth_m"]].rename(columns={"largest_depth_m": "own_table"})).reset_index()
c = c[c.obs_table > 1.2].copy(); print(len(c), "gauge-storms with more than 1.2 m observed; my observed against the table: largest difference %.3f; fitted against the table %.3f" % ((c.observed_largest_depth_m - c.obs_table).abs().max(), (c.fitted_largest_depth_m - c.own_table).abs().max()))
c["map_hit"] = c.map_largest_depth_m > 1.2; c["level_hit"] = c.fitted_largest_depth_m > 1.2; c["short_level"] = c.fitted_largest_depth_m - c.observed_largest_depth_m; c["short_map"] = c.map_largest_depth_m - c.observed_largest_depth_m
print("map: hit", int(c.map_hit.sum()), "missed", int((~c.map_hit).sum()), "| level of the gauge itself on its surface: hit", int(c.level_hit.sum()), "missed", int((~c.level_hit).sum()), "| missed by both", int((~c.map_hit & ~c.level_hit).sum()), "| missed by the map only (ground)", int((~c.map_hit & c.level_hit).sum()))
ms = c[~c.map_hit]; print("the missed of the map: map largest depth percentiles 10/25/50/75/90", np.round(np.percentile(ms.map_largest_depth_m, [10, 25, 50, 75, 90]), 2), "; observed", np.round(np.percentile(ms.observed_largest_depth_m, [10, 25, 50, 75, 90]), 2), "; shortfall", np.round(np.percentile(ms.short_map, [10, 25, 50, 75, 90]), 2))
print("missed with the map between 0.9 and 1.2 m:", int(((ms.map_largest_depth_m > 0.9)).sum()), "; below 0.6 m:", int((ms.map_largest_depth_m < 0.6).sum()), "; shortfall less than 0.3 m:", int((ms.short_map > -0.3).sum()), "; more than 0.8 m:", int((ms.short_map < -0.8).sum()))
print("\nby storm"); print(c.groupby("storm").agg(n=("map_hit", "size"), map_hit=("map_hit", "sum"), level_hit=("level_hit", "sum"), obs_median=("observed_largest_depth_m", "median"), short_map=("short_map", "mean"), short_level=("short_level", "mean")).round(2).to_string())
c["rt3"] = c.peak_above_normal_highest_of_3_nearest_real_time_m.where(c.peak_above_normal_highest_of_3_nearest_real_time_m < 4.5); c["over_neighbours_m"] = c.peak_above_normal_m - c.rt3
feats = ["observed_largest_depth_m", "peak_above_normal_m", "rise_in_6h_before_the_peak_m", "hours_within_0.3m_of_the_peak", "lag_of_the_fitted_peak_h", "peak_above_the_highest_of_the_other_training_hours_m", "peak_above_the_99.9th_percentile_m", "km_to_the_nearest_real_time_gauge", "rt3", "over_neighbours_m", "lat", "lon", "marsh_surface_m", "normal_level_above_the_surface_m", "fitted_at_the_observed_peak_m"]


def auc(x, y):
    k = np.isfinite(x); x, y = x[k], y[k]; r = pd.Series(x).rank().to_numpy(); n1, n0 = y.sum(), (~y).sum(); return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


for flag in ("map_hit", "level_hit"):
    print(f"\nmedian of the missed against the hit ({flag}); 'separation' 0.5 = none, 1 or 0 = complete (share of pairs where the missed has the larger value)")
    t = pd.DataFrame({"missed": c[~c[flag]][feats].median(), "hit": c[c[flag]][feats].median(), "separation": [auc(c[f].to_numpy(float), (~c[flag]).to_numpy()) for f in feats]}).round(2); print(t.to_string())
print("\ncorrelation of the shortfall of the level with the features (all 249)"); print(c[feats].corrwith(c.short_level).round(2).to_string())
print("\nrecord: is the storm peak the highest the gauge has in the training years?"); c["record"] = c.peak_above_the_highest_of_the_other_training_hours_m > 0
print(c.groupby("record").agg(n=("level_hit", "size"), level_hit=("level_hit", "mean"), map_hit=("map_hit", "mean"), short_level=("short_level", "mean"), obs=("observed_largest_depth_m", "median")).round(2).to_string())
print("\nby how far the peak is above the highest of the other training hours"); print(c.groupby(pd.cut(c.peak_above_the_highest_of_the_other_training_hours_m, [-3, -0.3, 0, 0.3, 0.6, 3])).agg(n=("level_hit", "size"), level_hit=("level_hit", "mean"), short_level=("short_level", "mean"), obs=("observed_largest_depth_m", "median")).round(2).to_string())
print("\nby the peak of the gauge above the highest of its 3 nearest real-time gauges (both above their normal level)"); print(c.groupby(pd.cut(c.over_neighbours_m, [-3, -0.3, 0, 0.3, 0.6, 3])).agg(n=("level_hit", "size"), level_hit=("level_hit", "mean"), short_level=("short_level", "mean"), obs=("observed_largest_depth_m", "median"), rt3=("rt3", "median")).round(2).to_string())
print("\nby the rise in the 6 h before the peak"); print(c.groupby(pd.cut(c.rise_in_6h_before_the_peak_m, [-1, 0.3, 0.6, 1.0, 5])).agg(n=("level_hit", "size"), level_hit=("level_hit", "mean"), short_level=("short_level", "mean"), short_at_peak=("fitted_at_the_observed_peak_m", "median"), obs=("observed_largest_depth_m", "median")).round(2).to_string())
print("\nby observed largest depth"); print(c.groupby(pd.cut(c.observed_largest_depth_m, [1.2, 1.4, 1.6, 2.0, 5])).agg(n=("level_hit", "size"), level_hit=("level_hit", "mean"), map_hit=("map_hit", "mean"), short_level=("short_level", "mean")).round(2).to_string())
print("\nby longitude"); print(c.groupby(pd.cut(c.lon, [-94, -92.5, -91.5, -90.5, -89])).agg(n=("level_hit", "size"), level_hit=("level_hit", "mean"), map_hit=("map_hit", "mean"), short_level=("short_level", "mean")).round(2).to_string())
g = c.groupby("site").agg(times=("level_hit", "size"), hit=("level_hit", "sum")); print("\ngauges in the core in 2 or more storms:", int((g.times >= 2).sum()), "; of them never hit", int(((g.times >= 2) & (g.hit == 0)).sum()), ", always hit", int(((g.times >= 2) & (g.hit == g.times)).sum()), ", mixed", int(((g.times >= 2) & (g.hit > 0) & (g.hit < g.times)).sum()))
c.to_csv(SP / "missed_core_joined.csv", index=False)
