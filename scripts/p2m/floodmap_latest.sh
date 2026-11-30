#!/bin/bash
# Flood map of the newest forecast cycle of the water-level model (trial product). Started by hand; it only reads the forecast and
# writes to floodmap_trial/maps/<cycle>/ under the user's own folder on sv7. Nothing is sent anywhere. A cycle that has a map
# already is left alone. Usage: bash floodmap_latest.sh [FORECAST_DIR]     (default: operational_mean5)
ROOT=/data/ywan245/subdomainLSTM; T=$ROOT/floodmap_trial; P=$ROOT/p2m; F=${1:-$ROOT/operational_mean5}
C=$(ls -d $F/2*T*/ 2>/dev/null | sort | tail -1); C=${C%/}
[ -f "$C/forecast.csv" ] || { echo "no forecast.csv under $F"; exit 1; }
[ -e "$T/maps/$(basename $C)/floodmap.nc" ] && { echo "the map of $(basename $C) exists: $T/maps/$(basename $C)"; exit 0; }
$ROOT/venv/bin/python $T/code/floodmap_cycle.py --forecast $C/forecast.csv --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $ROOT/repo/config/operational_stations_grid_datum.csv \
  --model $P/more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz --out $T/maps
