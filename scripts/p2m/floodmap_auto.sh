#!/bin/bash
# Flood map on a schedule, unattended (trial): every 6 hours the water-level model is run for the current forecast time and the
# flood map is made from it. Everything stays in floodmap_trial/ under the user's account on sv7; nothing is written to the
# operational system of the group and nothing is sent anywhere. Started by cron (lines at the end of this file).
#   forecasts/<forecast time>/   forecast.csv of forecast.py (the model that is run: mean of five, runs/v15r_mean5)
#   floodmaps/<forecast time>/   floodmap.nc, floodmap.png, inputs.csv, marsh_sites.csv, floodway_gauges.csv, summary.json (floodmap_cycle.py)
#   status.csv                   one line per run: when, forecast time, exit codes, stations with a forecast, warnings of the map
#   log/<forecast time>.log      what the two programs printed
# The marsh half uses p2m/map_v6/cells.npz: where the ground of the grid is within 0.3 m of the surface between the surveyed marsh
# gauges the cell takes that surface, where it is 0.7 m or more off it keeps the ground of the grid, and in between the ground
# passes from one to the other in proportion, so there is no step at a limit (marsh_ground_cells.py --marsh-like 0.3 --pass-to 0.7;
# since 2026-12-02 00 UTC. From 2026-12-01 18 UTC p2m/map_v5/cells.npz: the surface within 0.5 m, the grid beyond, with a step).
# Water: the water of the land model (since 2026-12-02 18 UTC) and of the ocean model (since 2026-12-03 00 UTC at the latest) gets a
# water level in the variable water_level, tied to the gauges by p2m/water_tie_v2 (README_10.txt, README_11.txt).
# Atchafalaya floodway south of 30.0 N (since 2026-12-03 00 UTC, README_12.txt): the grid has no inflow on the Atchafalaya, so the
# mapping model carries no river stage there. The cells of p2m/floodway_v1/floodway_south_of_30N.npz take the water level from the
# forecasts at the 8 gauges of the floodway (mean of the gauges, weight 1 / distance^2): depth on land (source 6), level on the
# water (source 7). With fewer than 6 of the 8 gauges at a lead the zone keeps the map of the other steps (a warning is written;
# README_13.txt: in 2024 and 2025 6 or more had a forecast in 98 % of the hours, 7 or more in 92 %).
# Water-level forecast (since 2026-12-03 18 UTC, README_14.txt): forecast.py is taken from repo_despike_20261118 (commit 4fa68ae), which
# removes single readings that stand more than 0.5 m apart from both neighbours before the hourly values are made; the copy in repo
# (commit edd85fb), used until the forecast of 2026-12-03 12 UTC, has no such step. Nothing else differs in the forecast. levels.pkl
# keeps the readings as they came; manifest.json lists the gauges with removed readings under despiked_readings.
# Jump check of the readings (since 2026-12-03 18 UTC, README_15.txt): between the forecast and the map, reading_jump_check.py
# marks a gauge whose hourly level, in the 72 h before the forecast time, rose or fell within one hour by more than 2 times the
# largest rise (fall) of its own record of 2010 to 2023 and by more than 0.5 m. The map is made from a copy of forecast.csv in which
# such a gauge has the status "jump of the reading" (forecasts_jump_checked/<forecast time>/forecast.csv); the map program counts
# it as a missing gauge. forecasts/<forecast time>/forecast.csv stays as the model made it and is the one that is scored. If the
# check fails, the map is made from the forecast as it is. jump_check.csv has one line per run.
# Leveed areas (since the forecast of 2026-12-05 00 UTC, README_16.txt): the map is no longer left empty inside the leveed areas
# (the option --leveed of the map program is not given any more). There the depth comes from the mapping model, like on the
# other land away from the marsh gauges. The water inside a leveed area comes from rainfall and pumps, which the gauges do not
# see: the depth there is not checked against observations.
# Whole grid (since the forecast of 2026-12-05 00 UTC, README_17.txt): the map covers the whole grid of the numerical model, no
# longer only the area the control points surround, and every cell of the mapping model uses all 30 control points, no longer
# its 8 nearest (p2m/all_control_points_v1/model_whole_grid/model.npz; same program, training and settings as before; map
# program code/floodmap_cycle_v17.py). The water level is tied to the gauges by p2m/water_tie_v3, made for this mapping model;
# it holds no block of the ocean model deeper than 200 m, so the sea is cut at the 200 m isobath. floodmap.png shows the whole
# grid. Outside the area the control points surround the map is not checked against observations.
# Gauges not used (since the forecast of 2026-12-09 00 UTC, README_18.txt): the gauges of gauges_not_used.csv (USGS 07376000 Tickfaw
# River at Holden, taken out by the user on 2026-12-08) get the status "not used" in one more copy of forecast.csv
# (forecasts_gauges_not_used/<forecast time>/forecast.csv, made by code/forecast_without_gauges_v1.py from the checked copy), and the
# map is made from that copy: the map program counts the gauge as missing and takes its value from the other gauges. The
# water-level model still makes a forecast there. If the step fails, the map is made from the checked copy.
# Marsh level only on ground below 1 m (floodmap_auto_v19.sh, README_19.txt; decided by the user on 2026-12-15, after the schedule
# had ended): the map program code/floodmap_cycle_v18.py is called with --marsh-ground-below 1.0. Near the marsh gauges the water
# level fitted on observations is used only where the ground of the grid lies below 1 m NAVD88; the other cells within 10 km of
# a marsh gauge (1,726 km2: river valleys such as the lower Pearl River, ridges, high ground) keep the depth of the mapping model
# (853 km2) or have no map (873 km2 without a mapping model, as dry as before). Before, every cell within 10 km took the marsh
# level whatever its ground, which left those valleys dry also when the river was up.
# One series per USGS gauge (floodmap_auto_v20.sh, README_20.txt; decided by the user on 2026-12-15, after the schedule had ended):
# forecast.py is taken from repo_one_usgs_series_20261215 (repo_despike_20261118 with a changed forecast.py and the table
# config/usgs_series_in_use.csv). 26 USGS gauges (locks, gates, barriers, second sensors) report two series of the water level at
# the same times; both were read one after the other and the first reading of each time kept, so the newest hour fell to the
# other series when only that one had arrived (Pearl River Navigation Canal Lock and Dam No. 2: 13.58 m and 9.04 m, used on
# 13 December 2026 00 UTC). Now only the series the table names is read, the one the dataset of the model holds.
# FLOODMAP_OUT=DIR writes everything (forecasts, maps, logs, status) into DIR instead of floodmap_trial/: a trial by hand.
# A forecast time that has a forecast or a map already is not made again. Started by cron (no FLOODMAP_OUT) the script does
# nothing after STOP, so the schedule ends by itself even if the crontab line is left in place; a trial by hand with
# FLOODMAP_OUT runs also after STOP.
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python
O=${FLOODMAP_OUT:-$T}                           # where the results go (the programs, tables and caches are always those of $T)
STOP="2026-12-15 00:00"                         # UTC: two weeks from 30 November 2026, as the user chose
now=$(date -u +%s)
[ -z "${FLOODMAP_OUT:-}" ] && [ "$now" -gt "$(date -u -d "$STOP" +%s)" ] && exit 0
mkdir -p $O/log $O/forecasts $O/floodmaps $T/forecast_cache
exec 9> $O/log/lock.auto; flock -n 9 || exit 0  # never two runs at once

