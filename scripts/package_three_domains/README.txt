Flood maps of the three domains from the water-level forecast (LSTM): everything needed to make them, in one folder
===================================================================================================================
Prepared on 18 December 2026 by Yixuan Wang for the move to the operational system of the group (the move is done by Ziyan Lei).
It is the demo of the three domains of 18 December 2026 (private page), made runnable from this folder alone.
A trial product: read "Limits" before anything of it is shown as a product.

1  What it makes
----------------
For a forecast time (any full hour, UTC):
  - the forecast of the water level at the gauges with real-time readings (USGS, NOAA CO-OPS; about 400 gauges), 1 to 6 h ahead.
    One water-level model (LSTM, mean of five models) serves the three domains.
  - one flood map per domain, Louisiana100m, Galveston100m, Texas100m, on the 100 m grid of the numerical model of that domain,
    for the last observation and for 1 to 6 h ahead: water depth on land (m) and water level on the water (m, NAVD88).
    A mapping model (P2M, after Bao et al. 2025) turns the levels at the control points of the domain (30, 27, 18 gauges)
    into the map of the whole grid. No numerical model runs.
  - optional: ensemble members. The same forecast with the wind and rain of the next 6 h from HRRR, RAP and GFS instead of
    those of the product, and the three maps of every member.
  - optional: the page of the demo (one HTML file: the three domains on 400 m blocks, the gauges with their forecasts, the
    members, the level observed afterwards when an earlier forecast time is given too).

2  How to run it
----------------
    PYTHON=/path/to/python bash make_forecast_time.sh OUT 2026-12-18T18 2026-12-18T12

  OUT is any folder for the results (kept from run to run: a forecast time that is there already is not made again).
  The options (MEMBERS, PAGE, PRODUCTS, LOUISIANA_MODEL, CACHE, PROCS, PARALLEL) and the files written are listed at the top
  of make_forecast_time.sh. Nothing is written into this folder; it can be read-only.
  Needs: Linux, bash, GNU date, flock, xargs; Python 3.12 with numpy, pandas, torch (CPU is enough), netCDF4, pygrib,
  requests, matplotlib (the versions that made the demo: python_packages_as_on_sv7.txt); internet access to
      waterservices.usgs.gov                      water level and discharge of the USGS gauges
      api.tidesandcurrents.noaa.gov               water level of the NOAA gauges
      noaa-hrrr-bdp-pds.s3.amazonaws.com          HRRR: wind of the past 72 h and the next 6 h, rain of the next 6 h
      noaa-mrms-pds.s3.amazonaws.com              MRMS: rain of the past 72 h
      noaa-rap-pds.s3.amazonaws.com, noaa-gfs-bdp-pds.s3.amazonaws.com    only for the members
  A forecast time can be made from about one hour after its time (tried once: started 55 minutes after). The rain of the
  next 6 h comes from the HRRR forecast issued one hour before the forecast time, as in the training of the model. When
  the USGS service closes the connection for good the forecast time is left out and reported; start it again later.
  Time on sv7 (256 cores, PROCS=24): two forecast times with the members and the page, starting from an empty cache,
  19 minutes (9 and 6 minutes for the forecast and the three maps of each forecast time, 4 minutes for the members and the
  page). With the wind and rain of earlier hours in the cache a forecast time with its three maps takes 5 to 6 minutes.
  The mapping model of Louisiana100m is a file of 2.1 GB that is read whole.

