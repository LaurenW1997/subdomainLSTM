#!/bin/bash
# Flood map trial: replays of given forecast times of the test years through the program of the product, scored against the
# observed depth at the marsh gauges (floodmap_replay_score.py). As floodmap_replays.sh, with the forecast times given.
# The forecasts of the 146 gauges behind the marsh level come from fc_v4 (hourly, all 146). Until 2026-12-01 this script read a file
# that holds 43 of them, so the level of the marsh was made from 43 gauges and the rest filled in; the line 'marsh half: gauges
# with a value' of every run is shown so that this cannot pass unseen again.
# Usage: bash floodmap_replays_at.sh OUT_DIR MARSH_CELLS "YYYY-MM-DD HH:MM" ["YYYY-MM-DD HH:MM" ...]
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python
O=$1; CELLS=$2; shift 2
[ -e "$O" ] && { echo "$O exists"; exit 1; }
mkdir -p $O/maps
for t in "$@"; do
  $PY $T/code/floodmap_cycle_v10.py --replay $P/fc_v3/test_years_control_points_hourly.npz --issue "$t" --replay-gauges $P/fc_v4/test_years_marsh_fit_gauges_hourly.npz --replay-dataset $R/data/dataset_v6 \
    --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $CELLS --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --leveed $P/levee_v1/leveed_area_mask.npz \
    --out $O/maps 2>&1 | grep -v -E "findfont|Warning" | grep -E "warnings|Error|Traceback|marsh half: gauges" | cut -c1-200
  echo "=== $t: exit ${PIPESTATUS[0]}"
done
$PY $T/code/floodmap_replay_score.py --maps $O/maps --dataset $R/data/dataset_v6 --marsh-model $P/marsh_v9/model.npz --out $O/depth_against_marsh_gauges.csv 2>&1 | grep -v Warning | tail -3 | cut -c1-120
$PY $P/code_v13/marsh_ground_correction_v4.py --levels $P/marsh_left_out_v2_levels.npz --cells $P/map_v4/cells.npz --in-use $CELLS --grid $T/floodmaps/20261201T00/floodmap.nc --replays $O/maps --dataset $R/data/dataset_v6 --out $O/ground_between_the_gauges 2>&1 | grep -v Warning | tail -1
grep "^check: the ground of" $O/ground_between_the_gauges/summary.txt | cut -c1-260
echo "finished"
