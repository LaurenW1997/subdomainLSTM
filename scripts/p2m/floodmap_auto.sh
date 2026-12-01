#!/bin/bash
# Flood map on a schedule, unattended (trial): every 6 hours the water-level model is run for the current forecast time and the
# flood map is made from it. Everything stays in floodmap_trial/ under the user's account on sv7; nothing is written to the
# operational system of the group and nothing is sent anywhere. Started by cron (lines at the end of this file).
#   forecasts/<forecast time>/   forecast.csv of forecast.py (the model that is run: mean of five, runs/v15r_mean5)
#   floodmaps/<forecast time>/   floodmap.nc, floodmap.png, inputs.csv, marsh_sites.csv, summary.json (floodmap_cycle.py)
#   status.csv                   one line per run: when, forecast time, exit codes, stations with a forecast, warnings of the map
#   log/<forecast time>.log      what the two programs printed
# The marsh half uses p2m/map_v6/cells.npz: where the ground of the grid is within 0.3 m of the surface between the surveyed marsh
# gauges the cell takes that surface, where it is 0.7 m or more off it keeps the ground of the grid, and in between the ground
# passes from one to the other in proportion, so there is no step at a limit (marsh_ground_cells.py --marsh-like 0.3 --pass-to 0.7;
# since 2026-12-02 00 UTC. From 2026-12-01 18 UTC p2m/map_v5/cells.npz: the surface within 0.5 m, the grid beyond, with a step).
# A forecast time that has a forecast or a map already is not made again. The script does nothing after STOP, so the schedule
# ends by itself even if the crontab line is left in place.
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python
STOP="2026-12-15 00:00"                         # UTC: two weeks from 30 November 2026, as the user chose
now=$(date -u +%s)
[ "$now" -gt "$(date -u -d "$STOP" +%s)" ] && exit 0
mkdir -p $T/log $T/forecasts $T/floodmaps $T/forecast_cache
exec 9> $T/log/lock.auto; flock -n 9 || exit 0  # never two runs at once

c=$((now / 21600 * 21600))                      # the 6-hourly forecast time this run belongs to (00, 06, 12, 18 UTC)
[ -n "${FLOODMAP_CYCLE:-}" ] && c=$(date -u -d "${FLOODMAP_CYCLE/T/ }:00" +%s)      # FLOODMAP_CYCLE=YYYY-MM-DDTHH: a trial by hand
C=$(date -u -d "@$c" +%Y-%m-%dT%H); D=$(date -u -d "@$c" +%Y%m%dT%H); L=$T/log/$D.log; t0=$(date -u +%s)
echo "=== forecast time $C, started $(date -u '+%Y-%m-%d %H:%M:%S') UTC" >> $L

a=skipped
if [ ! -e $T/forecasts/$D/forecast.csv ]; then
  cd $R/repo/scripts/operational
  timeout 2400 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $C --out $T/forecasts --wind-cache $T/forecast_cache/wind --rain-cache $T/forecast_cache/rain >> $L 2>&1; a=$?
fi
n=0; [ -e $T/forecasts/$D/forecast.csv ] && n=$($PY -c "import pandas as pd, sys; print(int((pd.read_csv(sys.argv[1]).status == 'ok').sum()))" $T/forecasts/$D/forecast.csv 2>/dev/null || echo 0)

b=-1; w=""
if [ -e $T/forecasts/$D/forecast.csv ] && [ ! -e $T/floodmaps/$D/floodmap.nc ]; then
  timeout 900 $PY $T/code/floodmap_cycle_v10.py --forecast $T/forecasts/$D/forecast.csv --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v6/cells.npz --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --leveed $P/levee_v1/leveed_area_mask.npz --wind-cache $T/wind --wind-module $R/repo/scripts/operational --out $T/floodmaps 2>&1 | grep -v findfont >> $L; b=${PIPESTATUS[0]}
elif [ -e $T/floodmaps/$D/floodmap.nc ]; then
  b=skipped
fi
[ -e $T/floodmaps/$D/summary.json ] && w=$($PY -c "import json, sys; print(len(json.load(open(sys.argv[1]))['warnings']))" $T/floodmaps/$D/summary.json 2>/dev/null)
[ -e $T/status.csv ] || echo "written_utc,forecast_time,exit_forecast,stations_with_a_forecast,exit_map,warnings_of_the_map,seconds" > $T/status.csv
echo "$(date -u +%Y-%m-%dT%H:%M:%S),$D,$a,$n,$b,$w,$(( $(date -u +%s) - t0 ))" >> $T/status.csv
echo "=== done: forecast exit $a, $n stations; map exit $b, warnings $w" >> $L

# crontab of the user on sv7 (the server clock is UTC-6; the hours are local, the minutes are the same in UTC):
#   # subdomainLSTM flood map trial, every 6 h; does nothing after 2026-12-15 00 UTC (set up 2026-11-30)
#   31 0,6,12,18 * * * /bin/bash /data/ywan245/subdomainLSTM/floodmap_trial/floodmap_auto_v7.sh >> /data/ywan245/subdomainLSTM/floodmap_trial/log/cron.log 2>&1
