#!/bin/bash
# Ensemble in the real-time chain of the flood map trial, made afterwards for a past period (nothing of the trial product is written to).
# Members: the water-level forecast with the wind and rain of the six target hours from HRRR, RAP, NAM or GFS (forecast.py
# --future-products, files of scripts/data/forecast_products.py --period); everything else as the chain of floodmap_auto.sh:
# one series per USGS gauge, jump check of the readings, gauges not used, map program with the marsh level on ground below 1 m.
#   step 1  the wind and rain of the four products for every hourly forecast time                      -> OUT/products
#   step 2  a forecast from every hour, with one more forecast per product                             -> OUT/forecasts/<time>/forecast_<product>.csv
#   step 3  for the forecast times of MAPTIMES and every product: jump check, gauges not used, the map -> OUT/member_<product>/maps/<time>
# Usage: bash realtime_members.sh OUT LEVELS_PKL "YYYY-MM-DD HH:00" N_HOURS PARALLEL "YYYYmmddTHH YYYYmmddTHH ..."
#   LEVELS_PKL: readings of every station that cover the period (fetch_levels_span.py)
#   PRODUCTS="HRRR RAP GFS" in the environment for other members than the four (NAM is not in the public archive after 2026-11-03)
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python; C=$R/repo_future_products_20261215/scripts
O=$1; LV=$2; FIRST=$3; N=$4; PAR=${5:-8}; MAPTIMES=${6:-}; PRODUCTS=${PRODUCTS:-"HRRR RAP NAM GFS"}; LAST=${PRODUCTS##* }
f=$(date -u -d "$FIRST" +%s); l=$((f + (N - 1) * 3600)); mkdir -p $O/log $O/forecasts
if [ ! -e $O/products/${LAST}_period.npz ]; then
  (cd $C/data && $PY forecast_products.py --stations $R/runs/v15r_mean5/stations.csv --out $O/products --products $PRODUCTS --period period $(date -u -d "@$f" +%Y-%m-%dT%H) $(date -u -d "@$((l + 3600))" +%Y-%m-%dT%H) --procs 24 2>&1 | grep -v -E "^  [0-9]+ of" | cut -c1-260)
fi
for p in $PRODUCTS; do [ -e $O/products/${p}_period.npz ] || { echo "no file of $p"; exit 1; }; done
fc() {
  t=$1; c=$(date -u -d "@$t" +%Y-%m-%dT%H); D=$(date -u -d "@$t" +%Y%m%dT%H)
  [ -e $O/forecasts/$D/forecast_$LAST.csv ] && return
  (cd $C/operational && OMP_NUM_THREADS=8 MKL_NUM_THREADS=8 timeout 2400 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $c --out $O/forecasts --levels-all $LV --wind-cache $T/forecast_cache/wind --rain-cache $T/forecast_cache/rain \
     --future-products $(for p in $PRODUCTS; do echo -n "$p=$O/products/${p}_period.npz "; done) > $O/log/forecast_$D.log 2>&1)
  echo "$D: forecast $([ -e $O/forecasts/$D/forecast_$LAST.csv ] && echo ok || echo FAILED)"
}
map() {
  p=$1; D=$2; M=$O/member_$p; L=$O/log/map_${p}_$D.log; t0=$(date -u +%s)
  [ -e $M/maps/$D/floodmap.nc ] && return
  F=$M/forecasts/$D/forecast.csv; mkdir -p $M/forecasts/$D $M/maps; [ -e $F ] || cp $O/forecasts/$D/forecast_$p.csv $F
  J=$M/forecasts_jump_checked/$D/forecast.csv; U=$F
  timeout 300 $PY $T/code/reading_jump_check_v3.py --levels $O/forecasts/$D/levels.pkl --limits $T/reading_jump_limits_from_records_2010_2023.csv --forecast $F --out $J --factor 2.0 --floor 0.5 --hours 72 --despike on --common $C/data >> $L 2>&1
  [ -e $J ] && U=$J
  X=$M/forecasts_gauges_not_used/$D/forecast.csv
  timeout 120 $PY $T/code/forecast_without_gauges_v1.py --forecast $U --gauges $T/gauges_not_used.csv --out $X >> $L 2>&1
  [ -e $X ] && U=$X
  OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 timeout 1500 $PY $T/code/floodmap_cycle_v18.py --forecast $U --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/all_control_points_v1/model_whole_grid/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v6/cells.npz --marsh-ground-below 1.0 --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --wind-cache $T/wind --wind-module $R/repo/scripts/operational \
    --water-tie $P/water_tie_v3/added_to_the_water_blocks_ocean_cut_at_200m.npz --map-box -94.11 -88.39 28.74 31.15 --water-ocean --floodway $P/floodway_v1/floodway_south_of_30N.npz --floodway-min-gauges 6 --out $M/maps 2>&1 | grep -v findfont >> $L
  echo "$p $D: map from $(basename $(dirname $(dirname $U))) $([ -e $M/maps/$D/floodmap.nc ] && echo ok || echo FAILED), $(( $(date -u +%s) - t0 )) s"
}
export -f fc map; export R T P PY C O LV PRODUCTS LAST
fc $l
for ((t = f; t < l; t += 3600)); do echo $t; done | xargs -P $PAR -I{} bash -c 'fc {}'
echo "forecasts: $(ls $O/forecasts/*/forecast_$LAST.csv 2>/dev/null | wc -l) of $N"; date -u > $O/forecasts.done
for D in $MAPTIMES; do for p in $PRODUCTS; do echo "$p $D"; done; done | xargs -P $PAR -L 1 bash -c 'map $0 $1'
echo finished; date -u > $O/run.done