3  What is in this folder
-------------------------
  make_forecast_time.sh        the whole chain for given forecast times
  README.txt                   this file
  PROVENANCE.txt, _2, _3       where every file comes from on sv7 (/data/ywan245/subdomainLSTM/...), with its md5
  python_packages_as_on_sv7.txt
  code/water_level_model/      forecast program of the water-level model (scripts/operational/forecast.py) with what it
                               imports (scripts/data, scripts/train) and its tables (config/)
  code/flood_map/              reading_jump_check.py, forecast_without_gauges.py, floodmap_cycle.py (Louisiana100m),
                               floodmap_cycle_packed.py (Galveston100m, Texas100m), and the modules they import
  code/page/                   page data of the three domains, river level between gauges, members, the page
  models/water_level_model/    the five models (best.pt, member_1..4.pt) and their station tables
  models/louisiana100m/        mapping_model_with_bertha/, mapping_model_without_bertha/ (model.npz and the water tie made
                               for it), control_points/, grid/, land.npz, marsh_level_model.npz, marsh_cells.npz,
                               floodway_south_of_30N.npz, trench_cells_beside_levees.npz, control_point_offsets.csv,
                               control_point_bounds.csv, stations_grid_datum.csv,
                               reading_jump_limits_from_records_2010_2023.csv, gauges_not_used.csv
  models/galveston100m/        model.npz, land.npz, grid.npz, control_points/, water_tie.npz, fit_summary.txt
  models/texas100m/            the same files
  models/river_line/           tables of the river level between gauges (Galveston100m, Texas100m; page only)
  The large files (models, grids; 6.3 GB in all) are second names of files of /data/ywan245/subdomainLSTM (hard links):
  copy the folder with cp -r or rsync as usual.

4  The models and what they were trained on
-------------------------------------------
  Water-level model (LSTM), one for the three domains
      1,010 gauges (CRMS 552, USGS 403, NOAA 54, USACE 1); training July 2014 to 2022, validation 2023, test 2024 to 2025.
      Inputs: water level of the past 72 h; wind of the past 72 h and the next 6 h; rain of the past 72 h and the next 6 h;
      discharge upstream. Mean of five models trained alike with other random seeds.
      Test, 443 gauges with real-time readings: RMSE 6 h ahead 6.8 / 5.5 cm (mean / median over the gauges).
  Mapping model of Louisiana100m, 30 control points, two of them in this folder (LOUISIANA_MODEL):
      without_bertha   trained on the Hurricane Ida runs (11 experiments, 2,915 h), the Hurricane Francine run (241 h) and 44
                       operational forecast cycles of July to November 2026 (2,790 h). This is the one of the trial product
                       that ran on sv7 from 5 to 15 December 2026.
      with_bertha      the same with the Tropical Storm Bertha run added. This is the one the demo page of 18 December shows
                       and the default of the script. Against the numerical model it is 0.01 m better in Bertha and the same
                       in Ida and Francine; 425 km2 more land has a map. Which of the two goes online is for Yixuan to say.
  Mapping model of Galveston100m, 27 control points: Hurricane Harvey run (1,440 h, Daoyang Bao) and 33 operational
      forecast cycles from September 2026 (2,409 h). Hurricane Nicholas is kept out as the test.
  Mapping model of Texas100m, 18 control points: Hurricane Harvey run only (264 h, Ziyan Lei, Exp1 fully coupled).
  Peak depth against the numerical model, whole grid, map driven by the forecast 6 h ahead, RMSE: Louisiana100m Francine
  0.23 m, Bertha 0.18 m (without_bertha, Bertha not in its training); Galveston100m Nicholas 0.59 m; Texas100m Harvey 0.19 m
  (in its training).

5  What a map is made of, domain by domain
------------------------------------------
  Louisiana100m (floodmap_cycle.py)
      - readings: a gauge whose hourly level jumped in the past 72 h by more than twice the largest jump of its record and
        by more than 0.5 m counts as missing (reading_jump_check.py); the gauges of gauges_not_used.csv count as missing
        (USGS 07376000 Tickfaw River at Holden); a control point outside its plausible range (control_point_bounds.csv)
        counts as missing; a missing control point is filled from the others.
      - 0.35 m is added back to the levels at the control points before the mapping model (the numerical model runs lie
        that much below the observed level).
      - land: depth of the mapping model. Within 10 km of a marsh gauge, on ground of the grid below 1 m NAVD88 and outside
        the leveed areas, the depth comes instead from a water level fitted on the marsh observations of 2016 to 2023
        (marsh_level_model.npz, 146 input gauges, HRRR wind).
      - water: water level of the mapping model, tied to the gauges standing in the water by a fixed amount per 400 m block
        (water_tie.npz, made for each mapping model); the sea is cut at the 200 m isobath.
      - Atchafalaya floodway south of 30.0 N: level from the forecasts at its 8 gauges (the grid has no inflow there).
      - cells in the narrow trenches of the terrain file beside the levees take the depth of the land around them.
      - variables of floodmap.nc: depth(lead, lat, lon), depth_mapping_model, water_level, source (which of the parts
        above a cell comes from), terrain_trench; lead 0 = the last observation, 1 to 6 = hours ahead.
  Galveston100m (floodmap_cycle_packed.py)
      - nothing is added back (the sea of its Harvey run lies at the observed level); the water level is tied to the gauges
        in the same way. No jump check and no plausible range of the readings yet.
  Texas100m (floodmap_cycle_packed.py --add 0.35 --add-at tide)
      - 0.35 m is added back at the 10 tide gauges among the control points; the water level is tied to the gauges.
        No jump check and no plausible range of the readings yet.
  River level between gauges (Galveston100m, Texas100m): the two grids have no channel at most river gauges, so on the page
      the river level between two gauges is drawn from the gauges and the USGS 3DEP terrain (137 reaches, 5,109 km). This
      exists on the 400 m blocks of the page data only; it is not in floodmap.nc.
  Where two grids overlap the page shows the domain in which the block lies farther from the edge of its grid.

