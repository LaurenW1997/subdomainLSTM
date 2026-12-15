#!/bin/bash
# Flood map of the ensemble, one member: the map program of the trial product as it runs (floodmap_cycle_v17.py: whole grid, all 30
# control points, marsh half, water tied to the gauges, Atchafalaya floodway from its gauges) with the forecasts of the water-level
# model that were made with the wind and rain of one atmospheric forecast product (forecast_inputs_products.py). Same options as
# floodmap_replays_at_v6.sh; only the three forecast files differ. Nothing of the trial product is written to.
# Usage: bash floodmap_member.sh FORECASTS_DIR PRODUCT OUT_DIR "YYYY-MM-DD HH:MM" ["YYYY-MM-DD HH:MM" ...]
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python
F=$1; M=$2; O=$3; shift 3
[ -e "$O" ] && { echo "$O exists"; exit 1; }
mkdir -p $O/maps
for t in "$@"; do
  $PY $T/code/floodmap_cycle_v17.py --replay $F/control_points_$M.npz --issue "$t" --replay-gauges $F/marsh_fit_gauges_$M.npz --replay-dataset $R/data/dataset_v6 \
    --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/all_control_points_v1/model_whole_grid/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v6/cells.npz --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz \
    --water-tie $P/water_tie_v3/added_to_the_water_blocks_ocean_cut_at_200m.npz --map-box -94.11 -88.39 28.74 31.15 --water-ocean --floodway $P/floodway_v1/floodway_south_of_30N.npz --replay-floodway $F/floodway_gauges_$M.npz --floodway-min-gauges 6 \
    --out $O/maps 2>&1 | grep -v -E "findfont|Warning" | grep -E "warnings|Error|Traceback|marsh half: gauges|floodway: gauges|only [0-9]+ of" | cut -c1-260
  echo "=== $M $t: exit ${PIPESTATUS[0]}"
done
echo "finished"
