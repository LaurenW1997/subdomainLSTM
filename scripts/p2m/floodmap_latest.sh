#!/bin/bash
# Flood map of the newest forecast cycle of the water-level model (trial product). Started by hand; it reads the forecast, fetches
# the HRRR wind at the marsh gauges (public archive) and writes to floodmap_trial/floodmaps/<cycle>/ under the user's own folder
# on sv7. Nothing is sent anywhere. A cycle that has a map already is left alone.
# Near the marsh gauges: water level fitted on observations; elsewhere: the mapping model after Bao et al. (2025).
# Usage: bash floodmap_latest.sh [FORECAST_DIR]     (default: operational_mean5)
ROOT=/data/ywan245/subdomainLSTM; T=$ROOT/floodmap_trial; P=$ROOT/p2m; F=${1:-$ROOT/operational_mean5}
C=$(ls -d $F/2*T*/ 2>/dev/null | sort | tail -1); C=${C%/}
[ -f "$C/forecast.csv" ] || { echo "no forecast.csv under $F"; exit 1; }
[ -e "$T/floodmaps/$(basename $C)/floodmap.nc" ] && { echo "the map of $(basename $C) exists: $T/floodmaps/$(basename $C)"; exit 0; }
$ROOT/venv/bin/python $T/code/floodmap_cycle_v10.py --forecast $C/forecast.csv --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $ROOT/repo/config/operational_stations_grid_datum.csv \
  --model $P/more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
  --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v4/cells.npz --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --leveed $P/levee_v1/leveed_area_mask.npz --wind-cache $T/wind --wind-module $ROOT/repo/scripts/operational --out $T/floodmaps