6  Checks of this folder (18 December 2026, /data/ywan245/subdomainLSTM/flood_map_three_domains_package_v1_checks/)
-----------------------------------------------------------------------------------------------------------------
  maps_from_the_forecast_of_the_demo_20261218T12/      the three maps made by this folder from the forecast of the demo
      (2026-12-18 12 UTC) are identical, cell by cell and variable by variable, to the maps of the demo.
  whole_chain_from_the_services_20261218T18_and_T12/   the whole chain from this folder alone with an empty cache:
      forecast times 2026-12-18 18 and 12 UTC with the members HRRR, RAP, GFS and the page, 19 minutes; 404 gauges with a
      forecast at both times; the three maps of the product and of every member were made; the page opens without an error.
      The forecast of 12 UTC made again at 21 UTC differs from the one made at 13 UTC for the demo by 0.001 m on average
      and by up to 0.03 m (8 gauges by more than 0.01 m: readings that arrived or were corrected later). Land whose depth
      then differs by more than 0.05 m / 0.3 m, 6 h ahead: Louisiana100m 31 / 6 km2 of 40,943 km2, Galveston100m 2 / 0.2 km2
      of 13,161 km2, Texas100m 1 / 0 km2 of 7,882 km2 (compare_maps_areas.py there).
  It can serve as an example of the output: compare your own run of the same forecast times with it (compare_maps.py there).

7  Limits (to be said with the product)
---------------------------------------
  - The depth on land has no observation in real time; the maps were checked against numerical model runs and, at gauges,
    against observations in Francine (Louisiana100m) and Beryl (Galveston100m, Texas100m).
  - Louisiana100m: in the marsh the map is too low where the surge is highest. Inside the leveed areas the water is rain
    and pumps, which the gauges do not see: the mapping model shows water there on quiet days. North of 30.0 N the
    Atchafalaya floodway carries no river stage. West of 92.5 W the marsh is drawn by the mapping model.
  - Galveston100m and Texas100m: inland rivers are wrong by metres in floodmap.nc (no channel in the grid). Texas100m was
    trained on one storm. Galveston100m in Nicholas, which it has not seen: RMSE 0.59 to 0.68 m against the numerical model.
  - Members: on the days tried the spread of HRRR, RAP, GFS is smaller than the error and brackets the observation in
    about 15 % of the hours. NAM is not in the public archive after 3 November 2026.
  - The same forecast time made twice at different hours differs a little because readings arrive or are corrected later
    (numbers in 6). Single cells react strongly: where the mapping model first decides dry or wet, a change of a
    centimetre at the control points can move the depth of a cell by metres (up to 6.9 m in one cell of Louisiana100m in
    the check). Not dealt with.

8  Not in this folder
---------------------
  Training programs and data of the water-level model and of the mapping models: GitHub LaurenW1997/subdomainLSTM (scripts/),
  sv7 /data/ywan245/subdomainLSTM, QBD /work/yixuan97/subdomainLSTM. No schedule: make_forecast_time.sh is started by hand
  or by the scheduler of whoever runs it. Nothing of this folder is in the operational system of the group.