c=$((now / 21600 * 21600))                      # the 6-hourly forecast time this run belongs to (00, 06, 12, 18 UTC)
[ -n "${FLOODMAP_CYCLE:-}" ] && c=$(date -u -d "${FLOODMAP_CYCLE/T/ }:00" +%s)      # FLOODMAP_CYCLE=YYYY-MM-DDTHH: a trial by hand
C=$(date -u -d "@$c" +%Y-%m-%dT%H); D=$(date -u -d "@$c" +%Y%m%dT%H); L=$O/log/$D.log; t0=$(date -u +%s)
echo "=== forecast time $C, started $(date -u '+%Y-%m-%d %H:%M:%S') UTC" >> $L

a=skipped
if [ ! -e $O/forecasts/$D/forecast.csv ]; then
  cd $R/repo_one_usgs_series_20261215/scripts/operational
  timeout 2400 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $C --out $O/forecasts --wind-cache $T/forecast_cache/wind --rain-cache $T/forecast_cache/rain >> $L 2>&1; a=$?
fi
F=$O/forecasts/$D/forecast.csv                 # the forecast as the model made it
n=0; [ -e $F ] && n=$($PY -c "import pandas as pd, sys; print(int((pd.read_csv(sys.argv[1]).status == 'ok').sum()))" $F 2>/dev/null || echo 0)

