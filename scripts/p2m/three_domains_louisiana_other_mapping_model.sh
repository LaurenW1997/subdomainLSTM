#!/bin/bash
# Demo of the three domains: the flood maps of Louisiana100m made again with another mapping model (and the water tie made for
# it), from the forecasts that exist already; the maps of Galveston100m and Texas100m are read as they are. For the forecast of
# the product and, with MEMBERS=1, for the ensemble members. New folders only; the maps made before stay as they are.
# Every other step and setting of the map is that of floodmap_trial/floodmap_auto_v20.sh (the checked copy of the forecast
# without the gauges not used, marsh level, floodway, limits of the control points, 0.35 m added back).
# Usage: bash three_domains_louisiana_other_mapping_model.sh OUT "YYYYmmddTHH ..." TAG MODEL.npz WATER_TIE.npz NAME
#   OUT    folder of three_domains_forecast_times.sh (louisiana/, galveston100m_tied/, texas100m_level_added_back_and_tied/,
#          ensemble_hrrr_rap_gfs/); forecast times newest first
#   TAG    names the new folders: OUT/louisiana_<TAG>/floodmaps, OUT/ensemble_hrrr_rap_gfs_louisiana_<TAG>/member_<product>/louisiana
#   NAME   page data OUT/page_data/NAME.json.gz and OUT/ensemble_hrrr_rap_gfs_louisiana_<TAG>/page_data/three_domains_member_<product>.json.gz
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python; D=$R/three_domains_demo_v1; M=$P/galveston_texas_mapping_models_from_qbd_v1; G=$M/p2m_galveston_v1; X=$M/p2m_texas_v1
O=$1; TIMES=$2; TAG=$3; MODEL=$4; TIE=$5; NAME=$6; PRODUCTS=${PRODUCTS:-"HRRR RAP GFS"}
[ -e $MODEL ] && [ -e $TIE ] || { echo "no model or no water tie"; exit 1; }
N=$O/louisiana_$TAG; E=$O/ensemble_hrrr_rap_gfs; EN=$O/ensemble_hrrr_rap_gfs_louisiana_$TAG
mkdir -p $N/floodmaps $N/log $O/page_data
map() {   # forecast folder (with forecasts*/<time>/forecast.csv), time, output folder, log
  B=$1; t=$2; out=$3; L=$4; U=$B/forecasts/$t/forecast.csv
  [ -e $B/forecasts_jump_checked/$t/forecast.csv ] && U=$B/forecasts_jump_checked/$t/forecast.csv
  [ -e $B/forecasts_gauges_not_used/$t/forecast.csv ] && U=$B/forecasts_gauges_not_used/$t/forecast.csv
  [ -e $U ] || { echo "no forecast $U"; return; }
  [ -e $out/$t/floodmap.nc ] && return
  echo "--- map from $U" >> $L
  OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 timeout 1500 $PY $T/code/floodmap_cycle_v18.py --forecast $U --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $MODEL --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v6/cells.npz --marsh-ground-below 1.0 --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --wind-cache $T/wind --wind-module $R/repo/scripts/operational \
    --water-tie $TIE --map-box -94.11 -88.39 28.74 31.15 --water-ocean --floodway $P/floodway_v1/floodway_south_of_30N.npz --floodway-min-gauges 6 --out $out 2>&1 | grep -v findfont >> $L
  echo "$out/$t: $([ -e $out/$t/floodmap.nc ] && echo ok || echo FAILED)"
}
export -f map; export R T P PY MODEL TIE
{ for t in $TIMES; do echo "$O/louisiana $t $N/floodmaps $N/log/$t.log"; done
  if [ "${MEMBERS:-0}" = 1 ]; then for t in $TIMES; do for p in $PRODUCTS; do mkdir -p $EN/log $EN/member_$p/louisiana; echo "$E/member_$p $t $EN/member_$p/louisiana $EN/log/map_${p}_$t.log"; done; done; fi
} | xargs -P 8 -L 1 bash -c 'map $0 $1 $2 $3'
LAND="--land Louisiana100m=p2m/fit_v3/eval_Exp1_fully_coupled.npz --land Galveston100m=$G/fit_harvey_and_operational_cycles_27_control_points_all/land.npz --land Texas100m=$X/fit_harvey_18_control_points/land.npz"
J=$O/page_data/$NAME.json.gz
[ -e $J ] || (cd $R && $PY $D/code/floodmap_three_domains_data_v4.py --domain Louisiana100m=$N/floodmaps --domain Galveston100m=$O/galveston100m_tied --domain Texas100m=$O/texas100m_level_added_back_and_tied $LAND \
   --forecasts $O/louisiana/forecasts --times $TIMES --out $J > $N/log/page_data.log 2>&1)
echo "page data $([ -e $J ] && ls -la $J | awk '{print $5}' || echo FAILED)"
if [ "${MEMBERS:-0}" = 1 ]; then
  mkdir -p $EN/page_data
  for p in $PRODUCTS; do
    B=$E/member_$p; J=$EN/page_data/three_domains_member_$p.json.gz; [ -e $J ] && continue
    (cd $R && $PY $D/code/floodmap_three_domains_data_v4.py --domain Louisiana100m=$EN/member_$p/louisiana --domain Galveston100m=$B/galveston100m --domain Texas100m=$B/texas100m $LAND \
       --forecasts $B/forecasts --times $TIMES --out $J > $EN/log/page_data_$p.log 2>&1)
    echo "$p: page data $([ -e $J ] && ls -la $J | awk '{print $5}' || echo FAILED)"
  done
fi
echo "all finished"; date -u > $N/run.done
