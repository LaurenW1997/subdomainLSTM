#!/bin/bash
# Flood map trial, earlier forecast times made afterwards, by hand: the water-level model, the flood map and the score of the
# forecast for each forecast time given. Kept apart from the scheduled runs (floodmap_trial/backfill/), because a forecast made
# afterwards sees the readings complete, while in real time part of the gauges has not reported yet.
# Usage: bash floodmap_backfill.sh 2026-11-29T12 2026-11-29T18 ...
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; B=$T/backfill; P=$R/p2m; PY=$R/venv/bin/python
mkdir -p $B/forecasts $B/floodmaps $B/verify $B/log
for C in "$@"; do
  D=$(date -u -d "${C/T/ }:00" +%Y%m%dT%H); L=$B/log/$D.log; t0=$(date -u +%s); echo "=== forecast time $C, started $(date -u '+%Y-%m-%d %H:%M:%S') UTC" >> $L
  if [ ! -e $B/forecasts/$D/forecast.csv ]; then
    (cd $R/repo/scripts/operational && timeout 2400 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $C --out $B/forecasts --wind-cache $T/forecast_cache/wind --rain-cache $T/forecast_cache/rain >> $L 2>&1)
  fi
  [ -e $B/forecasts/$D/forecast.csv ] || { echo "$D: no forecast"; continue; }
  if [ ! -e $B/floodmaps/$D/floodmap.nc ]; then
    timeout 900 $PY $T/code/floodmap_cycle_v10.py --forecast $B/forecasts/$D/forecast.csv --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
      --model $P/more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
      --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v4/cells.npz --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --leveed $P/levee_v1/leveed_area_mask.npz --wind-cache $T/wind --wind-module $R/repo/scripts/operational --out $B/floodmaps 2>&1 | grep -v findfont >> $L
  fi
  if [ ! -e $B/verify/$D/verification.json ]; then
    mkdir -p $B/verify/$D && cp -n $B/forecasts/$D/forecast.csv $B/verify/$D/
    (cd $R/repo/scripts/operational && timeout 1500 $PY verify_cycle.py --dir $B/verify/$D >> $L 2>&1)
    [ -e $B/verify/$D/verification.json ] && $PY $T/code/floodmap_score_summary.py --dir $B/verify/$D --controls $P/more_v1/sums/controls_used.csv --marsh-model $P/marsh_v9/model.npz --table $B/verify/summary_all_cycles.csv >> $L 2>&1
  fi
  echo "$D: forecast $([ -e $B/forecasts/$D/forecast.csv ] && echo ok), map $([ -e $B/floodmaps/$D/floodmap.nc ] && echo ok), score $([ -e $B/verify/$D/verification.json ] && echo ok), $(( $(date -u +%s) - t0 )) s"
done
echo finished