J=$O/forecasts_jump_checked/$D/forecast.csv; j=skipped; k=""      # the copy the map is made from
if [ -e $F ] && [ ! -e $J ] && [ ! -e $O/floodmaps/$D/floodmap.nc ]; then
  echo "--- jump check of the readings" >> $L
  timeout 300 $PY $T/code/reading_jump_check_v3.py --levels $O/forecasts/$D/levels.pkl --limits $T/reading_jump_limits_from_records_2010_2023.csv --forecast $F --out $J --factor 2.0 --floor 0.5 --hours 72 --despike on --common $R/repo_one_usgs_series_20261215/scripts/data >> $L 2>&1; j=$?
  [ "$j" != 0 ] && echo "jump check failed (exit $j): the map is made from the forecast as it is" >> $L
fi
U=$F; u="forecast as it is"
if [ -e $J ]; then U=$J; u="checked copy"; k=$($PY -c "import pandas as pd, sys; print(int((pd.read_csv(sys.argv[1]).status == 'jump of the reading').sum()))" $J 2>/dev/null); fi

X=$O/forecasts_gauges_not_used/$D/forecast.csv; x=skipped         # the same copy with the gauges of gauges_not_used.csv not used
if [ -e $U ] && [ ! -e $X ] && [ ! -e $O/floodmaps/$D/floodmap.nc ]; then
  echo "--- gauges not used" >> $L
  timeout 120 $PY $T/code/forecast_without_gauges_v1.py --forecast $U --gauges $T/gauges_not_used.csv --out $X >> $L 2>&1; x=$?
  [ "$x" != 0 ] && echo "taking the gauges out failed (exit $x): the map is made from the $u" >> $L
fi
if [ -e $X ]; then U=$X; u="$u without the gauges not used"; fi

b=-1; w=""
if [ -e $F ] && [ ! -e $O/floodmaps/$D/floodmap.nc ]; then
  timeout 1500 $PY $T/code/floodmap_cycle_v18.py --forecast $U --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/all_control_points_v1/model_whole_grid/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v6/cells.npz --marsh-ground-below 1.0 --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --wind-cache $T/wind --wind-module $R/repo/scripts/operational --water-tie $P/water_tie_v3/added_to_the_water_blocks_ocean_cut_at_200m.npz --map-box -94.11 -88.39 28.74 31.15 --water-ocean --floodway $P/floodway_v1/floodway_south_of_30N.npz --floodway-min-gauges 6 --out $O/floodmaps 2>&1 | grep -v findfont >> $L; b=${PIPESTATUS[0]}
elif [ -e $O/floodmaps/$D/floodmap.nc ]; then
  b=skipped
fi
[ -e $O/floodmaps/$D/summary.json ] && w=$($PY -c "import json, sys; print(len(json.load(open(sys.argv[1]))['warnings']))" $O/floodmaps/$D/summary.json 2>/dev/null)
[ -e $O/status.csv ] || echo "written_utc,forecast_time,exit_forecast,stations_with_a_forecast,exit_map,warnings_of_the_map,seconds" > $O/status.csv
echo "$(date -u +%Y-%m-%dT%H:%M:%S),$D,$a,$n,$b,$w,$(( $(date -u +%s) - t0 ))" >> $O/status.csv
[ -e $O/jump_check.csv ] || echo "written_utc,forecast_time,exit_jump_check,gauges_marked,map_made_from" > $O/jump_check.csv
echo "$(date -u +%Y-%m-%dT%H:%M:%S),$D,$j,$k,$u" >> $O/jump_check.csv
echo "=== done: forecast exit $a, $n stations; jump check exit $j, marked $k; map exit $b from the $u, warnings $w" >> $L

# crontab of the user on sv7 (the server clock is UTC-6; the hours are local, the minutes are the same in UTC):
#   # subdomainLSTM flood map trial, every 6 h; does nothing after 2026-12-15 00 UTC (set up 2026-11-30)
#   31 0,6,12,18 * * * /bin/bash /data/ywan245/subdomainLSTM/floodmap_trial/floodmap_auto_v7.sh >> /data/ywan245/subdomainLSTM/floodmap_trial/log/cron.log 2>&1
