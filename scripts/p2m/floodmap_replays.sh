#!/bin/bash
# Flood map trial: the nine replayed forecast times with marsh observations, run through the program of the product and scored
# against the observed depth at the marsh gauges (floodmap_replay_score.py). Inputs are the stored forecasts of the water-level
# model for the test years; everything else as in the scheduled runs (floodmap_auto.sh).
# The forecasts of the 146 gauges behind the marsh level come from fc_v4 (hourly, all 146); until 2026-12-01 this script read a
# file that holds 43 of them.
# Usage: bash floodmap_replays.sh OUT_DIR MARSH_CELLS    (OUT_DIR is made new; MARSH_CELLS is the cells file of the marsh half)
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python
O=$1; CELLS=$2
[ -e "$O" ] && { echo "$O exists"; exit 1; }
mkdir -p $O/maps
for t in "2024-06-20 12:00" "2024-09-11 12:00" "2024-09-11 18:00" "2024-09-12 00:00" "2024-11-10 12:00" "2024-11-30 12:00" "2025-01-24 12:00" "2025-07-15 12:00" "2025-11-28 12:00"; do
  $PY $T/code/floodmap_cycle_v10.py --replay $P/fc_v3/test_years_control_points_hourly.npz --issue "$t" --replay-gauges $P/fc_v4/test_years_marsh_fit_gauges_hourly.npz --replay-dataset $R/data/dataset_v6 \
    --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/more_v1/fit_ida11_operational_francine_with_input_error_composed/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $CELLS --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --leveed $P/levee_v1/leveed_area_mask.npz \
    --out $O/maps 2>&1 | grep -v -E "findfont|Warning"
  echo "=== $t: exit ${PIPESTATUS[0]}"
done
$PY $T/code/floodmap_replay_score.py --maps $O/maps --dataset $R/data/dataset_v6 --marsh-model $P/marsh_v9/model.npz --out $O/depth_against_marsh_gauges.csv 2>&1 | grep -v Warning | tail -30
echo "finished"
