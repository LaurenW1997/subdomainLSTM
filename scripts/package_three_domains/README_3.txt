Flood map of the three domains - note 3 (22 December 2026)
==========================================================

New in the folder: make_forecast_time_v2.sh and models/louisiana100m/marsh_cells_whole_grid.npz.
Nothing that was in the folder before is changed.

What to run
-----------
make_forecast_time_v2.sh in the place of make_forecast_time.sh. Same arguments, same environment variables, same output
folders and files. The two scripts differ in one line: the file of the marsh cells of Louisiana100m
(--marsh-cells models/louisiana100m/marsh_cells_whole_grid.npz in the place of marsh_cells.npz).
Galveston100m and Texas100m are not touched.

Why
---
On the map of Louisiana100m a straight vertical edge showed at 92.5 W (Dr. Xue, 22 December 2026). East of that line the
depth on the marsh comes from the marsh level fitted on the CRMS records; west of it the map fell back on the mapping
model, because the file of the marsh cells had been made with a west limit of 92.5 W (a limit of the first rounds). The
marsh-level model itself has the CRMS sites west of the line (71 of its 330 sites). The new file is made with the same
program and the same rules (land within 10 km of a CRMS site, outside the leveed areas, ground from the surveyed marsh
surface where the grid is within 0.3 m of it, passing to the grid ground at 0.7 m), without the west limit.

What changes in the map
-----------------------
East of 92.5 W: nothing. The cells, their neighbour sites, weights and ground are the same as in marsh_cells.npz
(largest difference 0), and the map of the forecast of 2026-12-18 18 UTC is the same cell by cell at every lead.
West of 92.5 W: 3,498 km2 of land near the CRMS sites (longitude 93.93 W to 92.5 W, latitude 29.57 N to 30.15 N) are
added to the marsh cells; with the rule "marsh level only on ground below 1 m" 3,181 km2 of them take the marsh level
in the place of the mapping model. In the forecast of 2026-12-18 18 UTC, 6 h ahead, the mean depth on that land goes
from 0.14 m to 0.01 m and the land deeper than 0.3 m from 482 km2 to 0 km2; the mean depth on land in the strips of
0.1 degree on the two sides of 92.5 W was 0.13 m | 0.05 m and is 0.03 m | 0.05 m.

Check of the marsh level west of 92.5 W
---------------------------------------
Hurricane Francine (September 2024), depth on the marsh at the CRMS sites, the level of a site taken from the nearest
OTHER sites (what a cell without a gauge gets), surveyed marsh surface, inputs forecast 6 h before, hourly RMSE:
west of 92.5 W (55 sites) 0.07 m mean / 0.05 m median; east (177 sites) 0.11 / 0.10 m.
No observation of the marsh of 18 December 2026 was at hand, so the map of that day itself is not checked against
observations.

Not solved by this
------------------
The straight horizontal edge at 30.0 N in the Atchafalaya floodway is another matter and is still there: south of it
the floodway takes the level of its gauges, north of it the mapping model has no river stage (the grid has no inflow
on the Atchafalaya).

Where the new file comes from
-----------------------------
sv7 /data/ywan245/subdomainLSTM/p2m/map_v7_marsh_cells_west_of_92p5/cells.npz (hard link), made with
p2m/code_v17/marsh_map.py (--west-limit -95 --leveed ... --save-cells) and marsh_ground_cells.py
(--marsh-like 0.3 --pass-to 0.7); checks and the figure of the two maps are in that folder.
In the repository: scripts/p2m/marsh_map.py, marsh_ground_cells.py, marsh_cells_west_check.py, marsh_cells_west_fig.py.
