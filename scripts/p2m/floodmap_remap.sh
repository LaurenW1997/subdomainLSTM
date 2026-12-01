#!/bin/bash
# Flood map trial: the map step again for forecast times whose water-level forecast is stored, with another cells file of the
# marsh half (for instance after the ground was corrected). The forecasts are not made again; everything else as in the
# scheduled runs (floodmap_auto.sh). Nothing existing is touched: the maps go to a new folder.
# Usage: bash floodmap_remap.sh OUT_DIR MARSH_CELLS FORECAST_CSV [FORECAST_CSV ...]
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python
O=$1; CELLS=$2; shift 2
[ -e "$O" ] && { echo "$O exists"; exit 1; }
mkdir -p $O
for f in "$@"; do
  $PY $T/code/floodmap_cycle_v10.py --forecast $f --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $CELLS --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --leveed $P/levee_v1/leveed_area_mask.npz \
    --wind-cache $T/wind --wind-module $R/repo/scripts/operational --out $O 2>&1 | grep -v -E "findfont|Warning" | grep -E "warnings|marsh half|Error|Traceback" | cut -c1-200
  echo "=== $f: exit ${PIPESTATUS[0]}"
done
echo "finished"
