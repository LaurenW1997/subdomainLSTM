#!/bin/bash
# Flood map trial: replays of given forecast times of the test years through the program of the product (floodmap_cycle_v16.py:
# marsh half, mapping model, water tied to the gauges, and the Atchafalaya floodway south of 30.0 N from the gauges of the floodway).
# The forecasts of the 146 gauges behind the marsh level come from fc_v4 (hourly, all 146), those of the 8 gauges of the floodway
# from fc_v5 (hourly). The lines 'marsh half: gauges with a value' and 'floodway: gauges with a value' of every run are shown.
# The floodway is made with 6 or more of its 8 gauges (v4 of this script asked for 7).
# As floodmap_replays_at_v3.sh without the scoring of the marsh at the end (the marsh half is not changed by the floodway).
# Usage: bash floodmap_replays_at_v5.sh OUT_DIR MARSH_CELLS "YYYY-MM-DD HH:MM" ["YYYY-MM-DD HH:MM" ...]
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python
O=$1; CELLS=$2; shift 2
[ -e "$O" ] && { echo "$O exists"; exit 1; }
mkdir -p $O/maps
for t in "$@"; do
  $PY $T/code/floodmap_cycle_v16.py --replay $P/fc_v3/test_years_control_points_hourly.npz --issue "$t" --replay-gauges $P/fc_v4/test_years_marsh_fit_gauges_hourly.npz --replay-dataset $R/data/dataset_v6 \
    --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $CELLS --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --leveed $P/levee_v1/leveed_area_mask.npz \
    --water-tie $P/water_tie_v2/added_to_the_water_blocks.npz --water-ocean --floodway $P/floodway_v1/floodway_south_of_30N.npz --replay-floodway $P/fc_v5/test_years_floodway_gauges_hourly.npz --floodway-min-gauges 6 \
    --out $O/maps 2>&1 | grep -v -E "findfont|Warning" | grep -E "warnings|Error|Traceback|marsh half: gauges|floodway: gauges|only [0-9]+ of" | cut -c1-260
  echo "=== $t: exit ${PIPESTATUS[0]}"
done
echo "finished"
